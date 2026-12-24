import json
import os
import re
import sqlite3
import sys
import tempfile
import unicodedata
import unittest
import zipfile
from contextlib import redirect_stdout
from datetime import date, datetime, timezone
from functools import partial
from io import StringIO
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "video")]
import tune
from slopwrapped import __main__ as cli
from slopwrapped import cards, github, looks, memes, slang, stats, story, sync, text, web
from slopwrapped.agents import antigravity, claude, codex, cursor, grok
from slopwrapped.model import Context, Session, first_prompts


def varint(n):
    out = b""
    while True:
        out += bytes([n & 127 | (128 if n > 127 else 0)])
        n >>= 7
        if not n:
            return out


def pb(path, value):
    """Encode one value at a nested protobuf field path."""
    f = path[-1]
    data = varint(f << 3) + varint(value) if isinstance(value, int) else varint(f << 3 | 2) + varint(len(value)) + value
    for f in reversed(path[:-1]):
        data = varint(f << 3 | 2) + varint(len(data)) + data
    return data


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = tmp.name
        self.ctx = Context(2026, ["secretproj"])

    def write(self, path, rows):
        path = os.path.join(self.home, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(json.dumps(r) for r in rows))
        return path


class Text(unittest.TestCase):
    def test_private_things_are_dropped(self):
        t = "use key sk-abc123DEF at https://x.io/a C:\\Users\\me\\f.txt me@mail.com `rm x` <pasted_content id=\"1\">hidden</pasted_content> bro"
        self.assertEqual(text.words(t), ["use", "key", "at", "bro"])
        self.assertEqual(text.words("secretproj rocks", ["secretproj"]), ["rocks"])

    def test_phrase(self):
        self.assertEqual(text.phrase("Yes,  push!"), "yes, push")
        self.assertEqual(text.phrase("tiếp tục đi"), "tiếp tục đi")
        for t in ("call 0412345678", "see a/b.txt", "x" * 41, "secretproj go", "!!!"):
            self.assertIsNone(text.phrase(t, ["secretproj"]), t)


class Claude(Base):
    def row(self, uuid, content, **kw):
        return {"type": "user", "uuid": uuid, "sessionId": "s1", "timestamp": "2026-10-05T12:00:00Z", "cwd": "/x/app",
                "message": {"content": content}, "origin": {"kind": "human"}, **kw}

    def ai(self, uuid, mid, when="2026-10-05T12:00:00Z", model="claude-x"):
        return {"type": "assistant", "uuid": uuid, "sessionId": "s1", "timestamp": when, "requestId": mid, "cwd": "/x/app",
                "message": {"id": mid, "model": model, "content": [{"type": "text", "text": "certainly"}],
                            "usage": {"input_tokens": 1, "cache_creation_input_tokens": 2, "cache_read_input_tokens": 30, "output_tokens": 4}}}

    def test_only_typed_prompts_once(self):
        self.write(".claude/projects/a/1.jsonl", [
            self.row("1", "sure"), self.row("2", "robot", origin={"kind": "task-notification"}),
            self.row("3", [{"type": "tool_result", "content": "x"}]), self.row("4", "meta", isMeta=True),
            self.row("5", "old year", timestamp="2025-10-05T12:00:00Z"),
            self.row("6", "hello", cwd="/x/SecretProj"),  # one visit must not drop the whole chat
            self.ai("7", "m1"), self.ai("8", "m1"), self.ai("9", "m2", model="<synthetic>")])
        self.write(".claude/projects/a/2.jsonl", [self.row("1", "sure")])  # the same message in a forked chat
        [s], notes = claude.collect(self.ctx, self.home)
        self.assertEqual([p[2] for p in s.prompts], ["sure"])
        self.assertEqual(dict(s.tokens), {"2026-10|claude-x": [3, 30, 4]})
        self.assertTrue(any("30 days" in n for n in notes))

    def test_history_rescues_only_deleted_chats(self):
        self.write(".claude/projects/a/1.jsonl", [self.row("1", "sure"), self.row("2", "hi", sessionId="s3", cwd="/secretproj")])
        h = {"timestamp": 1780000000000, "project": "/x/app"}
        self.write(".claude/history.jsonl", [{**h, "display": "sure", "sessionId": "s1"}, {**h, "display": "lost one", "sessionId": "s2"},
                                             {**h, "display": "hi", "sessionId": "s3"}])
        got, _ = claude.collect(self.ctx, self.home)
        self.assertEqual(sorted(p[2] for s in got for p in s.prompts), ["lost one", "sure"])


class Codex(Base):
    def test_prompts_and_tokens(self):
        t = "2026-09-01T12:00:00Z"
        usage = lambda total, last: {"type": "event_msg", "timestamp": t, "payload": {"type": "token_count", "info": {
            "total_token_usage": {"total_tokens": total}, "last_token_usage": {"input_tokens": last, "cached_input_tokens": 4, "output_tokens": 1}}}}
        msg = lambda x: {"type": "event_msg", "timestamp": t, "payload": {"type": "item_completed", "item": {"type": "UserMessage", "content": [{"text": x}]}}}
        raw = {"type": "response_item", "timestamp": t, "payload": {"type": "message", "role": "user", "content": [{"text": "go on"}]}}
        meta = lambda src: {"type": "session_meta", "timestamp": t, "payload": {"cwd": "/x/app", "source": src}}
        turn = {"type": "turn_context", "timestamp": t, "payload": {"model": "gpt-x"}}
        self.write(".codex/sessions/a.jsonl", [meta("cli"), turn, raw, msg("# Context from my IDE setup:\nfoo\n" + codex.IDE_MARK + "\ngo on"),
                                               usage(900, 10), usage(900, 10), usage(920, 20)])
        self.write(".codex/sessions/b.jsonl", [meta({"subagent": "review"}), turn, msg("machine text"), usage(9, 5)])
        (a, b), notes = codex.collect(self.ctx, self.home)
        self.assertEqual([p[2] for p in a.prompts], ["go on"])
        self.assertEqual(a.tokens["2026-09|gpt-x"], [22, 8, 2])  # repeated event counted once
        self.assertEqual((b.prompts, b.tokens["2026-09|gpt-x"]), ([], [1, 4, 1]))


class Antigravity(Base):
    def test_db(self):
        d = os.path.join(self.home, ".gemini", "antigravity", "conversations")
        os.makedirs(d)
        open(os.path.join(d, "old.pb"), "w").close()
        db = sqlite3.connect(os.path.join(d, "c1.db"))
        db.executescript("create table steps(idx,step_type,step_payload);create table gen_metadata(idx,data);create table trajectory_metadata_blob(id,data);")
        when = 1786000000  # August 2026
        time = pb(antigravity.P_TIME, when)
        db.execute("insert into trajectory_metadata_blob values('main',?)", (pb(antigravity.M_FOLDER, b"file:///c:/x/app"),))
        db.executemany("insert into steps values(?,?,?)", [(0, 14, time + pb((19, 2), b"keep going")), (1, 14, time + pb((19, 3, 1), b"chunk")),
                                                           (2, 14, time), (3, 15, time + pb((19, 2), b"not mine"))])
        gen = pb((1, 4, 2), 5) + pb((1, 4, 3), 7) + pb((1, 4, 5), 300) + pb((1, 19), b"gemini-x")
        db.execute("insert into gen_metadata values(0,?)", (gen,))
        db.commit(); db.close()
        [s], notes = antigravity.collect(self.ctx, self.home)
        self.assertEqual([p[2] for p in s.prompts], ["keep going", "chunk"])
        self.assertEqual(s.tokens["2026-08|gemini-x"], [5, 300, 7])
        self.assertEqual(s.export()["project"], "app")
        self.assertIn("1 older", notes[0])


class Cursor(Base):
    def test_db(self):
        d = os.path.join(self.home, "AppData", "Roaming", "Cursor", "User", "globalStorage")
        os.makedirs(d)
        db = sqlite3.connect(os.path.join(d, "state.vscdb"))
        db.executescript("create table cursorDiskKV(key text unique, value blob);create table composerHeaders(composerId,isSubagent,value);")
        where = json.dumps({"workspaceIdentifier": {"uri": {"fsPath": "c:\\x\\app"}}})
        db.executemany("insert into composerHeaders values(?,?,?)", [("a", 0, where), ("b", 1, where)])
        say = lambda kind, t, **k: json.dumps({"type": kind, "text": t, "createdAt": "2026-12-03T14:04:00.000Z", **k})
        db.executemany("insert into cursorDiskKV values(?,?)", [
            ("composerData:a", "{}"), ("composerData:b", "{}"), ("composerData:old", json.dumps({"createdAt": 1786000000000})),
            ("bubbleId:a:1", say(1, "keep going", modelInfo={"modelName": "m"})), ("bubbleId:a:2", say(1, "<system_notification>\ndone")),
            ("bubbleId:a:3", say(2, "You're right", tokenCount={"inputTokens": 5, "outputTokens": 7})), ("bubbleId:a:4", None),
            ("bubbleId:b:1", say(1, "from the parent agent")), ("bubbleId:old:1", json.dumps({"type": 1, "text": "older chat"}))])
        db.commit(); db.close()
        sessions, notes = cursor.collect(self.ctx, self.home)
        got = {s.export()["project"]: s for s in sessions if s.prompts}
        self.assertEqual([p[2] for p in got["app"].prompts], ["keep going"])
        self.assertEqual([p[2] for p in got[None].prompts], ["older chat"])
        self.assertEqual(got["app"].tokens["2026-12|m"], [5, 0, 7])
        self.assertEqual(got["app"].memes["ai"]["You're right"], 1)
        self.assertEqual(len(notes), 1)
        self.assertIn("1 Cursor chats were sub-agents", notes[0])


class Grok(Base):
    def test_scripts_count_tokens_but_not_prompts(self):
        row = lambda sid, t, bash=False: {"timestamp": "2026-12-12T16:28:29.923337300Z", "session_id": sid, "prompt": t, "is_bash": bash}
        self.write(".grok/sessions/C%3A%5Cx%5Capp/prompt_history.jsonl", [row("me", "ship it"), row("me", "ls", True), row("robot", "fix this")])
        use = {"inputTokens": 100, "cachedReadTokens": 80, "outputTokens": 9, "reasoningTokens": 4}
        for sid in ("me", "robot"):
            d = f".grok/agent-host/sessions/{sid}/"
            self.write(d + "meta.json", [{"workspacePaths": ["C:\\x\\app"]}])
            self.write(d + "usage.json", [{"turns": [{"endedAt": "2026-12-12T16:45:33.626590200+00:00", "modelUsage": {"grok-x": use}}]}])
        self.write(".grok/agent-host/sessions/robot/grok-headless", [])
        sessions, notes = grok.collect(self.ctx, self.home)
        self.assertEqual([[p[2] for p in s.prompts] for s in sessions], [["ship it"], []])
        self.assertEqual([s.tokens["2026-12|grok-x"] for s in sessions], [[20, 80, 9]] * 2)
        self.assertEqual({s.export()["project"] for s in sessions}, {"app"})
        self.assertIn("1 Grok Build sessions", notes[0])


class Web(Base):
    def zip(self, name, files):
        with zipfile.ZipFile(os.path.join(self.home, name), "w") as z:
            for k, v in files.items():
                z.writestr(k, v if isinstance(v, str) else json.dumps(v))

    def test_three_sites(self):
        node = lambda role, t, at, **meta: {"message": {"author": {"role": role}, "create_time": at, "metadata": meta,
                                                        "content": {"content_type": "text", "parts": [t]}}}
        at = 1786000000  # 6 August 2026, 07:06 UTC
        same = "why does my cat stare at the wall"
        self.zip("chatgpt.zip", {"conversations-000.json": [
            {"id": "a", "create_time": at, "mapping": {"0": {"message": None}, "1": node("user", same, at), "2": node("assistant", "Great question!", at),
                                                       "3": node("user", "hidden", at, is_visually_hidden_from_conversation=True),
                                                       "4": node("user", "old one", at - 366 * 86400)}},
            {"id": "b", "create_time": at, "mapping": {"1": node("user", "notes for Secret-Proj", at), "2": node("user", "more", at)}}]})
        cell = lambda t, when, chat: ('<div class="outer-cell x"><div class="content-cell mdl-typography--body-1">Prompted ' + t + "<br>" + when
                                      + "<br><p>You&#39;re absolutely right</p></div>https://gemini.google.com/app/" + chat + "</div>")
        page = "".join([cell(same + "?", "Aug 6, 2026, 6:30:00\u202fPM AEDT", "aa"), cell("Start research", "Aug 6, 2026, 6:31:00 PM AEDT", "aa"),
                        cell("idk please help Samplecorp", "Aug 6, 2026, 6:32:00 PM GMT+11", "aa"), cell("x", "Aug 6, 2026, 6:32:00 PM ???", "aa")]
                       + [cell("send me the daily homework", f"Sep {d}, 2026, 10:0{d}:00 PM AEST", "bb") for d in range(1, 8)])
        self.zip("takeout.zip", {"Takeout/My Activity/Gemini Apps/MyActivity.html": page})
        self.zip("claude.zip", {"conversations.json": [{"uuid": "c", "created_at": "2026-08-06T07:00:00Z", "chat_messages": [
            {"sender": "human", "text": "", "content": [{"type": "text", "text": "yes please"}], "created_at": "2026-08-06T07:00:00Z"},
            {"sender": "assistant", "text": "ok", "created_at": "2026-08-06T07:00:05Z"}]}]})
        sessions, first, years, twice, notes = web.collect(self.ctx, self.home)
        self.assertEqual(set(first), {s.agent for s in sessions})
        got = {s.agent: s for s in sessions}
        self.assertEqual({k: len(s.prompts) for k, s in got.items()}, {"ChatGPT": 1, "Gemini": 2, "Claude chat": 1})
        self.assertEqual(years["ChatGPT"], {"2025": 1, "2026": 1})
        self.assertEqual(twice, 1)
        self.assertEqual([p[2] for p in got["Claude chat"].prompts], ["yes please"])
        self.assertEqual(got["Gemini"].memes["ai"]["You're absolutely right"], 3)
        self.assertEqual(datetime.fromisoformat(got["Gemini"].prompts[0][0]).timestamp(), datetime(2026, 8, 6, 7, 30, tzinfo=timezone.utc).timestamp())
        for part in ("7 web prompts were sent by a timer", "1 web prompts were just", "1 web chats mentioned an excluded", "1 Gemini entries had a date"):
            self.assertTrue(any(part in n for n in notes), (part, notes))
        kept = json.dumps([s.export() for s in sessions]).lower()
        for private in ("samplecorp", "cat", "stare", "secret"):
            self.assertNotIn(private, kept)
        self.assertIn('"idk"', kept)
        doc = {"machine": "web", "year": 2026, "generated": "x", "notes": [], "github": None, "sessions": [s.export() for s in sessions],
               "web": {"sites": sorted(got), "by_year": years, "asked_twice": twice}}
        f = stats.build([doc], date(2026, 12, 1))
        self.assertEqual((f["computers"], f["web"]["prompts"], f["web"]["coding_prompts"], f["months"]["2026-08"]["web_prompts"]), (0, 4, 0, 4))


class GitHub(unittest.TestCase):
    def test_own_commits(self):
        c = lambda msg, who="Me", parents=1, a=10: {"message": msg, "additions": a, "deletions": 0, "committedDate": "2026-09-01T12:00:00Z",
                                                    "parents": {"totalCount": parents}, "author": {"user": {"login": who}}}
        got = github.own_commits([c("a"), c("a"), c("m", parents=2), c("b", who="friend"), c("c\n\nCo-Authored-By: Claude <x>"),
                                  {**c("d"), "author": {"user": None}}], "me")
        self.assertEqual(sorted(x[3] for x in got), [False, True])

    def test_excluded_and_empty_repos(self):
        repo = lambda n, empty=False: {"name": n, "nameWithOwner": "me/" + n, "isPrivate": False, "isEmpty": empty, "createdAt": "2026-01-02T00:00:00Z",
                                       "pushedAt": "2026-02-02T00:00:00Z", "primaryLanguage": None}
        end = {"hasNextPage": False, "endCursor": None}

        def gql(q, **kw):
            if q == github.REPOS:
                return {"viewer": {"login": "me", "repositories": {"pageInfo": end, "nodes": [repo("ok"), repo("SecretProj"), repo(sync.REPO), repo("e", True)]}}}
            return {"repository": {"defaultBranchRef": {"target": {"history": {"pageInfo": end, "nodes": []}}}}}
        got, notes = github.collect(Context(2026, ["secretproj"]), gql)
        self.assertEqual([r["name"] for r in got["repos"]], ["ok"])
        self.assertNotIn("secret", str(notes).lower())


class Stats(unittest.TestCase):
    def export(self, machine, sessions, gh=None, generated="1"):
        return {"year": 2026, "machine": machine, "generated": generated, "sessions": sessions, "github": gh, "notes": []}

    def session(self, sid, texts, when="2026-03-02T02:30:00"):
        s = Session(Context(2026), "Codex", sid, "/x/hidden")
        for t in texts:
            s.add_prompt(when, t)
        s.add_tokens(when, "m", 1, 2, 3)
        s.add_ai_text("the file is done and the test is done")
        return json.loads(json.dumps(s.export()))

    def repo(self, name, commits, private=False):
        return {"name": name, "private": private, "created": "2026-03-01T00:00:00+00:00", "pushed": "2026-03-05T00:00:00+00:00", "language": "Go",
                "commits": commits}

    def build(self):
        day = "2026-03-0%dT12:00:00+00:00"
        gh = {"login": "me", "repos": [self.repo("hand", [[day % 2, 100, 0, False]]), self.repo("fast", [[day % 2, 3000, 0, False], [day % 3, 90000, 0, False]]),
                                       self.repo("hidden", [["2026-02-01T12:00:00+00:00", 900, 0, True]], True)]}
        a, b = self.session("1", ["bro the file"] * 2), self.session("1", ["bro the file"] * 3)
        return stats.build([self.export("a", [a, self.session("2", ["sure"])], gh), self.export("b", [b])], today=date(2026, 6, 15))

    def test_merge_and_totals(self):
        f = self.build()
        self.assertEqual((f["totals"]["prompts"], f["computers"], f["totals"]["tokens"]["total"]), (4, 2, 12))
        self.assertEqual(f["rhythm"]["night_percent"], 100)
        self.assertEqual(len(f["months"]), 6)
        self.assertTrue(f["months"]["2026-02"]["evidence_destroyed"])
        self.assertEqual(f["vocabulary"]["signature_words"][0]["word"] if f["vocabulary"]["signature_words"] else "bro", "bro")

    def test_slop(self):
        f = self.build()
        self.assertEqual({r["name"]: r["verdict"] for r in f["repos"]}, {"hand": "human", "fast": "suspicious", None: "certified slop"})
        self.assertEqual(f["slop"]["lines"], {"certified slop": 900, "suspicious": 3000, "human": 100, "bulk_left_out": 90000})
        self.assertNotIn("hidden", json.dumps(f))  # private repo and folder names never reach the facts

    def test_streak(self):
        self.assertEqual(stats.streak({date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 5)})["days"], 2)
        self.assertEqual(stats.streak(set())["days"], 0)

    def test_empty(self):
        self.assertEqual(stats.build([self.export("a", [])], today=date(2026, 6, 1))["totals"]["prompts"], 0)

    def test_story_check(self):
        f = self.build()
        good = {"archetype": {"name": "The Sure Guy"}, "months": {m: {"title": "Quiet", "line": "4 prompts"} for m in f["months"]}}
        self.assertEqual(story.check(good, f), [])
        good["roast"] = "You wrote 777 prompts about Secretproj"
        self.assertEqual(len(story.check(good, f, ["secretproj"])), 2)
        del good["months"]["2026-01"]
        self.assertIn("2026-01 has no title", story.check(good, f))


class Memes(unittest.TestCase):
    def test_count(self):
        self.assertEqual(memes.count("you", "Build it, make no mistakes. keep going"), {"make no mistakes": 1, "continue / keep going": 1})
        self.assertEqual(memes.count("ai", "You\u2019re absolutely right! Production-ready."), {"You're absolutely right": 1, "production-ready": 1})
        self.assertEqual(memes.count("you", "open the browser, it is not in the notes"), {})
        self.assertEqual(memes.count("you", "it still doesn't work"), {"still not working": 1})


class Slang(unittest.TestCase):
    def test_ordinary_and_technical_words_are_not_slang(self):
        for t in ("cap the limit based on the mid value", "train yolo on this dataset", "deploy to us-east-2 in ohio", "bet on the epic in jira",
                  "sigma is the standard deviation", "6-7 July", "fire the event", "the chat is cooked up by a recipe app"):
            self.assertEqual(slang.count(t), {}, t)
        self.assertEqual(slang.count("ngl it\u2019s giving yolo, ship it no cap"), {"ngl": 1, "it's giving": 1, "yolo": 1, "no cap": 1})

    def test_mix(self):
        g = slang.bands({"tho": 50, "idk": 42, "yk": 17, "haha": 16, "regards": 9, "omg": 4})
        self.assertEqual((g["top"], sum(g["mix"].values())), ("genz", 100))
        self.assertNotIn("regards", g["evidence"])
        self.assertEqual(slang.bands({"idk": 3})["top"], "ageless")
        self.assertEqual(slang.bands({"kindly": 8, "asap": 1, "lol": 9, "omg": 9})["top"], "millennial")  # "kindly" alone is weak

    def test_old_exports_use_single_words_only(self):
        self.assertEqual(slang.from_words({"ngl": [2, 1], "yolo": [9, 9], "bet": [5, 5]}), {"ngl": 2})


class Looks(unittest.TestCase):
    D = looks.DATA

    def test_every_look_is_complete(self):
        self.assertEqual(len(looks.LOOKS), len(self.D["looks"]) + len(self.D["age_looks"]))
        for x in looks.LOOKS.values():
            self.assertEqual(looks.resolve(x["id"], ["classic"])[1], None, x["id"])
            for k in ("name", "caption", "roast", "trigger", "rarity", *looks.KINDS):
                self.assertTrue(x[k], (x["id"], k))
            for stat, op, want in x["rule"]:
                self.assertIn(op, looks._OPS)
                self.assertIn("rate_keep_going" if stat.startswith("rate_") else stat, self.D["stats"])
        for x in [*self.D["bands"].values(), *self.D["personas"].values()]:
            self.assertIn(x["look"], looks.LOOKS)
        self.assertEqual(set(slang.BANDS) | {"ageless"}, set(self.D["bands"]))

    def test_drawings_use_known_colours_and_nothing_from_outside(self):
        art = json.dumps(self.D["layers"])
        self.assertEqual(set(re.findall(r"\$([a-z]\w*)", art)) - {"ink", "paper", "slop", "lite", "dark", "pop", "pop2", "pat", "bg", "line"}, set())
        self.assertIsNone(re.search(r"https?:|<script|<image|onload|href", art))

    def test_text_is_readable_on_every_background(self):
        def light(h):
            h = h[1:] if len(h) == 7 else "".join(c * 2 for c in h[1:])
            v = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
            return sum(k * (x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4) for k, x in zip((.2126, .7152, .0722), v))
        ratio = lambda a, b: (max(light(a), light(b)) + .05) / (min(light(a), light(b)) + .05)
        for name, p in self.D["layers"]["palettes"].items():
            for bg in p["bg"]:
                self.assertGreaterEqual(max(ratio(p["ink"], bg), ratio(p["paper"], bg)), 4.5, (name, bg))
            self.assertGreaterEqual(ratio(p["ink"], p["paper"]), 7, name)

    def test_picking_and_swapping(self):
        self.assertEqual(looks.matches({}), ["classic"])
        self.assertEqual(looks.matches({"tokens": 6e9, "top_language": "Python"}), ["mothership", "gorgon"])
        self.assertNotIn("gorgon", looks.matches({"top_language": None}))
        self.assertEqual(looks.resolve({"palette": "forest"}, ["gorgon"])[0]["palette"], "forest")
        for bad in ("nope", {"palette": "nope"}, {"colour": "red"}, {"id": "cultivator", "body": "crt"}):
            self.assertTrue(looks.resolve(bad, ["classic"])[1], bad)

    def test_sign_is_the_accounts_birthday(self):
        self.assertEqual(looks.sign("2023-08-07"), {"first_prompt": "2023-08-07", "western": "leo", "chinese": "rabbit", "vietnamese": "cat"})
        self.assertEqual(looks.sign("2026-01-05")["western"], "capricorn")
        self.assertEqual(looks.sign("2024-02-09")["chinese"], "rabbit")   # the day before lunar new year
        self.assertEqual(looks.sign("2024-02-10")["chinese"], "dragon")

    def test_first_prompt_can_be_from_an_older_year(self):
        s = Session(Context(2026), "Codex", "a")
        s.add_prompt("2024-05-01T12:00:00Z", "hello")
        self.assertEqual((s.prompts, first_prompts([s])), ([], {"Codex": "2024-05-01"}))

    def test_personas_show_only_counts(self):
        def chats(n, hour, words, count):
            return [{"key": f"{hour}{i}", "agent": "Codex", "project": "secretthing", "tokens": {}, "ai_words": {}, "words": words,
                     "prompts": [[f"2026-03-0{1 + i % 5}T{hour:02}:00:00+00:00", count, "a private phrase"]] * 3} for i in range(n)]
        got = stats.personas(chats(8, 2, {}, 20) + chats(6, 14, {"please": [6, 3]}, 20) + chats(2, 14, {}, 200), set(), set())
        self.assertEqual([(p["id"], p["chats"]) for p in got], [("night", 8), ("polite", 6)])
        self.assertEqual(got[1]["habit"], "Kind word every prompt")
        self.assertNotIn("private", json.dumps(got) + json.dumps(got).replace("secretthing", "private"))
        self.assertEqual(stats.personas(chats(8, 2, {}, 20), set(), set()), [])


class FakeGitHub:
    """Enough of `gh` for sync: one account, one repo."""
    def __init__(self, private=True):
        self.files, self.made, self.private = {}, False, private

    def __call__(self, args, data=None):
        if args[:2] == ["api", "user"]:
            return b"me\n"
        if args[:2] == ["repo", "create"]:
            assert "--private" in args
            self.made = True
            return b""
        if "PUT" in args:
            body, name = json.loads(data), args[3].split("/contents/")[1]
            if name in self.files and "sha" not in body:
                raise RuntimeError("409")
            self.files[name] = __import__("base64").b64decode(body["content"])
            return b"{}"
        if args[1].endswith("/contents"):
            return json.dumps([{"name": n, "sha": "x"} for n in self.files]).encode()
        if "/contents/" in args[1]:
            return self.files[args[1].split("/contents/")[1]]
        if not self.made:
            raise RuntimeError("HTTP 404")
        return json.dumps({"private": self.private}).encode()


class Sync(Base):
    def test_two_computers(self):
        gh = FakeGitHub()
        a = sync.Sync(gh); a.open()
        self.assertEqual(a.excludes(["Client"]), ["client"])
        a.write("export-a-2026.json", b"1")
        b = sync.Sync(gh); b.open()
        self.assertEqual(b.excludes([]), ["client"])  # the new computer learns what to leave out
        self.assertEqual([os.path.basename(p) for p in b.pull(self.home, 2026, "export-b-2026.json")], ["export-a-2026.json"])
        self.assertEqual(b.pull(self.home, 2025, ""), [])
        b.write("export-a-2026.json", b"2")
        self.assertEqual(gh.files["export-a-2026.json"], b"2")

    def test_refuses_public_repo(self):
        with self.assertRaises(RuntimeError):
            sync.Sync(FakeGitHub(private=False)).open()


class Cards(unittest.TestCase):
    def test_data_cannot_break_out_of_the_page(self):
        html = cards.render({"year": 2026}, {"slop_line": "</script><b>"})
        self.assertIn("\\u003c/script>\\u003cb>", html)
        self.assertNotIn("/*LOOKS*/", html)
        self.assertNotIn("</script><b>", html)
        self.assertNotIn("__DATA__", html)


class Sharing(Base):
    """A made-up person whose private names are everywhere the tool looks. None may reach the page they send to friends."""
    PRIVATE = ("priya", "zephyrbank", "acme", "moonbase", "jdoe")  # a colleague, a client, a private repo, a folder, the user name

    def setUp(self):
        super().setUp()
        self.out, self.config = os.path.join(self.home, "out"), os.path.join(self.home, "config.json")
        for k in ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "GROK_HOME"):  # or the tests would read this computer's real history
            p = mock.patch.dict(os.environ); p.start(); self.addCleanup(p.stop)
            os.environ.pop(k, None)
        rows, typed = [], ["bro ask priya about zephyrbank", "email priya", "fix acme billing", "bro push it", "pls fix it", "idk just ship it", "wtf bro",
                           "ngl moonbase is sus"]
        for i in range(8):
            for j, t in enumerate(typed):
                row = {"sessionId": f"s{i}", "timestamp": f"2026-0{1 + i % 6}-1{j}T12:00:00Z", "cwd": "C:\\Users\\jdoe\\moonbase"}
                rows += [{**row, "type": "user", "uuid": f"u{i}{j}", "origin": {"kind": "human"}, "message": {"content": t}},
                         {**row, "type": "assistant", "uuid": f"a{i}{j}", "message": {"content": [{"type": "text", "text": "The file is done and tested."}]}}]
        self.write(".claude/projects/a/1.jsonl", rows)
        self.locked = self.write(".codex/sessions/jdoe.jsonl.zst", [])

    def gql(self, q, **kw):
        repo = lambda n, private: {"name": n, "nameWithOwner": "jdoe/" + n, "isPrivate": private, "isEmpty": False, "primaryLanguage": {"name": "Go"},
                                   "createdAt": "2026-01-02T00:00:00Z", "pushedAt": "2026-01-03T00:00:00Z"}
        if q == github.REPOS:
            return {"viewer": {"login": "jdoe", "repositories": {"pageInfo": {"hasNextPage": False}, "nodes": [repo("toy", False), repo("acme-billing", True)]}}}
        commit = {"message": "x", "additions": 9, "deletions": 0, "committedDate": "2026-01-02T12:00:00Z", "parents": {"totalCount": 1}, "author": {"user": {"login": "jdoe"}}}
        more = {"hasNextPage": kw["n"] == "acme-billing", "endCursor": "x"}  # so long that the tool stops early and says so
        return {"repository": {"defaultBranchRef": {"target": {"history": {"pageInfo": more, "nodes": [commit]}}}}}

    def cli(self, *args):
        said = StringIO()
        argv = ["slopwrapped", *args, "--home", self.home, "--out", self.out, "--config", self.config, "--year", "2026", "--machine", "test"]
        with mock.patch.object(sys, "argv", argv), redirect_stdout(said), \
                mock.patch.object(github, "collect", partial(github.collect, gql=self.gql)), \
                mock.patch.object(codex, "open_zst", side_effect=PermissionError(13, "Permission denied", self.locked)):
            try:
                cli.main()
            except SystemExit as e:
                if e.code not in (0, 1):
                    raise
        return said.getvalue()

    def read(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8") as f:
            return f.read()

    def make(self, **config):
        self.write("config.json", [config])
        for step in ("collect", "facts", "cards"):
            said = self.cli(step)
            if step == "facts":
                self.said = said
        return json.loads(self.read("facts.json")), self.read("wrapped.html")

    def test_no_private_name_or_path_reaches_the_cards(self):
        facts, page = self.make()
        self.assertEqual(facts["totals"]["prompts"], 64)
        self.assertTrue(any("Codex files could not be read" in n for n in facts["notes"]), facts["notes"])
        self.assertTrue(any("only the newest" in n for n in facts["notes"]), facts["notes"])
        for name in self.PRIVATE:
            self.assertNotIn(name, page.lower())
            self.assertNotIn(name, json.dumps(facts).lower())
        self.assertIn("bro", [w["word"] for w in facts["vocabulary"]["signature_words"]])
        self.assertIn('"toy"', page)  # a public repo may be on the graveyard card

    def test_the_page_holds_only_what_the_cards_draw(self):
        facts, page = self.make()
        data = json.loads(page.split('type="application/json">')[1].split("</script>")[0])
        for key in ("notes", "repos", "models", "looks"):
            self.assertIn(key, facts)
            self.assertNotIn(key, data["facts"])
        self.assertGreater(len(facts["vocabulary"]["favourite_prompts"]), 1)
        self.assertEqual(len(data["facts"]["vocabulary"]["favourite_prompts"]), 1)

    def test_held_back_words_need_a_yes(self):
        self.make()
        self.assertIn("priya", self.said)
        facts, page = self.make(show=["Priya"])
        self.assertIn('"priya"', page)
        self.assertNotIn("zephyrbank", page)
        self.assertNotIn("priya", self.make(show=["Priya"], exclude=["priya"])[1])  # leaving out wins

    def test_the_story_cannot_name_them_either(self):
        facts, _ = self.make()
        good = {"archetype": {"name": "The Bro"}, "months": {m: {"title": "Quiet"} for m in facts["months"]}, "roasts": ["You said push it to an app."]}
        self.write("out/story.json", [good])
        self.assertEqual(self.cli("check").strip(), "ok")
        self.write("out/story.json", [{**good, "roasts": ["Priya fixed Acme Billing on the moonbase."]}])
        said = self.cli("check")
        for name in ("priya", "acme-billing", "moonbase"):
            self.assertIn(f'mentions "{name}"', said)

    def test_no_github_means_no_github(self):
        with mock.patch.object(sync, "Sync", side_effect=AssertionError("GitHub was asked")):
            self.cli("run", "--no-github")
            self.write("config.json", [{"sync": True}])  # syncing was turned on earlier: --no-github still wins
            self.assertIn("skipped", self.cli("run", "--no-github"))

    def test_a_name_is_found_however_it_is_written(self):
        facts, _ = self.make()
        held = {"names": ["ZephyrPay", unicodedata.normalize("NFD", "Hải-app")], "words": ["vy", "nguyễn"]}
        check = lambda line: story.check({"archetype": {}, "months": {m: {"title": "Quiet"} for m in facts["months"]}, "roasts": [line]}, facts, held=held)
        for line in ("Zephyr Pay again", "zephyr-pay again", "Vy broke it", "Hải App is back", unicodedata.normalize("NFD", "Nguyễn helped")):
            self.assertTrue(check(line), line)
        self.assertEqual(check("Every heavy app needs pay and a zephyr."), [])

    def test_facts_from_an_older_version_make_no_cards(self):
        self.make()
        os.remove(os.path.join(self.out, "wrapped.html"))
        os.remove(os.path.join(self.out, "held-back.json"))  # older versions never wrote it
        self.write("out/story.json", [{"months": {}}])
        for step in ("cards", "check"):
            with self.assertRaisesRegex(SystemExit, "older version"):
                self.cli(step)
        self.assertFalse(os.path.exists(os.path.join(self.out, "wrapped.html")))


class Tune(unittest.TestCase):
    def read(self, *path):
        with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
            return f.read()

    def test_note_names(self):
        self.assertEqual([tune.midi(n) for n in ("C4", "A4", "Bb2", "C#5", "H2", 60)], [60, 69, 46, 73, None, None])

    def test_default_and_the_example_in_the_docs(self):
        example = json.loads(self.read("AGENTS.md").split("## Music")[1].split("```json")[1].split("```")[0])
        self.assertEqual(tune.check(tune.DEFAULT), [])
        self.assertEqual(tune.check(example), [])

    def test_mistakes_are_explained(self):
        for bad in ({"tempo": 90}, {"chords": []}, {"chords": [["C5", "E4", "G4", "B4"]]}, {"chords": [["C3", "x", "G4", "B4"]]},
                    {"melody": [[[16, "C5"]]]}, {"melody": [[["C5", 0]]]}, {"melody": [3]}, {"bass": [[0, 0]]}, {"bass": 1},
                    {"kick": [True]}, {"hats": "all"}, {"lead": []}, {"swing": 50}, {"levels": {"drums": "loud"}}, []):
            self.assertEqual(len(tune.check(bad)), 1, bad)

    def test_every_card_change_lands_on_a_step(self):
        scenes = self.read("video", "timeline.js").split("SCENES=[")[1].split("]];")[0]
        lengths = [float(x) for x in re.findall(r"',([\d.]+)", scenes)]
        self.assertGreater(len(lengths), 10)
        for x in lengths:
            self.assertAlmostEqual(x / .2, round(x / .2))


if __name__ == "__main__":
    unittest.main()
