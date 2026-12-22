"""Checks the part an agent writes (story.json), so it can name and roast but never invent a number."""
import re

from . import looks

NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _walk(v):
    if isinstance(v, dict):
        for k, x in v.items():
            yield from _walk(k)
            yield from _walk(x)
    elif isinstance(v, list):
        for x in v:
            yield from _walk(x)
    elif v is not None and not isinstance(v, bool):
        yield v


def check(story, facts, banned=()):
    """A list of problems; empty means the story is fine."""
    known, story = set(), dict(story)
    want, zodiac = story.pop("look", None), story.pop("zodiac", None)
    for v in _walk({k: x for k, x in facts.items() if k != "notes"}):
        for n in NUM.findall(str(v)):
            known.add(n.replace(",", ""))
            known.add(n.replace(",", "").lstrip("0") or "0")
    bad = []
    problem = looks.resolve(want, facts.get("looks", {}).get("fits") or ["classic"])[1]
    if problem:
        bad.append("look: " + problem)
    if zodiac not in (None, "western", "chinese", "vietnamese"):
        bad.append('zodiac: use "western", "chinese" or "vietnamese"')
    for key in ("archetype", "months"):
        if key not in story:
            bad.append(f'missing "{key}"')
    months = story.get("months") or {}
    for m in facts["months"]:
        if not (months.get(m) or {}).get("title"):
            bad.append(f"{m} has no title")
    for m in set(months) - set(facts["months"]):
        bad.append(f"{m} is not a month in the facts")
    for v in _walk({k: list(x.values()) if k == "months" and isinstance(x, dict) else x for k, x in story.items()}):
        for n in NUM.findall(str(v)):
            if n.replace(",", "") not in known:
                bad.append(f'number {n} is not in facts.json: "{str(v)[:80]}"')
        for b in banned:
            if b.lower() in str(v).lower():
                bad.append(f'mentions an excluded name: "{b}"')
    return bad
