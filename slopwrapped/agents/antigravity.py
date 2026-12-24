"""Antigravity: ~/.gemini/antigravity*/conversations/*.db (SQLite holding protobuf blobs).

The format is undocumented. The field numbers below were found by looking at real files in December 2026.
Older .pb conversations are encrypted, so they are only counted.
"""
import glob
import os
import sqlite3
from pathlib import Path

from ..model import Session, why

NAME = "Antigravity"
USER_STEP = 14
P_TIME, P_TEXT, P_CHUNK = (5, 1, 1), (19, 2), (19, 3, 1)                       # in steps.step_payload
G_FRESH, G_OUT, G_CACHED, G_MODEL, G_TIME = (1, 4, 2), (1, 4, 3), (1, 4, 5), (1, 19), (1, 9, 4, 1)  # in gen_metadata.data
M_FOLDER = (1, 1)                                                              # in trajectory_metadata_blob.data


def _varint(b, i):
    r = shift = 0
    while True:
        c = b[i]
        i += 1
        r |= (c & 127) << shift
        shift += 7
        if c < 128:
            return r, i
        if shift > 70:
            raise ValueError("bad varint")


def fields(b, wanted, path=()):
    """Values at the wanted field paths of a protobuf message, as {path: [values]}. No schema needed."""
    out, i = {}, 0
    while i < len(b):
        k, i = _varint(b, i)
        p, wire = path + (k >> 3,), k & 7
        if wire == 0:
            v, i = _varint(b, i)
        elif wire == 2:
            n, i = _varint(b, i)
            v, i = b[i:i + n], i + n
        elif wire in (1, 5):
            i += 8 if wire == 1 else 4
            continue
        else:
            raise ValueError("not protobuf")
        if p in wanted:
            out.setdefault(p, []).append(v)
        elif wire == 2 and any(w[:len(p)] == p for w in wanted):
            for kk, vv in fields(v, wanted, p).items():
                out.setdefault(kk, []).extend(vv)
    return out


def _str(v):
    return v.decode("utf-8", "ignore") if isinstance(v, bytes) else ""


def _read(ctx, path):
    s = Session(ctx, NAME, os.path.basename(path)[:-3])
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        for (b,) in db.execute("select data from trajectory_metadata_blob"):
            folder = fields(b or b"", {M_FOLDER}).get(M_FOLDER)
            if folder:
                s.cwd = _str(folder[0])
        fallback = None
        for (b,) in db.execute("select step_payload from steps where step_type=? order by idx", (USER_STEP,)):
            f = fields(b or b"", {P_TIME, P_TEXT, P_CHUNK})
            when = (f.get(P_TIME) or [None])[0]
            fallback = fallback or when
            text = (_str(f[P_TEXT][0]) if P_TEXT in f else "".join(_str(x) for x in f.get(P_CHUNK, []))).strip()
            if when and text:
                s.add_prompt(when, text)
        fallback = fallback or os.path.getmtime(path)
        for (b,) in db.execute("select data from gen_metadata order by idx"):
            f = fields(b or b"", {G_FRESH, G_OUT, G_CACHED, G_MODEL, G_TIME})
            one = lambda p: (f.get(p) or [0])[0]
            fallback = one(G_TIME) or fallback  # not every reply has a time: use the one before it
            s.add_tokens(fallback, _str(one(G_MODEL)), one(G_FRESH), one(G_CACHED), one(G_OUT))
    finally:
        db.close()
    return s


def collect(ctx, home):
    sessions, notes, failed, reason, seen = [], [], 0, "", set()
    root = os.path.join(home, ".gemini", "antigravity*", "conversations")
    for path in sorted(glob.glob(os.path.join(root, "*.db"))):
        if os.path.basename(path) in seen:  # the app and the IDE can both hold the same chat
            continue
        seen.add(os.path.basename(path))
        try:
            sessions.append(_read(ctx, path))
        except Exception as e:
            failed, reason = failed + 1, why(e)
    locked = len(glob.glob(os.path.join(root, "*.pb")))
    if locked:
        notes.append(f"{locked} older Antigravity chats are encrypted and could not be read")
    if failed:
        notes.append(f"{failed} Antigravity chats could not be read: {reason}")
    return sessions, notes
