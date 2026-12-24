"""Checks the part an agent writes (story.json), so it can name and roast but never invent a number."""
import re

from . import looks, share, stats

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


def check(story, facts, banned=(), held=None):
    """A list of problems; empty means the story is fine. `held` is what stats.held_back() kept off the cards."""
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
    held = held or {}
    names = sorted({x.lower() for x in held.get("names", []) + held.get("words", [])} - stats.ORDINARY)  # a folder called "app" is no secret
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
        for x in share.mentions(str(v), names):
            bad.append(f'mentions "{x}", which is private or could be a name. Reword it, or ask them and add it to "show" in config.json')
    return bad
