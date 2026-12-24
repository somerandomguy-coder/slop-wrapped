"""A made-up person, so you can see the cards without the tool reading anything of yours.   Run: python tests/sample.py

Nothing here is real: no chat history, no GitHub, no network. Writes out/sample/wrapped.html.
"""
import json
import os
import random
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from slopwrapped.model import Context, Session

OUT, YEAR = os.path.join(ROOT, "out", "sample"), 2025
TYPED = ["pls fix it", "bro why", "still not working", "keep going", "idk you decide", "push it", "make it pop", "wtf bro", "thanks bro",
         "are you sure", "ngl this is kinda cursed", "ultrathink pls", "yolo ship it", "make no mistakes", "lol nope", "hmm maybe refactor it",
         "ask samplename about the samplecorp login"]  # the last one shows what gets held back
REPOS = ["todo-app-9", "blockchain-toaster", "yet-another-parser", "cat-detector", "notes-but-worse", "my-own-git", "css-crimes", "sleep-tracker"]
STORY = {
    "archetype": {"name": "The Sample Goblin", "line": "A made-up person who has never finished a side project."},
    "months": dict(zip([f"{YEAR}-{m:02}" for m in range(1, 13)], [{"title": t} for t in (
        "New Year New Repo", "Toaster Era", "Send Help", "Gone Fishing", "It Compiles", "Yolo Season", "Touched Grass", "Relapse", "CSS Crimes",
        "Sleep Is Fake", "The Refactor", "Nobody Look")])),
    "roasts": ["You typed “still not working” like the agent was going to feel bad.", "Your side projects have the lifespan of a mayfly.",
               "You said thanks a lot for someone who also said wtf a lot."],
}


def make():
    dice, ctx, sessions = random.Random(4), Context(YEAR), []
    for i in range(420):
        s = Session(ctx, dice.choice(["Claude Code"] * 5 + ["Codex"] * 3 + ["Cursor"]), f"sample{i}", "/sample/samplecorp-portal")
        month = dice.choice([1, 2, 2, 3, 5, 5, 6, 8, 8, 9, 9, 10, 10, 10, 11, 12])
        day, hour = f"{YEAR}-{month:02}-{dice.randint(1, 28):02}", dice.choice([0, 1, 2, 2, 3, 10, 14, 16, 20, 21, 22, 23])
        for j in range(dice.randint(1, 9)):
            s.add_prompt(f"{day}T{hour:02}:{5 * j + 2:02}:00", dice.choice(TYPED))
            s.add_ai_text("You're absolutely right! The file is done and the test is fixed. Good catch, the root cause was a race.")
            s.add_tokens(f"{day}T{hour:02}:{5 * j + 2:02}:00", "sample-model", 9_000, 410_000, 3_000)
        sessions.append(s.export())
    repos = []
    for i, name in enumerate(REPOS):
        when = [f"{YEAR}-{i + 1:02}-{d:02}T12:00:00+00:00" for d in range(3, 5 if i else 28)]
        repos.append({"name": name, "private": False, "language": dice.choice(["Python", "TypeScript"]), "created": when[0], "pushed": when[-1],
                      "commits": [[w, dice.randint(40, 230), 5, dice.random() < (.8 if i % 2 else .1)] for w in when for _ in range(4)]})
    return {"schema": 1, "year": YEAR, "machine": "sample", "generated": f"{YEAR}-12-31T00:00:00+00:00", "sessions": sessions,
            "first_prompt": {"Claude Code": f"{YEAR}-01-06"}, "github": {"login": "sample", "repos": repos}, "notes": ["Made-up sample data"]}


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, data in ((f"export-sample-{YEAR}.json", make()), ("story.json", STORY)):
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    for step in ("facts", "check", "cards"):  # --config: your own settings must not change the sample
        subprocess.run([sys.executable, "-m", "slopwrapped", step, "--out", OUT, "--year", str(YEAR), "--config", os.path.join(OUT, "none.json")],
                       cwd=ROOT, check=True)
