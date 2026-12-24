"""facts + story -> one self-contained HTML file. No network, no fonts to download."""
import json
import os

from . import looks

# People send this file to friends, so it holds only what the cards draw. The rest of facts.json (notes, every repo, more of your
# words) stays on the computer. If a card needs something new, add it here. "*" means any key.
FACTS = {
    "year": 1, "graveyard": 1, "graveyard_count": 1, "age": 1, "personas": 1, "slop": {"score_percent": 1},
    "totals": {"prompts": 1, "chats": 1, "commits": 1, "repos_created": 1, "cached_percent": 1, "words_typed": 1, "tokens": {"total": 1}},
    "agents": {"*": {"prompts": 1}},
    "months": {"*": {"prompts": 1, "commits": 1, "web_prompts": 1, "evidence_destroyed": 1}},
    "rhythm": {"prompts_by_hour": 1, "peak_hour": 1, "night_percent": 1, "latest_night": 1, "streak": {"days": 1}},
    "vocabulary": {"signature_words": 1, "favourite_prompts": 1, "memes_you_said": 1, "memes_ai_said": 1,
                   "manners": {"polite_words": 1, "swear_words": 1}, "moods": {"polite": {"words": 1}}},
    "web": {"sites": 1, "prompts": 1, "coding_prompts": 1, "prompts_by_year": 1, "questions_asked_on_two_sites": 1},
    "sign": {"first_prompt": 1, "western": 1, "chinese": 1, "vietnamese": 1},
}
STORY = {"archetype": {"name": 1, "line": 1}, "months": {"*": {"title": 1}}, "roasts": 1, "slop_line": 1, "zodiac": 1}


def open_part(name):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name), encoding="utf-8") as f:
        return f.read()


def pick(data, wanted):
    if wanted == 1 or not isinstance(data, dict):
        return data
    return {k: pick(v, wanted.get(k, wanted.get("*"))) for k, v in data.items() if k in wanted or "*" in wanted}


def shown(facts, story):
    """What the page may hold. Lists are cut to the length the cards draw."""
    f, s = pick(facts, FACTS), pick(story, STORY)
    said = f.get("vocabulary") or {}
    for box, key, most in ((said, "signature_words", 18), (said, "favourite_prompts", 1), (s, "roasts", 4),
                           (f, "graveyard", 11 if f.get("graveyard_count", 0) > 12 else 12)):
        if box.get(key):
            box[key] = box[key][:most]
    return {"facts": f, "story": s}


def render(facts, story):
    page, draw = (open_part(n) for n in ("cards.html", "looks.js"))
    page = page.replace("/*LOOKS*/", draw)
    data = json.dumps({**shown(facts, story), "looks": looks.pack(facts, story)}, ensure_ascii=False).replace("<", "\\u003c")
    return page.replace("__DATA__", data)
