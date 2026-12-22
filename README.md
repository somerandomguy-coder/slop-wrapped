# Slop Wrapped

A year in review for people who code with AI agents. It reads the chat history already on your computer and your GitHub
commits, counts things, and lets your own agent name your months and roast you.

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

**Want a video?** `uv run video/make.py` turns the cards into a 47-second vertical film, `out/wrapped.mp4`. It needs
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

**Leave something out completely:** copy `config.example.json` to `config.json` and list repo or folder names.

## Privacy
- Everything stays on your computer unless you turn on syncing. The only network calls are to GitHub, through `gh`.
- History is opened read-only. Prompts are never saved: exports keep word counts, times, folder names and short prompts of
  up to 40 characters made only of letters. Still, treat exports as private.
- Web chats are more personal, so less is kept: counts, times, running jokes and a fixed list of everyday words like "maybe".
  Topics, titles and all other words are dropped, chats that mention an excluded name are skipped, and nothing is synced.
- `facts.json` hides the names of private repos and of folders that aren't one of your public repos. Read it before sharing:
  words and short prompts come from your real chats.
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

## How it works
See the [diagrams](docs/diagrams/README.md): the pipeline, syncing, and how the slop verdict is decided.

## Add a meme
The running jokes it counts ("make no mistakes", "You're absolutely right") are in `slopwrapped/memes.py`. Pull requests welcome.

## Add another agent
Copy a file in `slopwrapped/agents/`, return `Session` objects, add it to `ALL`, and add a test.
Run the tests with `python -m unittest discover -s tests`.
