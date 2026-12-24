"""Codex: ~/.codex/sessions and archived_sessions, rollout files as .jsonl or .jsonl.zst."""
import io
import json
import os
import shutil
import subprocess

from ..model import Session, why

NAME = "Codex"
IDE_MARK = "## My request for Codex:"


def open_zst(path):
    try:
        from compression import zstd  # Python 3.14+
        return zstd.open(path, "rt", encoding="utf-8", errors="ignore")
    except ImportError:
        pass
    try:
        import zstandard
        return io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(path, "rb")), encoding="utf-8", errors="ignore")
    except ImportError:
        pass
    if shutil.which("zstd"):
        return io.StringIO(subprocess.run(["zstd", "-dcq", path], capture_output=True, check=True).stdout.decode("utf-8", "ignore"))
    raise RuntimeError("needs Python 3.14+, or `pip install zstandard`, or the zstd command")


def _text(content):
    return "\n".join(x.get("text", "") for x in content or [] if isinstance(x, dict)).strip()


def _typed(t):
    if IDE_MARK in t:
        t = t.split(IDE_MARK, 1)[1].strip()
    return None if not t or t.startswith(("<", "# AGENTS.md", "# Context from")) else t


def collect(ctx, home):
    base = os.environ.get("CODEX_HOME") or os.path.join(home, ".codex")
    sessions, notes, failed, reason, robots = [], [], 0, "", 0
    files = [os.path.join(r, f) for d in ("sessions", "archived_sessions") for r, _, fs in os.walk(os.path.join(base, d))
             for f in fs if f.endswith((".jsonl", ".jsonl.zst"))]
    for path in sorted(files):
        s, robot, model, prev, items, events, raw = Session(ctx, NAME, os.path.basename(path).split(".")[0]), False, None, None, [], [], []
        try:
            with (open_zst(path) if path.endswith(".zst") else open(path, encoding="utf-8", errors="ignore")) as f:
                for line in f:
                    try:
                        o = json.loads(line)
                    except ValueError:
                        continue
                    q, kind, when = o.get("payload") or {}, o.get("type"), o.get("timestamp")
                    if kind == "session_meta" and s.cwd is None:
                        s.cwd, robot = q.get("cwd") or "", isinstance(q.get("source"), dict)  # {"subagent": ...}
                    elif kind == "turn_context":
                        model = q.get("model") or model
                    elif kind == "response_item" and q.get("type") == "message":
                        if q.get("role") == "user":
                            raw.append((when, _text(q.get("content"))))
                        elif q.get("role") == "assistant" and not robot:
                            s.add_ai_text(_text(q.get("content")))
                    elif kind == "event_msg" and q.get("type") == "user_message":
                        events.append((when, (q.get("message") or "").strip()))
                    elif kind == "event_msg" and q.get("type") == "item_completed" and (q.get("item") or {}).get("type") == "UserMessage":
                        items.append((when, _text(q["item"].get("content"))))
                    elif kind == "event_msg" and q.get("type") == "token_count" and q.get("info"):
                        info = q["info"]
                        now = info.get("total_token_usage") or {}
                        if now == prev:
                            continue
                        # The running total can start above zero in a resumed chat, so add up each reply instead.
                        u, prev = info.get("last_token_usage") or {}, now
                        cached = u.get("cached_input_tokens") or 0
                        s.add_tokens(when, model, max(0, (u.get("input_tokens") or 0) - cached), cached, u.get("output_tokens") or 0)
        except Exception as e:  # one broken file must not stop the rest
            failed, reason = failed + 1, why(e)
            continue
        if robot:
            robots += 1
        else:
            for when, t in items or events or raw:  # newest format first; each one logs the same prompts
                t = _typed(t)
                if t:
                    s.add_prompt(when, t)
        sessions.append(s)
    if robots:
        notes.append(f"{robots} Codex sessions were started by Codex itself (reviews, sub-agents): tokens counted, prompts not")
    if failed:
        notes.append(f"{failed} Codex files could not be read: {reason}")
    return sessions, notes
