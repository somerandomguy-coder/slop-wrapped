"""Exports from one or more computers -> facts.json, the only numbers a wrap-up may use."""
import math
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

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


def signature_words(sessions, top=60, min_prompts=5):
    """Words the person uses far more than their agents do in the same chats, plus a short list of glue words to skip."""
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
    return sorted(out, key=lambda x: -x["score"])[:top]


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


def build(exports, today=None):
    """`exports` may include one with a "web" part: chats from the ChatGPT, Gemini and Claude websites."""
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
    phrases = Counter(ph for _, _, ph, _ in prompts if ph)
    words, uses = Counter(), Counter()
    for s in sessions:
        for w, (n, d) in s["words"].items():
            words[w] += n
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
        "vocabulary": {"signature_words": signature_words(sessions),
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
    return result
