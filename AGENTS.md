# Instructions for agents

When someone asks for their wrapped:

1. Ask once: is there any repo, client or folder to leave out completely? Put those names in `config.json` (`{"exclude": [...]}`).
2. Ask once: do you code with AI on another computer too? If yes, explain that syncing uploads word counts, short prompts,
   chat times and folder names to a private repo in their own GitHub account. Only if they say yes, add `--sync` in step 3.
3. Run `python -m slopwrapped` (or `python -m slopwrapped --sync`). Tell them about any `note:` lines.
   If it prints words it held back because they could be names, read them out and ask once if any may be on the cards. Add only the ones
   they pick to `config.json` (`"show": ["word"]`), then run `python -m slopwrapped facts`. If unsure, leave them out.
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
7. Open `out/wrapped.html` for them. Show them the month titles, archetype and look, and ask what to change. Their own words beat yours.
   Their habits picked the look. If they want another one, see "Looks" below.
8. Offer a video to share, with its own music. Only after they are happy with the story, ask once: what should the music feel
   like, or should you surprise them? Write `out/tune.json` (see Music below), then run `uv run video/make.py` to make
   `out/wrapped.mp4`. It takes about two minutes. If they don't care about music, skip the file: there is a built-in tune.
9. Ask them to listen, since you can't hear it. Change `out/tune.json` and run `uv run video/make.py --music-only`, which takes
   seconds, until they like it.

Rules for the story:
- Every number must be in `facts.json`. Never estimate, add up or round your own.
- Every month in the facts gets a title, based on that month's repos, languages and activity.
- For `evidence_destroyed` months, joke about the missing chats. Don't guess what happened.
- Call the slop score a guess. Roast habits, never the person's skill, looks, identity or language.
- Don't name private repos, clients or other people, even if you know them from somewhere else. `check` catches the ones the tool has seen.

## Looks

`python -m slopwrapped looks` lists every look, which ones fit this person, and the parts that can be swapped. Put the choice in
`out/story.json`, then run `check` and `cards` again:

- `"look": "hoarder"` picks a look by its id.
- `"look": {"palette": "forest"}` keeps their look and swaps parts, for requests such as "make mine green". The parts are
  `palette`, `body`, `face`, `accessory`, `held`, `float`, `backdrop` and `font`.
- `"zodiac": "chinese"` or `"vietnamese"` (Rabbit or Cat) shows the lunar-year animal instead of the western star sign. Use it only
  if they ask. Never guess it, or a look, from their name, language or country.

The age, star sign and "people in this account" cards are jokes. Never tell them how old they are or who else uses their account.

## Music

The music is made from sine waves and noise by `video/music.py`. You only write the notes, in `out/tune.json`. Make it fit
this person: their archetype, their months, the mood they asked for. This is an example, not a template to copy:

```json
{
 "chords": [["C3", "G3", "C4", "E4"], ["A2", "G3", "C4", "E4"], ["F2", "A3", "C4", "E4"], ["G2", "G3", "B3", "D4"]],
 "melody": [[[0, "E5"], [3, "G5"], [6, "E5"], [10, "D5"], [12, "C5"]], [[2, "C5"], [4, "D5"], [8, "E5", 2]]],
 "bass": [[0, 0, 3], [6, 0, 2], [8, 7, 2], [10, 0, 3]],
 "kick": [0, 6, 10],
 "snare": [4, 12],
 "hats": [0, 2, 4, 6, 8, 10, 12, 14],
 "lead": "soft",
 "swing": 10,
 "levels": {"lead": 1.1}
}
```

- A bar is 16 steps, 0 to 15. Beats are 0, 4, 8 and 12. The speed stays at 75 beats a minute so card changes land on a step.
  For a faster feel use more hats and kicks; for a slower one use fewer.
- `chords`: one per bar, then they repeat. The first note is the bass root (E2 to E3), then 3 to 5 notes (C3 to E5).
- `melody`: one list per bar, then they repeat. Each note is `[step, note]`, C4 to E6. A third number slides into the note from
  that many semitones below.
- `bass`: `[step, semitones above the root, length in steps]`. A fourth number slides from that many semitones above.
- `lead`: `square` (cartoon), `saw` (buzzy) or `soft` (gentle). `swing`: 0 is stiff, 14 is relaxed, 33 is very loose.
- `levels`: volume of `drums`, `bass`, `keys`, `lead` and `fx`, where 1 is normal.
- Every setting is optional; missing ones come from the built-in tune. If you change the chords, write a new melody and bass too.

Rules for the music:
- Write something new. Never copy the melody, chords or beat of an existing song, even if asked, and never add samples or audio
  files. If they name a song or an artist, use only the general mood, such as "slow and dreamy".
- To sound good: stay in one key, put chord notes on the beats, leave gaps, and repeat a short idea with small changes.
- If they want to learn, build it with them one layer at a time: kick, snare, hats, bass, then chords and melody.
