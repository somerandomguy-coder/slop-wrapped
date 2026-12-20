"""Grok Build in the terminal: ~/.grok (or GROK_HOME).

Prompts: sessions/<folder, url-encoded>/prompt_history.jsonl. Tokens: agent-host/sessions/<id>/usage.json (version 2 and up).
"""
import glob
import json
import os
from urllib.parse import unquote

from ..model import Session

NAME = "Grok Build"


def _load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def collect(ctx, home):
    base = os.environ.get("GROK_HOME") or os.path.join(home, ".grok")
    base = glob.escape(base)
    sessions, robots, notes, failed = {}, set(), [], 0

    def get(sid, cwd):
        if sid not in sessions:
            sessions[sid] = Session(ctx, NAME, sid, cwd)
        return sessions[sid]

    for d in sorted(glob.glob(os.path.join(base, "agent-host", "sessions", "*", ""))):
        sid = os.path.basename(os.path.dirname(d))
        s = get(sid, (_load(d + "meta.json").get("workspacePaths") or [""])[0])
        if os.path.exists(d + "grok-headless"):  # `grok -p`: a script or another agent wrote the prompt
            robots.add(sid)
        try:
            for turn in _load(d + "usage.json").get("turns") or []:
                for model, u in (turn.get("modelUsage") or {}).items():
                    cached = u.get("cachedReadTokens") or 0  # already part of inputTokens
                    s.add_tokens(turn["endedAt"], model, max(0, (u.get("inputTokens") or 0) - cached), cached, u.get("outputTokens") or 0)
        except (AttributeError, KeyError, TypeError, ValueError):
            failed += 1
    for path in sorted(glob.glob(os.path.join(base, "sessions", "*", "prompt_history.jsonl"))):
        cwd = unquote(os.path.basename(os.path.dirname(path)))
        with open(path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                try:
                    o = json.loads(line)
                    sid, text = o["session_id"], (o.get("prompt") or "").strip()
                    if text and not o.get("is_bash") and sid not in robots:
                        get(sid, cwd).add_prompt(o["timestamp"], text)
                except (AttributeError, KeyError, TypeError, ValueError):
                    failed += 1
    if robots:
        notes.append(f"{len(robots)} Grok Build sessions were run by a script or another agent: tokens counted, prompts not")
    if failed:
        notes.append(f"{failed} Grok Build records could not be read")
    return list(sessions.values()), notes
