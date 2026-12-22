# /// script
# requires-python = ">=3.9"
# dependencies = ["playwright", "imageio-ffmpeg", "numpy", "scipy"]
# ///
"""out/wrapped.html -> out/wrapped.mp4 (1080 x 1920, 30 fps, with music).   Run: uv run video/make.py

Uses the Chrome or Edge already on this computer. Nothing is uploaded.
The music comes from out/tune.json, or a built-in tune if there is none. See "Music" in AGENTS.md.
--stills      save one picture per scene instead, for a quick look
--music-only  keep the pictures of the last export and only redo the music, in seconds
--no-music    export a silent film
"""
import argparse
import re
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import Error, sync_playwright

import music
import tune

p = argparse.ArgumentParser()
p.add_argument("--out", default="out")
p.add_argument("--fps", type=int, default=30)
mode = p.add_mutually_exclusive_group()
for flag in ("--stills", "--music-only", "--no-music"):
    mode.add_argument(flag, action="store_true")
a = p.parse_args()
out = Path(a.out).resolve()
page_file = out / "wrapped.html"
if not page_file.exists():
    raise SystemExit("Run this first: python -m slopwrapped cards")
target = out / "wrapped.mp4"
if a.music_only and not (target.exists() and target.stat().st_mtime >= page_file.stat().st_mtime):
    raise SystemExit("The cards are newer than the video. Export it again without --music-only.")
song = tune.load(out / "tune.json")     # before the slow part, so a mistake in it shows up now
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def add_music(film, pictures, target):
    """Render the tune for this film and put it under the pictures, at the loudness phones and social apps expect."""
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        wav, done = Path(tmp) / "tune.wav", Path(tmp) / "done.mp4"
        music.render(film, song, wav)
        log = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(wav), "-af", "ebur128", "-f", "null", "-"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stderr
        gain = -14 - float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(pictures), "-i", str(wav), "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-af", f"volume={gain:.2f}dB,alimiter=limit=0.84:level=false", "-ar", "48000",
                        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(done)], check=True)
        done.replace(target)

with sync_playwright() as pw:
    browser = None
    for channel in ("chrome", "msedge"):
        try:
            browser = pw.chromium.launch(channel=channel)
            break
        except Error:
            continue
    if not browser:
        raise SystemExit("Needs Chrome or Edge installed.")
    page = browser.new_page(viewport={"width": 540, "height": 960}, device_scale_factor=2, reduced_motion="reduce")
    page.goto(page_file.as_uri())
    page.evaluate(Path(__file__).with_name("timeline.js").read_text(encoding="utf-8"))
    film = page.evaluate("({total: __film.total, starts: __film.starts, ids: __film.ids})")
    draw = lambda t: page.evaluate("t => new Promise(r => {__film.frame(t); requestAnimationFrame(() => r())})", t)
    if a.stills:
        (out / "stills").mkdir(exist_ok=True)
        ends = film["starts"][1:] + [film["total"]]
        for i, (name, end) in enumerate(zip(film["ids"], ends), 1):
            draw(film["starts"][i - 1])
            draw(end - 0.6)
            page.screenshot(path=str(out / "stills" / f"{i:02}-{name}.png"))
        print("saved", out / "stills")
    elif a.music_only:
        add_music(film, target, target)
        print("saved", target)
    else:
        silent = out / "wrapped-silent.mp4"
        enc = subprocess.Popen([FFMPEG, "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg",
                                "-framerate", str(a.fps), "-i", "-", "-c:v", "libx264", "-crf", "19", "-preset", "medium",
                                "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p",
                                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                                "-movflags", "+faststart", str(silent)], stdin=subprocess.PIPE)
        n = round(film["total"] * a.fps)
        for i in range(n):
            draw(i / a.fps)
            enc.stdin.write(page.screenshot(type="jpeg", quality=95))
            if i % (a.fps * 5) == 0:
                print(f"{i / a.fps:.0f}s of {film['total']:.0f}s", flush=True)
        enc.stdin.close()
        if enc.wait():
            raise SystemExit("The video encoder failed.")
        if a.no_music:
            silent.replace(target)
        else:
            print("adding the music", flush=True)
            add_music(film, silent, target)
            silent.unlink()
        print("saved", target)
    browser.close()
