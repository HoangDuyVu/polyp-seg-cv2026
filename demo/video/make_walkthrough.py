"""Composites the walkthrough video from the frames recorded by capture_walkthrough.mjs.

Step 1: node demo/video/capture_walkthrough.mjs <dir>     (static site on :8090, demo server on :8000)
Step 2: python demo/video/make_walkthrough.py <dir>       -> demo/video/out/polyp-demo.mp4

On top of each recorded frame it draws the mouse cursor (with a ripple on clicks) and a caption bar
with the part label (Project page / Live demo). The two parts are joined with a short cross-fade.
Audio: the soft pad + click sounds of make_video.py, gaps filled so the track never goes silent.
Every number on screen is what the real pages showed during recording (real checkpoints).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from make_video import OUT, build_audio, font, write_wav

FADE = 15            # frames of cross-fade between the two parts
CAPTION_FADE = 8     # frames for a new caption to fade in
RIPPLE = 14          # frames of the click ripple
PART_COLOR = {"Project page": (43, 92, 230), "Live demo": (19, 150, 105)}
F_CAP = font("seguisb.ttf", 30)
F_KICK = font("segoeuib.ttf", 21)
CURSOR = [(0, 0), (0, 25), (6, 19), (11, 30), (15, 28), (10, 18), (18, 18)]


def draw_cursor(canvas: Image.Image, x: float, y: float, clicked_ago: int | None):
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if clicked_ago is not None and clicked_ago < RIPPLE:
        t = clicked_ago / RIPPLE
        r = 10 + 26 * t
        d.ellipse((x - r, y - r, x + r, y + r), outline=(43, 92, 230, int(220 * (1 - t))), width=4)
        d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=(43, 92, 230, int(120 * (1 - t))))
    pts = [(x + px * 1.15, y + py * 1.15) for px, py in CURSOR]
    shadow = [(px + 2, py + 3) for px, py in pts]
    d.polygon(shadow, fill=(0, 0, 0, 70))
    d.polygon(pts, fill=(255, 255, 255, 255), outline=(17, 21, 31, 255))
    d.line(pts + [pts[0]], fill=(17, 21, 31, 255), width=2)
    canvas.alpha_composite(layer)


def draw_caption(canvas: Image.Image, part: str, text: str, alpha: float):
    if not text or alpha <= 0:
        return
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    kick = part.upper()
    kw = d.textlength(kick, font=F_KICK) + 28
    tw = d.textlength(text, font=F_CAP)
    width = kw + tw + 52
    x0 = (canvas.width - width) / 2
    y0, h = canvas.height - 100, 64
    a = int(255 * alpha)
    d.rounded_rectangle((x0, y0, x0 + width, y0 + h), radius=18, fill=(17, 21, 31, int(228 * alpha)))
    color = PART_COLOR.get(part, (43, 92, 230))
    d.rounded_rectangle((x0 + 12, y0 + 14, x0 + 12 + kw, y0 + h - 14), radius=10, fill=color + (a,))
    d.text((x0 + 12 + kw / 2, y0 + h / 2), kick, font=F_KICK, fill=(255, 255, 255, a), anchor="mm")
    d.text((x0 + 12 + kw + 20, y0 + h / 2), text, font=F_CAP, fill=(255, 255, 255, a), anchor="lm")
    canvas.alpha_composite(layer)


def main():
    for stream in (sys.stdout, sys.stderr):  # Windows console is cp1252; make_video logs in Vietnamese
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "shots" / "walkthrough")
    tl = json.loads((folder / "timeline.json").read_text(encoding="utf-8"))
    fps, W, H = tl["fps"], tl["width"], tl["height"]
    frames, clicks = tl["frames"], sorted(tl["clicks"])
    starts = [p["at"] for p in tl["parts"]]
    names = [p["name"] for p in tl["parts"]]
    total = len(frames) / fps
    print(f"{len(frames)} frames, {total:.1f} s; parts at {[round(s / fps, 1) for s in starts]}", flush=True)

    silent = OUT / "walkthrough-silent.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p",
           "-tune", "stillimage", str(silent)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    cache: dict[str, Image.Image] = {}

    def load(name):
        if name not in cache:
            if len(cache) > 4:
                cache.pop(next(iter(cache)))
            cache[name] = Image.open(folder / "frames" / name).convert("RGBA")
        return cache[name]

    cap_since, prev_cap = 0, None
    for i, fr in enumerate(frames):
        part = max(k for k, s in enumerate(starts) if s <= i)
        canvas = load(fr["img"]).copy()
        # cross-fade from the last frame of the previous part
        if part > 0 and i - starts[part] < FADE:
            before = load(frames[starts[part] - 1]["img"])
            canvas = Image.blend(before, canvas, (i - starts[part] + 1) / FADE)
        ago = None
        for c in clicks:
            if c <= i:
                ago = i - c
        cur_part_start = starts[part]
        if ago is not None and i - ago < cur_part_start:
            ago = None
        draw_cursor(canvas, *fr["cur"], ago)
        if fr["cap"] != prev_cap:
            cap_since, prev_cap = i, fr["cap"]
        draw_caption(canvas, names[part], fr["cap"], min(1.0, (i - cap_since + 1) / CAPTION_FADE))
        proc.stdin.write(canvas.convert("RGB").tobytes())
        if i % 300 == 0:
            print(f"  frame {i}/{len(frames)}", flush=True)
    proc.stdin.close()
    if proc.wait():
        raise SystemExit("ffmpeg failed while encoding the video")

    cues = [(c / fps, "click") for c in clicks] + [(s / fps, "whoosh") for s in starts[1:]]
    audio = OUT / "walkthrough-audio.wav"
    write_wav(audio, build_audio(total, cues))
    final = OUT / "polyp-demo.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(audio), "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(final)], check=True)
    silent.unlink()
    audio.unlink()
    print("done:", final, flush=True)


if __name__ == "__main__":
    main()
