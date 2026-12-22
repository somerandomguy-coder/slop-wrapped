# Instructions for agents

When someone asks for their wrapped:

1. Ask once: is there any repo, client or folder to leave out completely? Put those names in `config.json` (`{"exclude": [...]}`).
2. Ask once: do you code with AI on another computer too? If yes, explain that syncing uploads word counts, short prompts,
   chat times and folder names to a private repo in their own GitHub account. Only if they say yes, add `--sync` in step 3.
3. Run `python -m slopwrapped` (or `python -m slopwrapped --sync`). Tell them about any `note:` lines.
   If `gh` is missing or logged out, help them run `gh auth login`; without it, add `--no-github`.
   If they said yes to syncing, tell them to paste the same request to their agent on the other computer, and to rerun
   this step here afterwards.
   If they also want their ChatGPT, Gemini or Claude website chats, follow "ChatGPT, Gemini and Claude websites" in the README.
   That makes `out/web` and `out/all`; do steps 4 to 8 in the one they want, adding `--out out/web` or `--out out/all`.
4. Read `out/facts.json`. Do not open the raw chat history or the exports: the facts are all you need.
5. Write `out/story.json` in this shape:

```json
{
 "archetype": {"name": "The Night Shift Gremlin", "line": "one sentence", "because": "the facts behind it"},
 "months": {"2026-01": {"title": "Monk Mode", "line": "one short sentence"}},
 "roasts": ["three to five, one sentence each"],
 "slop_line": "one sentence about the slop score"
}
```

6. Run `python -m slopwrapped check` until it prints `ok`, then `python -m slopwrapped cards`.
7. Open `out/wrapped.html` for them. Show them the month titles and archetype and ask what to change. Their own words beat yours.
8. Offer a video to share: `uv run video/make.py` makes `out/wrapped.mp4`. Run it only after they are happy with the story.

Rules for the story:
- Every number must be in `facts.json`. Never estimate, add up or round your own.
- Every month in the facts gets a title, based on that month's repos, languages and activity.
- For `evidence_destroyed` months, joke about the missing chats. Don't guess what happened.
- Call the slop score a guess. Roast habits, never the person's skill, looks, identity or language.
- Don't name private repos, clients or other people.
