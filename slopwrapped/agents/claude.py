"""Claude Code: ~/.claude/projects/**/*.jsonl, plus ~/.claude/history.jsonl for prompts whose transcript was deleted."""
import json
import os

from ..model import Session

NAME = "Claude Code"


def _lines(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if isinstance(o, dict):
                yield o


def typed_text(o):
    """The text a person typed in this entry, or None for tool results, notifications, summaries and other agents."""
    if o.get("type") != "user" or o.get("isMeta") or o.get("isSidechain") or o.get("isCompactSummary"):
        return None
    if o.get("toolUseResult") is not None:
        return None
    kind = (o.get("origin") or {}).get("kind")
    if (kind and kind != "human") or o.get("promptSource") == "system":
        return None
    c = (o.get("message") or {}).get("content")
    if isinstance(c, list):
        if any(isinstance(x, dict) and x.get("type") == "tool_result" for x in c):
            return None
        c = "\n".join(x.get("text", "") for x in c if isinstance(x, dict))
    c = (c or "").strip()
    if not c or c.startswith(("[Request interrupted", "This session is being continued")):
        return None
    if not kind and c.startswith("<"):  # older versions did not mark injected messages
        return None
    return c


def collect(ctx, home):
    base = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(home, ".claude"))
    sessions, seen, notes, known = {}, set(), [], set()
    files = [os.path.join(r, f) for r, _, fs in os.walk(os.path.join(base, "projects")) for f in fs if f.endswith(".jsonl")]
    for path in sorted(files):
        for o in _lines(path):
            sid, when = o.get("sessionId"), o.get("timestamp")
            if not sid or not isinstance(when, str):
                continue
            if ctx.excluded(o.get("cwd")):  # a chat can visit an excluded folder: skip only that part of it
                known.add(sid)
                continue
            s = sessions.get(sid)
            if s is None:
                s = sessions[sid] = Session(ctx, NAME, sid, o.get("cwd"))
            s.cwd = s.cwd or o.get("cwd")
            if o.get("type") == "assistant":
                m = o.get("message") or {}
                for part in m.get("content") or []:
                    if isinstance(part, dict) and part.get("type") == "text" and ("ai", o.get("uuid")) not in seen:
                        seen.add(("ai", o.get("uuid")))
                        s.add_ai_text(part.get("text", ""))
                key = (m.get("id"), o.get("requestId"))  # one reply is logged as several lines
                if key in seen or m.get("model") == "<synthetic>":
                    continue
                seen.add(key)
                u = m.get("usage") or {}
                s.add_tokens(when, m.get("model"), (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0),
                             u.get("cache_read_input_tokens") or 0, u.get("output_tokens") or 0)
            elif o.get("uuid") not in seen:
                text = typed_text(o)
                if text:
                    seen.add(o.get("uuid"))
                    s.add_prompt(when, text)
    hist = os.path.join(base, "history.jsonl")
    rescued = 0
    if os.path.exists(hist):
        have, old = set(sessions) | known, {}
        for o in _lines(hist):
            sid = o.get("sessionId") or f"history:{o.get('project')}"
            if sid in have or not o.get("display") or not o.get("timestamp"):
                continue
            s = old.setdefault(sid, Session(ctx, NAME, sid, o.get("project")))
            s.add_prompt(o["timestamp"], o["display"])
            rescued += 1
        sessions.update(old)
    if rescued:
        notes.append(f"{rescued} prompts came from history.jsonl because their transcript is gone (no token counts for those)")
    try:
        with open(os.path.join(base, "settings.json"), encoding="utf-8") as f:
            keep = json.load(f).get("cleanupPeriodDays")
    except (OSError, ValueError):
        keep = None
    if files and keep is None:
        notes.append("Claude Code deletes transcripts after 30 days by default (cleanupPeriodDays), so older months may be missing")
    return list(sessions.values()), notes
