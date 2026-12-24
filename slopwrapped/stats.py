"""Exports from one or more computers -> facts.json, the only numbers a wrap-up may use."""
import math
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from statistics import median

from . import looks, share, slang

AGENT_LINES_PER_DAY = 1000   # above this a repo is "suspicious" even without AI tags
BULK_COMMIT = 5000           # bigger commits are usually data, lockfiles or imports
NIGHT = range(0, 5)
GRAVE_DAYS = 60
GLUE = set("""the an and or but if of to in on at by for from with as is are was were be been am it its it's this that that's these
those there there's here he she they them their we we're our you your you're me my mine i'm i'll i've us do does did don't didn't doesn't
have has had can could can't will would should shall may might must not no so then than too very also just like some any all more most
much many other same what which who how when where why because while about into out up down over after before again only even
well will one two new now get got make made go going want need see look know think try use using say said let let's give put take
still already really something anything everything things thing something's right first back way own im dont cant ive thats its
something maybe able both each every few while since through
có là để thì không của và cho này đó với được một các những cái mà như cũng đã đang sẽ rồi ở trong ra vào nó mình tôi em anh bạn
làm phần khi nếu hay hoặc nên cần phải thể lại đi vì từ người gì nào""".split())
MOODS = {
    "polite": "please pls plz thank thanks thankyou sorry appreciate ơn",
    "hype": "perfect nice awesome amazing great love cool wow lets accelerate swarm ship",
    "annoyed": "wrong bad broken ruin ruining ruined ugly stupid terrible useless worse hate wtf",
    "swearing": "fuck fucking shit shitty damn crap bullshit",
    "unsure": "idk maybe guess dunno unsure confused",
    "chill": "bro dude lol haha hahaha lmao yk yeah",
}
MOOD_WORDS = {w for ws in MOODS.values() for w in ws.split()}
ORDINARY = GLUE | MOOD_WORDS | share.EVERYDAY | share.MORE | share.CODING  # nothing else is shown unless the person allows it


def merge(exports):
    """One chat seen on two computers counts once: the copy with more prompts (then more tokens) wins."""
    best = {}
    for e in exports:
        for s in e["sessions"]:
            size = (len(s["prompts"]), sum(map(sum, s["tokens"].values())))
            if s["key"] not in best or size > best[s["key"]][0]:
                best[s["key"]] = (size, s)
    gh = [e for e in exports if e.get("github")]
    github = max(gh, key=lambda e: e["generated"])["github"] if gh else None
    return [s for _, s in best.values()], github


def streak(days):
    """Longest run of consecutive days: (length, first day, last day)."""
    best, run, prev = (0, None, None), 0, None
    for d in sorted(days):
        run = run + 1 if prev and d - prev == timedelta(days=1) else 1
        prev = d
        if run > best[0]:
            best = (run, (d - timedelta(days=run - 1)).isoformat(), d.isoformat())
    return {"days": best[0], "from": best[1], "to": best[2]}


def signature_words(sessions, min_prompts=5):
    """Words the person uses far more than their agents do in the same chats. Many are names, so filter them before showing any."""
    mine, docs, theirs = Counter(), Counter(), Counter()
    for s in sessions:
        theirs.update(s["ai_words"])
        for w, (n, d) in s["words"].items():
            mine[w] += n
            docs[w] += d
    n, m = sum(mine.values()) or 1, sum(theirs.values()) or 1
    out = []
    for w, c in mine.items():
        if docs[w] < min_prompts or w in GLUE or len(w) < 2:
            continue
        times = (c / n) / ((theirs[w] + 1) / m)  # how many times more often than the agents
        if times >= 2:
            out.append({"word": w, "count": c, "prompts": docs[w], "times_more_than_ai": round(times, 1),
                        "score": round(math.log2(times) * math.sqrt(docs[w]), 1)})  # size for a word cloud
    return sorted(out, key=lambda x: -x["score"])


def held_back(exports, show=(), exclude=()):
    """What build() leaves out: private repo and folder names, and favourite words that could be a name."""
    sessions, github = merge(exports)
    names = share.private_names(sessions, github)
    ok = share.may_show(ORDINARY, names, show, exclude)
    shown = {x.lower() for x in show}
    return {"names": sorted(n for n in names if n.lower() not in shown), "words": [w["word"] for w in signature_words(sessions) if not ok(w["word"])]}


def repo_facts(r, year):
    commits = r["commits"]
    normal = [c for c in commits if c[1] < BULK_COMMIT]
    days = {c[0][:10] for c in normal}
    per_day = round(sum(c[1] for c in normal) / len(days)) if days else 0
    tagged = sum(c[3] for c in commits)
    kind = "certified slop" if commits and tagged * 2 >= len(commits) else "suspicious" if per_day >= AGENT_LINES_PER_DAY else "human"
    return {"name": None if r["private"] else r["name"], "private": r["private"], "language": r["language"],
            "created": r["created"][:10], "last_push": r["pushed"][:10], "commits": len(commits), "ai_tagged": tagged,
            "active_days": len({c[0][:10] for c in commits}), "lines_per_active_day": per_day,
            "verdict": kind if commits else "no commits"}


def personas(sessions, web_names, new_repos):
    """A few characters who share the account. Each chat goes to the one it fits best; topics are never looked at."""
    groups = defaultdict(list)
    for s in sessions:
        times, n = [datetime.fromisoformat(p[0]) for p in s["prompts"]], len(s["prompts"])
        if not n:
            continue
        said = lambda ws, s=s: sum(s["words"].get(w, [0])[0] for w in ws.split())
        rate = lambda ws: said(ws) / (n + 2)  # + 2, so one "maybe" in a one-line chat does not decide it
        lengths, is_web = [p[1] for p in s["prompts"] if p[1]], s["agent"] in web_names
        typical = median(lengths) if lengths else 0
        fits = {"night": 2 * sum(t.hour in NIGHT for t in times) / n, "polite": rate(MOODS["polite"]) / .2,
                "masher": 4 / typical if typical and not is_web and n > 1 else 0, "essay": typical / 80,
                "maybe": rate("idk maybe") / .15, "loud": rate(MOODS["swearing"]) / .05,
                "tabs": 1.2 if is_web and n <= 2 and 8 <= times[0].hour < 20 else 0,
                "weekend": 1.3 if times[0].weekday() > 4 and (s["project"] or "").lower() in new_repos else 0}
        who = max(fits, key=lambda k: min(fits[k], 2))
        if fits[who] >= 1:
            groups[who].append((s, n, typical, said))
    total, out = sum(bool(s["prompts"]) for s in sessions), []
    for who, chats in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        if len(chats) < max(5, total / 10):
            continue
        n, words = sum(c[1] for c in chats), lambda ws: sum(c[3](ws) for c in chats)
        every = lambda ws: max(1, round(n / max(1, words(ws))))
        prompts = lambda k: "prompt" if k == 1 else f"{k} prompts"
        habit = {"night": lambda: "Shows up after midnight", "polite": lambda: f"Kind word every {prompts(every(MOODS['polite']))}",
                 "masher": lambda: f"{round(median(c[2] for c in chats))} words per prompt",
                 "essay": lambda: f"{round(median(c[2] for c in chats))} words per prompt",
                 "maybe": lambda: f"Unsure every {prompts(every('idk maybe'))}", "loud": lambda: f"Swears every {prompts(every(MOODS['swearing']))}",
                 "tabs": lambda: "One question, then gone", "weekend": lambda: "New repo, same weekend"}[who]()
        out.append({"id": who, "name": looks.DATA["personas"][who]["name"], "chats": len(chats), "habit": habit})
    return out[:3] if len(out) > 1 else []


def habits(r, words):
    """The stats a look's rule may use (listed in looks.json)."""
    v, t, n = r["vocabulary"], r["totals"], r["totals"]["prompts"]
    per_month = [m["prompts_total"] for m in r["months"].values()]
    active = [i for i, x in enumerate(per_month) if x]
    between = [m["prompts_total"] for m in list(r["months"].values())[active[0]:active[-1] + 1] if not m["evidence_destroyed"]] if active else []
    langs = Counter()
    for x in r["repos"]:
        if x["language"]:
            langs[x["language"]] += x["commits"]
    said, web = v["memes_you_said"], r.get("web", {}).get("prompts", 0)
    counts = {"still_not_working": said.get("still not working", 0), "keep_going": said.get("continue / keep going", 0),
              "just_make_it_work": said.get("just make it work", 0), "you_decide": said.get("you decide", 0),
              "please": sum(words[w] for w in ("please", "pls", "plz")), "maybe": words["maybe"], "idk": words["idk"],
              "absolutely_right": v["memes_ai_said"].get("You're absolutely right", 0)}
    out = {"night_percent": r["rhythm"]["night_percent"], "peak_hour": r["rhythm"]["peak_hour"], "slop_percent": r["slop"]["score_percent"],
           "polite": v["manners"]["polite_words"], "swear": v["manners"]["swear_words"], "longest_streak_days": r["rhythm"]["streak"]["days"],
           "repos_created": t["repos_created"], "abandoned_repos": r["graveyard_count"],
           "abandoned_share": round(100 * r["graveyard_count"] / t["repos_created"]) if t["repos_created"] else None,
           "commits": t["commits"], "tokens": t["tokens"]["total"], "ais_used": sum(a["prompts"] > 0 for a in r["agents"].values()),
           "web_prompts": web, "agent_prompts": n - web, "web_share": round(100 * web / n) if n else None,
           "busiest_day_prompts": (r["rhythm"]["busiest_prompt_day"] or {}).get("count", 0),
           "busiest_month_prompts": max(per_month, default=0), "quietest_month_prompts": min(between, default=None),
           "busiest_month_share": round(100 * max(per_month) / n) if len(active) >= 3 else None, "active_months": len(active),
           "top_language": langs.most_common(1)[0][0] if langs else None}
    for k, x in counts.items():
        out[{"please": "word_please", "maybe": "word_maybe", "idk": "word_idk", "absolutely_right": "ai_absolutely_right"}.get(k, "joke_" + k)] = x
        out["rate_" + k] = round(100 * x / n, 1) if n else 0
    return out


def build(exports, today=None, show=(), exclude=()):
    """`exports` may include one with a "web" part: chats from the ChatGPT, Gemini and Claude websites.
    `show` lists the words the person allowed on their cards even though they could be names."""
    year = exports[0]["year"]
    web = next((e["web"] for e in exports if e.get("web")), None)
    web_names = set(web["sites"]) if web else set()
    if any(e["year"] != year for e in exports):
        raise SystemExit("These exports are for different years.")
    today = today or date.today()
    sessions, github = merge(exports)
    repos = (github or {}).get("repos", [])
    public = {r["name"].lower() for r in repos if not r["private"]}
    label = lambda p: p if p and p.lower() in public else None

    prompts = [(datetime.fromisoformat(t), n, ph, s) for s in sessions for t, n, ph in s["prompts"]]
    prompts.sort(key=lambda p: p[0].timestamp())
    commits = [(datetime.fromisoformat(c[0]), c, r) for r in repos for c in r["commits"]]
    months = [f"{year}-{m:02}" for m in range(1, 13) if date(year, m, 1) <= today]
    month = {k: {"prompts": {}, "commits": 0, "lines_added": 0, "repos_created": [], "languages": {}, "night_prompts": 0, "web_prompts": 0}
             for k in months}
    get = lambda t: month.get(f"{t:%Y-%m}")

    agents = {}
    for t, _, _, s in prompts:
        a = agents.setdefault(s["agent"], {"prompts": 0, "chats": 0, "first": t.date().isoformat(), "tokens": [0, 0, 0]})
        a["prompts"] += 1
        a["last"] = t.date().isoformat()
        if get(t):
            p = get(t)["prompts"]
            p[s["agent"]] = p.get(s["agent"], 0) + 1
            get(t)["night_prompts"] += t.hour in NIGHT
            get(t)["web_prompts"] += s["agent"] in web_names
    models = defaultdict(lambda: [0, 0, 0])
    for s in sessions:
        if s["prompts"]:
            agents[s["agent"]]["chats"] += 1
        for k, v in s["tokens"].items():
            a = agents.setdefault(s["agent"], {"prompts": 0, "chats": 0, "first": None, "last": None, "tokens": [0, 0, 0]})
            for i in range(3):
                a["tokens"][i] += v[i]
                models[k.split("|", 1)[1]][i] += v[i]
    name_tokens = lambda t: {"fresh_input": t[0], "cached_input": t[1], "output": t[2], "total": sum(t)}
    all_tokens = [sum(a["tokens"][i] for a in agents.values()) for i in range(3)]

    facts = [(r, repo_facts(r, year)) for r in repos]
    verdict = {id(r): f["verdict"] for r, f in facts}
    lines = Counter()
    for t, c, r in commits:
        if get(t):
            g = get(t)
            g["commits"] += 1
            if r["language"]:
                g["languages"][r["language"]] = g["languages"].get(r["language"], 0) + 1
        if c[1] >= BULK_COMMIT:
            lines["bulk"] += c[1]
            continue
        if get(t):
            get(t)["lines_added"] += c[1]
        lines["certified slop" if c[3] else "human" if verdict[id(r)] == "human" else "suspicious"] += c[1]
    created = [f for _, f in facts if f["created"][:4] == str(year)]
    for f in created:
        if f["created"][:7] in month:
            month[f["created"][:7]]["repos_created"].append(f["name"] or "(private)")
    for m in month.values():
        m["evidence_destroyed"] = not m["prompts"] and m["commits"] > 0
        m["repos_created_count"] = len(m["repos_created"])
        m["prompts_total"] = sum(m["prompts"].values())
        m["languages"] = dict(Counter(m["languages"]).most_common(3))

    hours = Counter(t.hour for t, *_ in prompts)
    by_day = Counter(t.date() for t, *_ in prompts)
    commit_days = Counter(t.date() for t, *_ in commits)
    night = [p for p in prompts if p[0].hour in NIGHT]
    latest = max(night, key=lambda p: (p[0].hour, p[0].minute), default=None)
    ok = share.may_show(ORDINARY, share.private_names(sessions, github), show, exclude)
    phrases = Counter(ph for _, _, ph, _ in prompts if ph and ok(ph))
    words, uses = Counter(), Counter()
    for s in sessions:
        for w, (n, d) in s["words"].items():
            words[w] += n
    said = Counter()
    for s in sessions:
        said.update(s["slang"] if "slang" in s else slang.from_words(s["words"]))
    moods = {}
    for mood, ws in MOODS.items():
        hit = {w: words[w] for w in ws.split() if words[w]}
        moods[mood] = {"total": sum(hit.values()), "words": dict(Counter(hit).most_common(5))}
    memes = {"you": Counter(), "ai": Counter()}
    for s in sessions:
        for side, c in s.get("memes", {}).items():
            memes[side].update(c)
    best = lambda c: {"date": max(c, key=c.get).isoformat(), "count": max(c.values())} if c else None
    counted = lines["certified slop"] + lines["suspicious"] + lines["human"]
    verdicts = Counter(f["verdict"] for _, f in facts if f["commits"])
    result = {
        "year": year, "computers": len({e["machine"] for e in exports if not e.get("web")}),
        "totals": {"prompts": len(prompts), "chats": sum(a["chats"] for a in agents.values()), "commits": len(commits),
                   "repos_created": len(created), "repos_worked_on": sum(f["commits"] > 0 for _, f in facts),
                   "tokens": name_tokens(all_tokens),
                   "cached_percent": round(100 * all_tokens[1] / sum(all_tokens)) if sum(all_tokens) else None,
                   "words_typed": sum(n for _, n, _, _ in prompts)},
        "agents": {k: {**v, "tokens": name_tokens(v["tokens"])} for k, v in sorted(agents.items(), key=lambda kv: -kv[1]["prompts"])},
        "models": {k: name_tokens(v) for k, v in sorted(models.items(), key=lambda kv: -sum(kv[1]))[:12]},
        "months": month,
        "rhythm": {"prompts_by_hour": [hours[h] for h in range(24)],
                   "peak_hour": max(hours, key=hours.get) if hours else None,
                   "night_percent": round(100 * len(night) / len(prompts)) if prompts else None,
                   "latest_night": latest and {"time": latest[0].strftime("%H:%M"), "date": latest[0].date().isoformat(),
                                               "project": label(latest[3]["project"])},
                   "busiest_prompt_day": best(by_day), "busiest_commit_day": best(commit_days),
                   "streak": streak(set(by_day) | set(commit_days))},
        "vocabulary": {"signature_words": [w for w in signature_words(sessions) if ok(w["word"])][:60],
                       "favourite_prompts": [{"prompt": p, "count": n} for p, n in phrases.most_common(15) if n > 1],
                       "moods": moods,
                       "manners": {"polite_words": moods["polite"]["total"], "swear_words": moods["swearing"]["total"],
                                   "polite_per_100_prompts": round(100 * moods["polite"]["total"] / len(prompts)) if prompts else None},
                       "memes_you_said": dict(memes["you"].most_common()), "memes_ai_said": dict(memes["ai"].most_common())},
        "slop": {"score_percent": round(100 * (lines["certified slop"] + lines["suspicious"]) / counted) if counted else None,
                 "lines": {"certified slop": lines["certified slop"], "suspicious": lines["suspicious"], "human": lines["human"],
                           "bulk_left_out": lines["bulk"]},
                 "repos": dict(verdicts),
                 "method": "A guess. Certified: the commit carries an AI co-author tag. Suspicious: no tag, but the repo is mostly "
                           "tagged or grows 1,000+ lines per active day. Commits of 5,000+ lines are left out."},
        "repos": [f for _, f in sorted(facts, key=lambda x: -x[1]["commits"]) if f["commits"]],
        "graveyard": [f["name"] for f in created if f["name"] and f["active_days"] <= 2
                      and (today - date.fromisoformat(f["last_push"])).days > GRAVE_DAYS],
        "graveyard_rule": f"public repos created this year, worked on for 1-2 days, untouched for {GRAVE_DAYS}+ days",
        "notes": sorted({n for e in exports for n in e["notes"]}),
    }
    result["graveyard_count"] = len(result["graveyard"])
    if web:
        n = sum(agents[a]["prompts"] for a in agents if a in web_names)
        result["web"] = {"sites": [a for a in result["agents"] if a in web_names], "prompts": n, "coding_prompts": len(prompts) - n,
                         "prompts_by_year": web["by_year"], "questions_asked_on_two_sites": web["asked_twice"]}
    if len(prompts) >= 50:
        result["age"] = slang.bands(said)
        result["personas"] = personas(sessions, web_names, {r["name"].lower() for r in repos if r["created"][:4] == str(year)})
    first = min([d for e in exports for d in e.get("first_prompt", {}).values()] + [a["first"] for a in agents.values() if a["first"]], default=None)
    if first:
        result["sign"] = looks.sign(first)
    h = habits(result, words)
    result["looks"] = {"fits": looks.matches(h), "habits": h}
    return result
