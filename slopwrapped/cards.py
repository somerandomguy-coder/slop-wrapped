"""facts + story -> one self-contained HTML file. No network, no fonts to download."""
import json
import os

from . import looks


def open_part(name):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name), encoding="utf-8") as f:
        return f.read()


def render(facts, story):
    page, draw = (open_part(n) for n in ("cards.html", "looks.js"))
    page = page.replace("/*LOOKS*/", draw)
    data = json.dumps({"facts": facts, "story": story, "looks": looks.pack(facts, story)}, ensure_ascii=False).replace("<", "\\u003c")
    return page.replace("__DATA__", data)
