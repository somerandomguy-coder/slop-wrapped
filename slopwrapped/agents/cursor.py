"""Cursor (renamed Grok Build Desktop in November 2026): one SQLite file, globalStorage/state.vscdb.

Chats are JSON in a key-value table: composerData:<chat> and bubbleId:<chat>:<message>. Undocumented.
Recent versions save token counts as zero, so most Cursor chats add prompts but no tokens.
"""
import json
import os
import re
import sqlite3
from pathlib import Path

from ..model import Session, why

NAME = "Cursor"
PLACES = ("AppData/Roaming", "Library/Application Support", ".config")  # Windows, Mac, Linux
AUTOMATIC = re.compile(r"<[a-z_]+>")  # e.g. <system_notification>: sent by Cursor when a task ends, not typed


def _rows(db, prefix):
    # ';' is the character after ':', so this reads the prefix through the index instead of the whole file.
    for k, v in db.execute("select key, value from cursorDiskKV where key >= ? and key < ?", (prefix + ":", prefix + ";")):
        try:
            o = json.loads(v)
        except (TypeError, ValueError):
            continue
        if isinstance(o, dict):
            yield k.split(":")[1], o


def _folder(o):
    w = o.get("workspaceIdentifier")
    uri = w.get("uri") if isinstance(w, dict) else None
    return (uri.get("fsPath") or uri.get("path") or "") if isinstance(uri, dict) else ""


def _read(ctx, path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        chats = dict(_rows(db, "composerData"))
        folders = {c: _folder(o) for c, o in chats.items()}
        robots = {c for c, o in chats.items() if o.get("subagentInfo")}
        try:  # newer versions also keep a table of headers
            for c, sub, v in db.execute("select composerId, isSubagent, value from composerHeaders"):
                if sub:
                    robots.add(c)
                folders[c] = _folder(json.loads(v or "{}")) or folders.get(c, "")
        except (sqlite3.Error, ValueError):
            pass
        sessions, models = {}, {}
        for c, b in _rows(db, "bubbleId"):
            when = b.get("createdAt") or (chats.get(c) or {}).get("createdAt")
            if not when:
                continue
            if c not in sessions:
                sessions[c] = Session(ctx, NAME, c, folders.get(c))
            s, text = sessions[c], (b.get("text") or "").strip()
            model = (b.get("modelInfo") or {}).get("modelName")
            if model:
                models[c] = model
            t = b.get("tokenCount") or {}
            s.add_tokens(when, model or models.get(c), t.get("inputTokens") or 0, 0, t.get("outputTokens") or 0)
            if c in robots or not text:
                continue
            if b.get("type") == 2:
                s.add_ai_text(text)
            elif b.get("type") == 1 and not AUTOMATIC.match(text):
                s.add_prompt(when, text)
        return list(sessions.values()), len(robots & set(sessions))
    finally:
        db.close()


def collect(ctx, home):
    sessions, notes = [], []
    for place in PLACES:
        path = os.path.join(home, place, "Cursor", "User", "globalStorage", "state.vscdb")
        if not os.path.exists(path):
            continue
        try:
            got, robots = _read(ctx, path)
        except Exception as e:
            notes.append(f"Cursor chats could not be read: {why(e)}")
            continue
        sessions += got
        if robots:
            notes.append(f"{robots} Cursor chats were sub-agents: their prompts were not counted")
        if any(s.prompts for s in got) and not any(s.tokens for s in got):
            notes.append("Cursor did not save token counts, so its tokens are missing from the total")
    return sessions, notes
