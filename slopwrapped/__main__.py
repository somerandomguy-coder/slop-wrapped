import argparse
import glob
import json
import os
import platform
import re
import secrets
import sys
from datetime import datetime, timedelta, timezone

from . import agents, cards, github, looks, stats, story, sync, web
from .model import Context, first_prompts, why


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
    sessions, notes, first = [], [], {}
    for mod in agents.ALL:
        try:
            found, n = mod.collect(ctx, a.home)
        except Exception as e:  # an agent changing its format must not break the others
            found, n = [], [f"{mod.NAME} could not be read: {why(e)}"]
        kept = [s for s in found if not ctx.excluded(s.cwd) and (s.prompts or s.tokens)]
        sessions += kept
        first.update(first_prompts(s for s in found if not ctx.excluded(s.cwd)))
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
            notes.append(f"GitHub could not be read: {why(e)}")
    path = export_path(a)
    save(path, {"schema": 1, "year": a.year, "machine": machine_name(a), "generated": datetime.now(timezone.utc).isoformat(),
                "sessions": [s.export() for s in sessions], "first_prompt": first, "github": gh, "notes": notes})
    for n in notes:
        print("note:", n)
    print("saved", path)


def coding_exports(a, cfg):
    ctx = Context(a.year, cfg.get("exclude", []))
    exports = [load(p) for p in sorted(glob.glob(os.path.join(a.out, f"export-*-{a.year}.json")))]
    for e in exports:  # again here, because another computer may have exported before a name was excluded
        e["sessions"] = [s for s in e["sessions"] if not ctx.excluded(s["project"])]
        if e.get("github"):
            e["github"]["repos"] = [r for r in e["github"]["repos"] if not ctx.excluded(r["name"])]
    return exports


def build(a, cfg, exports=None, out=None):
    exports, path = exports or coding_exports(a, cfg), os.path.join(out or a.out, "facts.json")
    if not exports:
        sys.exit("No exports found. Run: python -m slopwrapped")
    mine = {"show": cfg.get("show", []), "exclude": cfg.get("exclude", [])}
    facts, held = stats.build(exports, **mine), stats.held_back(exports, **mine)
    save(path, facts, indent=1)
    save(os.path.join(os.path.dirname(path), "held-back.json"), held, indent=1)
    t = facts["totals"]
    print(f"{str(facts['computers']) + ' computer(s)' if facts['computers'] else 'Websites'} -> {path}: {t['prompts']:,} prompts, {t['commits']:,} commits, "
          f"{t['tokens']['total']:,} tokens" + (f", slop score {facts['slop']['score_percent']}%" if t["commits"] else ""))
    if held["words"]:
        print("held back, because they could be names:", ", ".join(held["words"][:30]))
        print('To let one onto the cards, add it to "show" in config.json and run: python -m slopwrapped facts')
    if not t["prompts"]:
        print("hint: no coding-agent chats found here. If you use the ChatGPT, Gemini or Claude websites, see the README")


def run(a, cfg):
    """Everything for this computer: get the others' exports, read this one, share it, rebuild the facts."""
    s = None
    if a.no_github and (a.sync or cfg.get("sync")):
        print("Sync         skipped, because syncing goes through GitHub and you said --no-github")
    elif a.sync or cfg.get("sync"):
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
    if not s and not a.no_github:
        try:
            if sync.Sync().exists():
                print("hint: you sync other computers already. Add --sync to include them here.")
        except (RuntimeError, OSError):
            pass


def web_chats(a, cfg):
    """Exports from the AI websites -> out/web (only those) and out/all (with the coding agents). Never synced."""
    if not a.exports or not os.path.isdir(a.exports):
        sys.exit("Say where the export zips are: python -m slopwrapped web --exports FOLDER")
    sessions, first, by_year, twice, notes = web.collect(Context(a.year, cfg.get("exclude", [])), a.exports)
    if not sessions:
        sys.exit("\n".join(["No web chats found for this year."] + notes))
    for site in web.NAMES:
        mine = [s for s in sessions if s.agent == site]
        print(f"{site:12} {sum(len(s.prompts) for s in mine):6} prompts in {len(mine)} chats")
    for n in notes:
        print("note:", n)
    data = {"schema": 1, "year": a.year, "machine": "web", "generated": datetime.now(timezone.utc).isoformat(), "github": None,
            "sessions": [s.export() for s in sessions], "first_prompt": first, "notes": notes,
            "web": {"sites": sorted({s.agent for s in sessions}), "by_year": by_year, "asked_twice": twice}}
    save(os.path.join(a.out, f"web-chats-{a.year}.json"), data)
    build(a, cfg, [data], os.path.join(a.out, "web"))
    coding = coding_exports(a, cfg)
    if coding:
        build(a, cfg, coding + [data], os.path.join(a.out, "all"))
    else:
        print("hint: run python -m slopwrapped first to also get a version with your coding agents")


def held_names(a):
    """Older versions wrote facts.json with every name still in it, and no held-back.json. Never make cards from those."""
    held = load(os.path.join(a.out, "held-back.json"))
    if held is None:
        sys.exit("facts.json is from an older version, so it may hold private names. Make it again: python -m slopwrapped facts (or web)")
    return held


def make_cards(a, cfg):
    facts = load(os.path.join(a.out, "facts.json"))
    if not facts:
        sys.exit("Run this first: python -m slopwrapped")
    held_names(a)
    path = os.path.join(a.out, "wrapped.html")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(cards.render(facts, load(os.path.join(a.out, "story.json"), {})))
    print("saved", path)


def show_looks(a, cfg):
    """The looks this person can wear, then every part they can swap."""
    fits = (load(os.path.join(a.out, "facts.json")) or {}).get("looks", {}).get("fits", [])
    for x in sorted(looks.LOOKS.values(), key=lambda x: fits.index(x["id"]) if x["id"] in fits else 99):
        print(f"{'fits you' if x['id'] in fits else '':9} {x['id']:15} {x['name']:32} {x['rarity']:10} {x['trigger']}")
    print("\nParts you can swap:")
    for k, s in looks.KINDS.items():
        print(f"{k}: {', '.join(looks.DATA['layers'][s])}")
    print('\nTo choose, put "look": "ID" in story.json, or swap parts: "look": {"id": "ID", "palette": "forest"}')


def check(a, cfg):
    facts, st = load(os.path.join(a.out, "facts.json")), load(os.path.join(a.out, "story.json"))
    if not facts or not st:
        sys.exit("Needs both facts.json and story.json in " + a.out)
    bad = story.check(st, facts, cfg.get("exclude", []), held_names(a))
    print("\n".join(bad) or "ok")
    sys.exit(1 if bad else 0)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="slopwrapped", description="A year in review for people who code with AI agents.")
    p.add_argument("command", nargs="?", default="run", choices=["run", "collect", "facts", "web", "check", "cards", "looks"],
                   help="run (default) = collect + sync + facts; web = read ChatGPT, Gemini and Claude website exports; looks = list the looks")
    p.add_argument("--exports", help="for web: the folder holding the export zips")
    p.add_argument("--sync", action="store_true", help="share with your other computers through a private repo in your GitHub account")
    p.add_argument("--year", type=int, default=datetime.now().year)
    p.add_argument("--out", default="out")
    p.add_argument("--config", default="config.json")
    p.add_argument("--machine", help="a name for this computer (default: its hostname)")
    p.add_argument("--home", default=os.path.expanduser("~"), help="where the agents keep their folders")
    p.add_argument("--no-github", action="store_true", help="never contact GitHub, not even to sync")
    a = p.parse_args()
    try:
        {"run": run, "collect": collect, "facts": build, "web": web_chats, "check": check, "cards": make_cards, "looks": show_looks}[a.command](a, load(a.config, {}))
    except RuntimeError as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
