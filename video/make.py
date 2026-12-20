# /// script
# requires-python = ">=3.9"
# dependencies = ["playwright", "imageio-ffmpeg"]
# ///
"""out/wrapped.html -> out/wrapped.mp4 (1080 x 1920, 30 fps, silent).   Run: uv run video/make.py

Uses the Chrome or Edge already on this computer. Nothing is uploaded.
Add --stills to save one picture per scene instead, for a quick look.
"""
import argparse
import subprocess
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import Error, sync_playwright

p = argparse.ArgumentParser()
p.add_argument("--out", default="out")
p.add_argument("--fps", type=int, default=30)
p.add_argument("--stills", action="store_true")
a = p.parse_args()
out = Path(a.out).resolve()
page_file = out / "wrapped.html"
if not page_file.exists():
    raise SystemExit("Run this first: python -m slopwrapped cards")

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
    else:
        target = out / "wrapped.mp4"
        enc = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg",
                                "-framerate", str(a.fps), "-i", "-", "-c:v", "libx264", "-crf", "19", "-preset", "medium",
                                "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p",
                                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                                "-movflags", "+faststart", str(target)], stdin=subprocess.PIPE)
        n = round(film["total"] * a.fps)
        for i in range(n):
            draw(i / a.fps)
            enc.stdin.write(page.screenshot(type="jpeg", quality=95))
            if i % (a.fps * 5) == 0:
                print(f"{i / a.fps:.0f}s of {film['total']:.0f}s", flush=True)
        enc.stdin.close()
        if enc.wait():
            raise SystemExit("The video encoder failed.")
        print("saved", target)
    browser.close()
