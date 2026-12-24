"""The one shape every agent adapter produces."""
import hashlib
import re
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime

from . import memes, slang
from . import text as T


def parse_time(v):
    """ISO string or unix seconds/milliseconds -> local, timezone-aware datetime."""
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v / 1000 if v > 1e11 else v).astimezone()
    v = re.sub(r"\.(\d+)", lambda m: "." + m[1][:6].ljust(6, "0"), v)  # before 3.11 Python reads only 3 or 6 decimals; Grok writes 9
    return datetime.fromisoformat(v.replace("Z", "+00:00")).astimezone()


def why(e):
    """Why something failed, without the file path or command Python adds: notes are kept in the exports and the facts."""
    if isinstance(e, OSError):
        return e.strerror or type(e).__name__
    return str(e) if isinstance(e, (RuntimeError, sqlite3.Error)) else type(e).__name__


class Context:
    def __init__(self, year, exclude=()):
        self.year, self.exclude = year, tuple(e.lower() for e in exclude if e)

    def excluded(self, path):
        return any(e in (path or "").lower() for e in self.exclude)


class Session:
    """One chat. Holds counts only: raw prompt text never leaves add_prompt()."""

    def __init__(self, ctx, agent, sid, cwd=None):
        self.ctx, self.agent, self.cwd = ctx, agent, cwd
        self.key = hashlib.sha256(f"{agent}:{sid}".encode()).hexdigest()[:16]
        self.prompts, self.words, self.ai_words = [], {}, Counter()
        self.memes = {"you": Counter(), "ai": Counter()}
        self.slang = Counter()
        self.first = None  # the oldest prompt of any year, for the account's birthday
        self.tokens = defaultdict(lambda: [0, 0, 0])  # "month|model" -> fresh input, cached input, output

    def add_prompt(self, when, text):
        when = parse_time(when)
        self.first = min(self.first or when, when)
        if when.year != self.ctx.year:
            return
        self.slang.update(slang.count(T.plain(text)))
        long = len(text) > T.LONG
        ws = [] if long else T.words(text, self.ctx.exclude)
        self.prompts.append([when.isoformat(timespec="seconds"), len(ws), None if long else T.phrase(text, self.ctx.exclude)])
        for w, n in Counter(ws).items():
            c = self.words.setdefault(w, [0, 0])
            c[0] += n
            c[1] += 1  # in how many prompts
        if not long:
            self.memes["you"].update(memes.count("you", T.clean(text)))

    def add_ai_text(self, text):
        self.memes["ai"].update(memes.count("ai", text))
        self.ai_words.update(T.words(text, self.ctx.exclude))

    def add_tokens(self, when, model, fresh, cached, out):
        when = parse_time(when)
        if when.year == self.ctx.year and (fresh or cached or out):
            t = self.tokens[f"{when:%Y-%m}|{model or 'unknown'}"]
            t[0] += fresh; t[1] += cached; t[2] += out

    def export(self):
        name = (self.cwd or "").replace("\\", "/").rstrip("/").split("/")[-1] or None
        return {"key": self.key, "agent": self.agent, "project": name, "prompts": sorted(self.prompts),
                "words": self.words, "ai_words": dict(self.ai_words), "tokens": dict(self.tokens),
                "memes": {k: dict(v) for k, v in self.memes.items()}, "slang": dict(self.slang)}


def first_prompts(sessions):
    """{agent: day of its oldest prompt}"""
    out = {}
    for s in sessions:
        if s.first:
            day = s.first.date().isoformat()
            out[s.agent] = min(out.get(s.agent, day), day)
    return out
