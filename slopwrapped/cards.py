"""facts + story -> one self-contained HTML file. No network, no fonts to download."""
import json
import os


def render(facts, story):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cards.html"), encoding="utf-8") as f:
        page = f.read()
    data = json.dumps({"facts": facts, "story": story}, ensure_ascii=False).replace("<", "\\u003c")
    return page.replace("__DATA__", data)
