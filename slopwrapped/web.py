"""Official exports from the ChatGPT, Gemini and Claude websites, read straight from the zips.

Web chats are far more personal than coding chats, so much less is kept: counts, times, running jokes, slang
counts (slang.py), and only the words in SAFE. Titles, topics and any other words are dropped here, and this data is never synced.
"""
import glob
import html
import json
import os
import re
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from . import stats
from .model import Session, first_prompts, parse_time
from . import text as T

CHATGPT, GEMINI, CLAUDE = "ChatGPT", "Gemini", "Claude chat"
NAMES = (CHATGPT, GEMINI, CLAUDE)
CHATTY = 600             # longer prompts are often pasted emails or essays: counted, but not used for words or jokes
SCHEDULED_DAYS = 5       # the same prompt at the same time of day on this many days was sent by a timer
TWICE = timedelta(hours=2)
SAFE = stats.GLUE | {w for ws in stats.MOODS.values() for w in ws.split()} | set("""ok okay yes yep nope nah hmm wait actually
basically honestly literally kinda gonna wanna tho thru somehow stuff bit little oh hey hello hi again continue keep explain
simple simpler short shorter longer better fix help wonder feel seem gotta ah ugh omg fr ngl tbh sir mate pretty quite real
super hãy thôi nha nhé vậy ừ""".split())
ZONES = {"UTC": 0, "GMT": 0, "BST": 1, "CET": 1, "CEST": 2, "EET": 2, "EEST": 3, "IST": 5.5, "SGT": 8, "AWST": 8, "JST": 9, "KST": 9,
         "AEST": 10, "ACST": 9.5, "AEDT": 11, "ACDT": 10.5, "NZST": 12, "NZDT": 13, "EST": -5, "EDT": -4, "CST": -6, "CDT": -5,
         "MST": -7, "MDT": -6, "PST": -8, "PDT": -7}
_CELL = re.compile(r'mdl-typography--body-1">(.*?)</div>', re.S)
_WHEN = re.compile(r"<br>([A-Z][a-z]{2} \d{1,2}, \d{4}, \d{1,2}:\d\d:\d\d\s[AP]M) ([\w+:-]+)<br>")
_CHAT = re.compile(r"gemini\.google\.com/(?:app|gem/[\w-]+)/([0-9a-f]+)")
_BUTTONS = {"start research"}
_flat = lambda s: re.sub(r"[\W_]+", "", s.lower())


def _strip(s):
    return html.unescape(re.sub(r"<[^>]+>", " ", s))


def _offset(zone):
    if zone in ZONES:
        return ZONES[zone]
    m = re.fullmatch(r"(?:GMT|UTC)([+-]\d{1,2})(?::(\d\d))?", zone)
    return int(m[1]) + int(m[2] or 0) / 60 * (-1 if m[1][0] == "-" else 1) if m else None


def _chatgpt(convo):
    for node in convo["mapping"].values():
        m = node.get("message") or {}
        role, c, meta = (m.get("author") or {}).get("role"), m.get("content") or {}, m.get("metadata") or {}
        if role in ("user", "assistant") and c.get("content_type") in ("text", "multimodal_text") \
                and not meta.get("is_visually_hidden_from_conversation"):
            text = " ".join(p if isinstance(p, str) else (p.get("text") or "") for p in c.get("parts") or [] if p)
            yield parse_time(m.get("create_time") or convo["create_time"]), role == "user", text.strip()


def _claude(convo):
    for m in convo["chat_messages"]:
        blocks = " ".join(b.get("text") or "" for b in m.get("content") or [] if isinstance(b, dict) and b.get("type") == "text")
        yield parse_time(m.get("created_at") or convo["created_at"]), m.get("sender") == "human", (blocks or m.get("text") or "").strip()


def _gemini(page, bad):
    """My Activity is a flat list, so this returns {chat: messages}."""
    chats = defaultdict(list)
    for i, cell in enumerate(page.split('<div class="outer-cell')[1:]):
        body = _CELL.search(cell)
        if not body or not body[1].startswith("Prompted"):
            continue
        body, when = body[1], _WHEN.search(body[1])
        zone = _offset(when[2]) if when else None
        if zone is None:
            bad["Gemini entries had a date this cannot read"] += 1
            continue
        t = datetime.strptime(re.sub(r"\s", " ", when[1]), "%b %d, %Y, %I:%M:%S %p").replace(tzinfo=timezone(timedelta(hours=zone))).astimezone()
        said = _strip(re.split(r"<br>\s*Attached \d+ file", body[len("Prompted"):when.start()])[0].replace("<br>", "\n")).strip()
        link = _CHAT.search(cell)
        chat = chats[link[1] if link else f"entry {i}"]
        chat.append((t, True, said))
        chat.append((t, False, _strip(body[when.end():])))
    return chats


def read(folder, bad):
    """Every chat in the folder: {(site, chat id): [(time, typed by the person, text)]}. A chat in two exports counts once."""
    chats = {}
    for path in sorted(glob.glob(os.path.join(glob.escape(folder), "*.zip"))):
        try:
            with zipfile.ZipFile(path) as z:
                for name in z.namelist():
                    base = name.rsplit("/", 1)[-1]
                    if re.fullmatch(r"conversations(-\d+)?\.json", base):
                        for c in json.loads(z.read(name)):
                            if "mapping" in c:
                                chats[CHATGPT, c.get("id") or c.get("conversation_id")] = list(_chatgpt(c))
                            elif "chat_messages" in c:
                                chats[CLAUDE, c["uuid"]] = list(_claude(c))
                    elif base == "MyActivity.html" and "Gemini" in name:
                        for k, v in _gemini(z.read(name).decode("utf-8", "ignore"), bad).items():
                            chats[GEMINI, k] = v
                    elif base == "MyActivity.json" and "Gemini" in name:
                        bad["Gemini export is JSON: choose HTML for My Activity in Google Takeout"] += 1
        except (OSError, zipfile.BadZipFile, ValueError, KeyError, TypeError) as e:
            bad[f"zip could not be read ({type(e).__name__})"] += 1
    return chats


def scheduled(chats):
    """Openings of prompts sent by a timer (Gemini scheduled actions, ChatGPT tasks), not by a person."""
    seen = defaultdict(dict)
    for (site, _), msgs in chats.items():
        for t, me, text in msgs:
            if me and len(text) >= 20:
                seen[site, _flat(text[:80])][t.date()] = t.hour * 60 + t.minute
    out = set()
    for k, days in seen.items():
        mins = list(days.values())
        near = max(sum(min(abs(a - b), 1440 - abs(a - b)) <= 45 for b in mins) for a in mins)
        if near >= SCHEDULED_DAYS and near >= 0.8 * len(mins):
            out.add(k)
    return out


def _keep_safe(words):
    """Unlisted words are added together under "", so shares stay right but the words themselves are gone."""
    out = Counter()
    for w, n in words.items():
        out[w if w in SAFE else ""] += n
    return out


def collect(ctx, folder):
    bad, dropped, timers, buttons = Counter(), 0, 0, 0
    chats = read(folder, bad)
    robots, banned = scheduled(chats), [b for b in map(_flat, ctx.exclude) if b]
    sessions, firsts, history, asked = [], [], defaultdict(Counter), defaultdict(list)
    for (site, cid), msgs in sorted(chats.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
        if any(b in _flat(text) for _, _, text in msgs for b in banned):
            dropped += 1  # the whole chat: leaving one mention out would still count the rest
            continue
        s = Session(ctx, site, cid)
        for t, me, text in msgs:
            chatty = text if len(text) <= CHATTY else ""
            if not me:
                s.add_ai_text(T.clean(text))
                continue
            if (site, _flat(text[:80])) in robots:
                timers += 1
                continue
            if text.lower() in _BUTTONS:
                buttons += 1
                continue
            history[site][str(t.year)] += 1
            s.first = min(s.first or t, t)
            if t.year != ctx.year:
                continue
            before = len(s.prompts)
            s.add_prompt(t.isoformat(), chatty)
            if len(s.prompts) > before:
                long = len(text) > T.LONG
                phrase = s.prompts[-1][2]
                safe = phrase and all(w in SAFE for w in T.words(phrase))
                s.prompts[-1][1:] = [0 if long else len(T.words(text, ctx.exclude)), phrase if safe else None]
            if len(text) > 25:
                asked[_flat(text)[:200]].append((t, site))
        s.memes["you"].pop("YOLO", None)  # on the web this is usually the image detection model
        firsts.append(s)
        merged = {}
        for w, (n, d) in s.words.items():
            k = w if w in SAFE else ""
            c = merged.setdefault(k, [0, 0])
            c[0] += n
            c[1] += d
        s.words, s.ai_words = merged, _keep_safe(s.ai_words)
        if s.prompts:
            sessions.append(s)
    twice = sum(any(a[1] != b[1] and abs(a[0] - b[0]) <= TWICE for a in v for b in v) for v in asked.values())
    notes = [f"{n} {k}" for k, n in bad.items()]
    if timers:
        notes.append(f"{timers} web prompts were sent by a timer (the same prompt at the same time every day) and not counted")
    if buttons:
        notes.append(f'{buttons} web prompts were just the "Start research" button and not counted')
    if dropped:
        notes.append(f"{dropped} web chats mentioned an excluded name and were left out")
    if not any(site == CLAUDE for site, _ in chats) and glob.glob(os.path.join(glob.escape(folder), "manifest*.json")):
        notes.append("Claude's manifest file only holds download links. Open each one within 24 hours and put the zips in the same folder")
    return sessions, first_prompts(firsts), {k: dict(sorted(v.items())) for k, v in history.items()}, twice, notes
