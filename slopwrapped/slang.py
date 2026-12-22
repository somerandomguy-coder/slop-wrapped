"""Which generation you type like: a joke about typing, never a guess at anyone's real age. Only counts are kept.

A plain string is a word nobody uses by accident. Words with an ordinary or technical meaning ("cap the limit", YOLO the image
model, AWS "Ohio") need a pattern that only fits the slang. A lot of what gets called Gen Z slang comes from Black American
English and ballroom culture: credit it if you mention it, and never call it broken English.
"""
import re
from collections import Counter

LONG = 1500   # longer prompts are often pasted emails, which would make everyone a Boomer
CAP = 30      # one habit cannot decide everything
STRONG, WEAK = 3, 1
BANDS = {
    "boomer": (["kindly", ("please advise", r"please advise"), ("per my last", r"\bper my last\b"),
                ("best regards", r"\b(?:best|kind|warm) regards\b"), ("dear AI", r"^dear (?:claude|chatgpt|gemini|codex|ai|sir|madam)\b"),
                ("to whom it may concern", r"to whom it may concern"), ("thanks in advance", r"thanks in advance")],
               ["fyi", "asap", ("as per", r"\bas per\b")]),
    "genx": ([("as if!", r"\bas if!"), ("talk to the hand", r"talk to the hand"), ("da bomb", r"\bda bomb\b"), "gnarly",
              ("... not!", r"\bnot!$")],
             [("whatever", r"^whatever\W*$"), "dude", ("no worries", r"\bno worries\b"), ("cool beans", r"\bcool beans\b")]),
    "millennial": ([("epic win", r"\bepic (?:win|fail)\b|that'?s epic\b"), "adulting", ("i can't even", r"\bi can'?t even\W*$"),
                    ("yolo", r"^yolo\W*$|\byolo(?: it\b|!|,? (?:ship|just|push|merge|send|let'?s)\b)"), ("all the feels", r"all the feels"), "doggo",
                    ("because reasons", r"\bbecause reasons\b"), "rofl"],
                   ["lol", ("haha", r"\b(?:ha){2,}h?\b"), "omg", "lmao", "meh", ("awesome sauce", r"awesome ?sauce")]),
    "genz": (["ngl", "lowkey", "highkey", ("no cap", r"\bno cap\b|that'?s cap\b|stop the cap\b"), ("it's giving", r"\bit'?s giving\b"), "yk",
              ("fr fr", r"\bfr fr\b"), "bussin", ("no crumbs", r"\bno crumbs\b|\bate that\b"), ("rent free", r"\brent free\b"),
              ("that's fire", r"\b(?:that'?s|this is|so) fire\b"), ("so mid", r"\b(?:so|kinda|it'?s) mid\b")],
             ["idk", "tbh", "bruh", "bro", "tho", "rn", "sus", ("cooked", r"\b(?:we'?re|i'?m|it'?s|so) cooked\b|\blet (?:him|it|them) cook\b")]),
    "alpha": (["skibidi", "rizz", "gyatt", ("fanum tax", r"\bfanum\b"), ("only in ohio", r"\b(?:only in|so) ohio\b"),
               ("what the sigma", r"\bwhat the sigma\b|\bso sigma\b"), ("six seven", r"\bsix seven\b|^6-?7\W*$"),
               ("aura points", r"\baura points?\b|[+-]\d+ aura\b"), ("chat, is this real", r"\bchat,? is this\b")],
              ["goated", ("bet", r"^bet\W*$")]),
}
_ALL = [(band, m if isinstance(m, str) else m[0], re.compile(rf"\b{m}\b" if isinstance(m, str) else m[1], re.S), w, isinstance(m, str))
        for band, sides in BANDS.items() for side, w in zip(sides, (STRONG, WEAK)) for m in side]


def count(text):
    text = text.replace("\u2019", "'").strip().lower()
    return {} if len(text) > LONG else {name: n for _, name, p, _, _ in _ALL if (n := len(p.findall(text)))}


def from_words(words):
    """For exports made before slang was counted: only the markers that are safe as single words."""
    return {name: words[name][0] for _, name, _, _, plain in _ALL if plain and name in words}


def bands(counts):
    """{marker: count} -> the mix, in steps of 5% that add up to 100, and the words that prove it."""
    score, used = Counter(), Counter()
    strong = {name for band, name, _, w, _ in _ALL if w == STRONG and counts.get(name)}
    for band, name, _, w, _ in _ALL:
        n = counts.get(name, 0)
        if n:
            if name == "kindly" and not strong & {m if isinstance(m, str) else m[0] for m in BANDS["boomer"][0]} - {"kindly"}:
                w = WEAK  # everyday English in India, Nigeria, the Philippines and elsewhere
            score[band] += min(n, CAP) * w
            used[name] = n
    total = sum(score.values())
    if total < 15 or len(used) < 3:
        return {"top": "ageless", "mix": {}, "evidence": {}}
    exact = {b: 20 * s / total for b, s in score.items()}
    steps = {b: int(x) for b, x in exact.items()}
    for b in sorted(exact, key=lambda b: steps[b] - exact[b])[:20 - sum(steps.values())]:
        steps[b] += 1
    mix = {b: 5 * n for b, n in sorted(steps.items(), key=lambda kv: -kv[1]) if n}
    shown = {name for band, name, *_ in _ALL if band in mix}
    return {"top": next(iter(mix)), "mix": mix, "evidence": dict(Counter({k: n for k, n in used.items() if k in shown}).most_common(6))}
