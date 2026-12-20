import argparse
import glob
import json
import os
import platform
import re
import secrets
import sys
from datetime import datetime, timedelta, timezone

from . import agents, cards, github, stats, story, sync
from .model import Context


def load(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save(path, data, **kw):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, **kw)
        f.write("\n")


def machine_name(a):
    """Hostname plus a random tag that stays the same here, so two computers called "laptop" don't overwrite each other."""
    if a.machine:
        return re.sub(r"[^\w-]+", "-", a.machine)
    path = os.path.join(a.out, "machine.json")
    me = load(path)
    if not me:
        me = {"name": re.sub(r"[^\w-]+", "-", platform.node() or "computer") + "-" + secrets.token_hex(2)}
        save(path, me)
    return me["name"]


def export_path(a):
    return os.path.join(a.out, f"export-{machine_name(a)}-{a.year}.json")


def collect(a, cfg):
    ctx = Context(a.year, cfg.get("exclude", []))
    sessions, notes = [], []
    for mod in agents.ALL:
        try:
            found, n = mod.collect(ctx, a.home)
        except Exception as e:  # an agent changing its format must not break the others
            found, n = [], [f"{mod.NAME} could not be read: {e}"]
        kept = [s for s in found if not ctx.excluded(s.cwd) and (s.prompts or s.tokens)]
        sessions += kept
        notes += n
        print(f"{mod.NAME:12} {sum(len(s.prompts) for s in kept):6} prompts in {sum(bool(s.prompts) for s in kept)} chats")
    gh = None
    if not a.no_github:
        print("GitHub       reading your repos, this can take a few minutes...")
        try:
            gh, n = github.collect(ctx)
            notes += n
            print(f"GitHub       {sum(len(r['commits']) for r in gh['repos']):6} commits in {len(gh['repos'])} repos")
        except (RuntimeError, OSError) as e:
            notes.append(f"GitHub could not be read: {e}")
    path = export_path(a)
    save(path, {"schema": 1, "year": a.year, "machine": machine_name(a), "generated": datetime.now(timezone.utc).isoformat(),
                "sessions": [s.export() for s in sessions], "github": gh, "notes": notes})
    for n in notes:
        print("note:", n)
    print("saved", path)


def build(a, cfg):
    ctx = Context(a.year, cfg.get("exclude", []))
    exports = [load(p) for p in sorted(glob.glob(os.path.join(a.out, f"export-*-{a.year}.json")))]
    if not exports:
        sys.exit("No exports found. Run: python -m slopwrapped")
    for e in exports:  # again here, because another computer may have exported before a name was excluded
        e["sessions"] = [s for s in e["sessions"] if not ctx.excluded(s["project"])]
        if e.get("github"):
            e["github"]["repos"] = [r for r in e["github"]["repos"] if not ctx.excluded(r["name"])]
    facts = stats.build(exports)
    save(os.path.join(a.out, "facts.json"), facts, indent=1)
    t = facts["totals"]
    print(f"{len(exports)} computer(s) -> {os.path.join(a.out, 'facts.json')}: {t['prompts']:,} prompts, {t['commits']:,} commits, "
          f"{t['tokens']['total']:,} tokens, slop score {facts['slop']['score_percent']}%")


def run(a, cfg):
    """Everything for this computer: get the others' exports, read this one, share it, rebuild the facts."""
    s = None
    if a.sync or cfg.get("sync"):
        s = sync.Sync()
        s.open()
        if not cfg.get("sync"):
            save(a.config, {**cfg, "sync": True}, indent=1)
        cfg = {**cfg, "exclude": s.excludes(cfg.get("exclude", []))}
        others = s.pull(a.out, a.year, os.path.basename(export_path(a)))
        print(f"Sync         got {len(others)} other computer(s) from your private repo {s.repo}")
        fresh = datetime.now(timezone.utc) - timedelta(hours=12)
        if any(e.get("github") and datetime.fromisoformat(e["generated"]) > fresh for e in map(load, others)):
            a.no_github = True  # another computer just read GitHub: no need to wait for it again
            print("GitHub       already read by another computer today")
    collect(a, cfg)
    if s:
        path = export_path(a)
        with open(path, "rb") as f:
            s.write(os.path.basename(path), f.read())
        print("Sync         shared this computer")
    build(a, cfg)
    if not s:
        try:
            if sync.Sync().exists():
                print("hint: you sync other computers already. Add --sync to include them here.")
        except (RuntimeError, OSError):
            pass


def make_cards(a, cfg):
    facts = load(os.path.join(a.out, "facts.json"))
    if not facts:
        sys.exit("Run this first: python -m slopwrapped")
    path = os.path.join(a.out, "wrapped.html")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(cards.render(facts, load(os.path.join(a.out, "story.json"), {})))
    print("saved", path)


def check(a, cfg):
    facts, st = load(os.path.join(a.out, "facts.json")), load(os.path.join(a.out, "story.json"))
    if not facts or not st:
        sys.exit("Needs both facts.json and story.json in " + a.out)
    bad = story.check(st, facts, cfg.get("exclude", []))
    print("\n".join(bad) or "ok")
    sys.exit(1 if bad else 0)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="slopwrapped", description="A year in review for people who code with AI agents.")
    p.add_argument("command", nargs="?", default="run", choices=["run", "collect", "facts", "check", "cards"],
                   help="run (default) = collect + sync + facts")
    p.add_argument("--sync", action="store_true", help="share with your other computers through a private repo in your GitHub account")
    p.add_argument("--year", type=int, default=datetime.now().year)
    p.add_argument("--out", default="out")
    p.add_argument("--config", default="config.json")
    p.add_argument("--machine", help="a name for this computer (default: its hostname)")
    p.add_argument("--home", default=os.path.expanduser("~"), help="where the agents keep their folders")
    p.add_argument("--no-github", action="store_true")
    a = p.parse_args()
    try:
        {"run": run, "collect": collect, "facts": build, "check": check, "cards": make_cards}[a.command](a, load(a.config, {}))
    except RuntimeError as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
