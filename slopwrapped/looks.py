"""Picks the look of the cards from habits. Every look is data in looks.json; nothing here knows any look by name."""
import json
import os
from datetime import date

RARITY = {"legendary": 0, "rare": 1, "common": 2}
KINDS = {"palette": "palettes", "body": "bodies", "face": "faces", "accessory": "accessories", "held": "held", "float": "floats",
         "backdrop": "backdrops", "font": "fonts"}
_OPS = {">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, "<": lambda a, b: a < b,
        "==": lambda a, b: a == b, "in": lambda a, b: a in b}
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "looks.json"), encoding="utf-8") as _f:
    DATA = json.load(_f)
LOOKS = {x["id"]: x for x in DATA["looks"] + DATA["age_looks"]}


def _strength(look, habits):
    """How far past its rule someone is, judged by the weakest condition, or None if the rule does not fit."""
    ratios = []
    for stat, op, want in look["rule"]:
        have = habits.get(stat)
        if isinstance(want, str) and want.startswith("@"):  # "@swear*8" is another stat, times a number
            other, _, times = want[1:].partition("*")
            want = None if habits.get(other) is None else habits[other] * float(times or 1)
        if have is None or want is None or not _OPS[op](have, want):
            return None
        if op in (">=", ">") and want:
            ratios.append(have / want)
    return 1.0 if look.get("plain") else min(ratios) if ratios else 1.2


def matches(habits):
    """Ids of every look that fits, the best first."""
    fit = [(RARITY[x["rarity"]], -s, i, x["id"]) for i, x in enumerate(DATA["looks"])
           if x["rule"] and (s := _strength(x, habits)) is not None]
    return [x[-1] for x in sorted(fit)] or ["classic"]


def resolve(want, fits):
    """`want` is nothing, a look id, or {"id": ..., "palette": ..., ...} to swap some layers. Returns (look, problem)."""
    want = {"id": want} if isinstance(want, str) else dict(want or {})
    base = want.pop("id", None) or fits[0]
    if base not in LOOKS:
        return None, f'no look called "{base}". Run: python -m slopwrapped looks'
    for k, v in want.items():
        if k not in KINDS:
            return None, f'"{k}" is not part of a look. Use: {", ".join(KINDS)}'
        if v not in DATA["layers"][KINDS[k]]:
            return None, f'no {k} called "{v}". Choose from: {", ".join(DATA["layers"][KINDS[k]])}'
    look = {**LOOKS[base], **want}
    if look["body"] in DATA["layers"]["accessories"][look["accessory"]].get("avoid", []):
        return None, f'{look["accessory"]} does not fit on the {look["body"]} body. Change one of them'
    return look, None


def pack(facts, story):
    """Only what these cards need: the look, the others that fit, and the small characters on the age and persona cards."""
    fits = [i for i in facts.get("looks", {}).get("fits", []) if i in LOOKS] or ["classic"]
    look, problem = resolve(story.get("look"), fits)
    if problem:
        raise RuntimeError("look: " + problem)
    show = [look] + [LOOKS[i] for i in fits if i != look["id"]]
    extra = [DATA["bands"][facts["age"]["top"]]["look"]] if facts.get("age") else []
    extra += [DATA["personas"][p["id"]]["look"] for p in facts.get("personas", [])]
    need = {k: set() for k in KINDS}
    for x in show + [LOOKS[i] for i in extra]:
        for k in KINDS:
            need[k].add(x[k])
    need["face"] |= {"sleepy", "sad"}
    need["backdrop"].add("stars")
    sign = facts.get("sign") or {}
    return {"show": show, "extra": {i: LOOKS[i] for i in extra}, "bands": {k: v["name"] for k, v in DATA["bands"].items()},
            "personas": DATA["personas"],
            "signs": {k: DATA["signs"][k] for k in [sign.get("western")] if k},
            "animals": {k: DATA["animals"][k] for k in {sign.get("chinese"), sign.get("vietnamese")} if k},
            "layers": {s: {n: DATA["layers"][s][n] for n in sorted(need[k])} for k, s in KINDS.items()}}


def sign(day):
    """The account's sign, from its first prompt. The account's birthday, never the person's."""
    order = sorted(DATA["signs"], key=lambda k: DATA["signs"][k]["from"])
    west = [k for k in order if DATA["signs"][k]["from"] <= day[5:]]
    new_year = DATA["lunar_new_year"].get(day[:4])
    out = {"first_prompt": day, "western": west[-1] if west else order[-1], "chinese": None, "vietnamese": None}
    if new_year:
        year = date.fromisoformat(day).year - (day < new_year)
        names = [k for k, a in DATA["animals"].items() if any((year - y) % 12 == 0 for y in a["years"])]
        out["chinese"] = next(k for k in names if k != "cat")
        out["vietnamese"] = next(k for k in names if k != "rabbit")
    return out
