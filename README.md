# Slop Wrapped

A year in review for people who code with AI agents. It reads the chat history already on your computer and your GitHub
commits, counts things, and lets your own agent name your months and roast you.

![Five cards made from sample data: cover, favourite words, running jokes, abandoned repos and the final card](docs/sample.jpg)

**Just looking?** `python tests/sample.py` makes the cards above from a made-up person and reads nothing of yours. Open
`out/sample/wrapped.html`.

**Before you trust it:** every commit here is co-written with Claude Code, so by its own rule this repo is certified slop. The tests
run on made-up data only, and most chat formats it reads are undocumented, so one app update can break a reader. The slop score is a guess.

**Reads:** Claude Code, Codex, Antigravity, Cursor, Grok Build, GitHub. **Needs:** Python 3.9+ and the `gh` command, logged in.
Codex's compressed logs also need Python 3.14, `pip install zstandard`, or the `zstd` command.

## Run it
Paste this to your agent, on any computer:

> Clone https://github.com/somerandomguy-coder/slop-wrapped and make my wrapped.

Or by hand:

```
python -m slopwrapped             # reads this computer and GitHub -> out/facts.json
python -m slopwrapped check       # checks the story your agent wrote (out/story.json)
python -m slopwrapped cards       # makes the swipeable cards -> out/wrapped.html
```

Open `out/wrapped.html`, tap through, and use "Save image" to get a 1080 x 1920 picture of any card.

## Everyone gets a different look
![Covers of all the looks](docs/looks.jpg)

Your habits pick your look, and some are rarer than others. Lots of abandoned repos make you a necromancer; a 100-day streak
makes you a cultivator. It never looks at your name, language or country. If more than one fits, tap the "Look" button to try them.
To keep another one, tell your agent "use the dragon" or "make mine green". `python -m slopwrapped looks` lists them all.

There are also three cards that are jokes built on real counts: **you type like** Gen Z (or a Boomer) from your slang, **your
account's star sign** from its first ever prompt, and **the people who live in your account**, such as the 2am one.

**Want a video?** `uv run video/make.py` turns the cards into a vertical film of about a minute, `out/wrapped.mp4`. It needs
[uv](https://docs.astral.sh/uv/) and Chrome or Edge, and takes about two minutes.

**It has music, and you can make your own.** Your agent writes the notes in `out/tune.json` and a small synth plays them in time
with the cards. It is all sine waves and noise: no samples, no AI music model, nobody's song. Paste this to your agent:

> Make the music for my wrapped video. I want it to feel like ... (sleepy, chaotic, a video game boss, 4am). Teach me as you go.

To write it by hand, see "Music" in [AGENTS.md](AGENTS.md). `uv run video/make.py --music-only` redoes just the music in seconds,
and `--no-music` makes a silent film if you would rather add a song in the app you post it with.

## ChatGPT, Gemini and Claude websites
Ask each site for your data and put the zips in one folder. Don't unzip them:
- **ChatGPT:** Settings > Data controls > Export data.
- **Gemini:** [Google Takeout](https://takeout.google.com) > My Activity > only Gemini Apps, as HTML, with your account in English.
- **Claude:** Settings > Privacy > Export data. The file you get holds download links: open each within 24 hours and keep those zips.

```
python -m slopwrapped web --exports FOLDER     # -> out/web (websites only) and out/all (websites and coding agents)
```

Then use `--out out/web` or `--out out/all` with `check`, `cards` and `video/make.py`. Keep the folder outside this repo.

## More than one computer
Paste the same sentence on each one and say yes when your agent asks about syncing. That runs
`python -m slopwrapped --sync`, which keeps each computer's export in a **private** repo called `slop-wrapped-sync` in your
own GitHub account and merges them all. There is no extra account and nothing to copy. A chat found on two computers counts
once, and your exclude list is shared. To stop, delete that repo and remove `"sync"` from `config.json`.

Don't want to upload anything? Run `python -m slopwrapped --no-github` on the other computer, copy its
`out/export-*.json` into this `out/` folder, then run `python -m slopwrapped facts`.

**Leave something out completely:** copy `config.example.json` to `config.json` and list repo or folder names under `exclude`.

## Privacy
- Everything stays on your computer unless you turn on syncing. The only network calls are to GitHub, through `gh`, and
  `--no-github` makes none, even with syncing on.
- History is opened read-only. Prompts are never saved: exports keep word and slang counts, times, the date of your first prompt, folder names and short prompts of
  up to 40 characters made only of letters. Still, treat exports as private.
- Web chats are more personal, so less is kept: counts, times, running jokes, slang counts and a fixed list of everyday words like "maybe".
  Topics, titles and all other words are dropped, chats that mention an excluded name are skipped, and nothing is synced.
- **Names stay off the cards.** The words you type far more than your AI does are often a client, a colleague or a private project.
  So the cards and `facts.json` only use words from a list of ordinary ones (`slopwrapped/share.py`), and never the name of a private repo or of a
  folder that isn't one of your public repos. The rest is printed as "held back". To show one, add it to `config.json`: `"show": ["word"]`.
- `out/wrapped.html` holds only what the cards draw, so you can send it to a friend. Don't send the rest of `out/`.
- `check` stops a story that mentions a held-back word or a private repo or folder name. It can't know a name you hardly ever typed, half of a longer
  folder name, or another spelling ("Nguyen" for "Nguyễn"), and a name that is also an ordinary word gets through ("Ruby"). So read your cards
  before you post them.
- If your agent writes the story, it reads `facts.json`, so that file goes to your agent's provider.

## How honest are the numbers?
- **Missing months:** Claude Code deletes chats after 30 days by default. A month with commits but no chats is marked
  `evidence_destroyed`. To keep more from now on, set `cleanupPeriodDays` in `~/.claude/settings.json`.
- **Tokens** are mostly cached context being read again, so cached tokens are listed separately.
- **The slop score is a guess.** AI co-author tags are "certified"; untagged repos growing 1,000+ lines per active day are
  "suspicious". The cutoff was picked on one person's 19 projects, and busy team repos can be flagged wrongly.
- **Cursor** (now Grok Build Desktop) doesn't save token counts in recent versions, so its tokens are missing.
- **Prompts sent by scripts or sub-agents** aren't counted as yours in Codex, Cursor or Grok Build.
- **Web prompts sent by a timer** (the same prompt at the same time on 5+ days) are left out. The Claude website reader has
  only been tested with made-up data.
- **Antigravity's format is undocumented** and may change, and so are Cursor's and Grok Build's. Antigravity's older `.pb` chats are encrypted and can't be read.

- **Which look is rare is a guess too.** The cutoffs in `looks.json` were tried on made-up people and one real one.
- **Type like, sign and people** are jokes. They don't know your age or birthday, or how many people use your account.

## How it works
See the [diagrams](docs/diagrams/README.md): the pipeline, syncing, and how the slop verdict is decided.

## Add a look
Looks are plain data in `slopwrapped/looks.json`: a palette, body, face, hat, held item, background and font, plus a rule such as
`["commits", ">=", 2000]`. Copy one, change its parts, and pull request it. The tests check that its text is readable. Take
inspiration from genres, myths and scenes, but don't copy characters, logos or names someone owns, and keep the joke on
habits, never on a culture or a person.

The slang lists are in `slopwrapped/slang.py`. A lot of "Gen Z" slang comes from Black American English and ballroom culture.

## Add a meme
The running jokes it counts ("make no mistakes", "You're absolutely right") are in `slopwrapped/memes.py`. Pull requests welcome.

## Add another agent
Copy a file in `slopwrapped/agents/`, return `Session` objects, add it to `ALL`, and add a test.
Run the tests with `python -m unittest discover -s tests`.

## License
[MIT](LICENSE)
