#!/usr/bin/env python3
"""Find where the work happens in landscape clips, for portrait (Shorts) crops.

For each clip, frame differences at low resolution give a motion map over time.
Prints, per clip, the most active section of --window seconds and the crop
centre (x, y fractions) of the motion inside it, and writes contact sheets with
that crop drawn on frames from the section, so the brush tip can be checked by eye.

Usage:
  python3 -I scripts/video/motion_focus.py <folder> <first> <last> [--window 1.2] [--out DIR]
  (first/last are IMG numbers, e.g. 6116 6232; results also saved as DIR/motion.json)
"""
import argparse
import json
import os
import re
import subprocess

import numpy as np
from PIL import Image, ImageDraw

FFMPEG = os.path.expanduser("~/.local/bin/ffmpeg")
FFPROBE = os.path.expanduser("~/.local/bin/ffprobe")
W, H, FPS = 192, 108, 6
CROP_W = 1080 / 1920 * 1080 / 1920  # portrait crop width as a fraction of a 16:9 frame


def frames(path):
    raw = subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-i", path, "-vf",
                          f"fps={FPS},scale={W}:{H},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)


def analyse(path, window):
    f = frames(path)
    d = np.abs(np.diff(f, axis=0))
    d[d < 12] = 0                       # ignore sensor noise and slow light changes
    energy = d.sum(axis=(1, 2))
    n = max(1, round(window * FPS))
    if len(energy) <= n:
        start = 0
    else:
        # most active window, but avoid camera bumps: penalise frames where
        # more than 35% of the picture changes at once
        moving = (d > 0).mean(axis=(1, 2))
        score = np.where(moving > 0.35, 0, energy)
        start = int(np.argmax(np.convolve(score, np.ones(n), "valid")))
    m = d[start:start + n].sum(axis=0)
    if m.sum() == 0:
        cx, cy = 0.5, 0.5
    else:
        ys, xs = np.mgrid[0:H, 0:W]
        cx, cy = (m * xs).sum() / m.sum() / W, (m * ys).sum() / m.sum() / H
    return {"ss": round(start / FPS, 2), "focus": round(float(cx), 3),
            "focus_y": round(float(cy), 3),
            "activity": round(float(energy[start:start + n].mean() / (W * H)), 2)}


def strip(path, ss, window, focus, label):
    ims = []
    for k in range(3):
        t = ss + window * k / 2
        r = subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-ss", f"{t:.2f}", "-i", path,
                            "-frames:v", "1", "-vf", "scale=320:-2", "-f", "image2pipe",
                            "-vcodec", "png", "-"], capture_output=True).stdout
        import io
        im = Image.open(io.BytesIO(r)).convert("RGB")
        if im.width > im.height:
            dr = ImageDraw.Draw(im)
            cw = CROP_W * im.width
            x0 = min(max(0, focus * im.width - cw / 2), im.width - cw)
            dr.rectangle([x0, 0, x0 + cw, im.height - 1], outline="yellow", width=3)
        ims.append(im)
    h = max(i.height for i in ims)
    row = Image.new("RGB", (sum(i.width for i in ims) + 150, h), "black")
    ImageDraw.Draw(row).text((4, 4), label, fill="white")
    x = 150
    for i in ims:
        row.paste(i, (x, 0))
        x += i.width
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("first", type=int)
    ap.add_argument("last", type=int)
    ap.add_argument("--window", type=float, default=1.2)
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    folder = os.path.expanduser(a.folder)
    clips = []
    for f in sorted(os.listdir(folder)):
        m = re.match(r"IMG_(\d+)", f)
        if m and a.first <= int(m.group(1)) <= a.last and f.lower().endswith((".mov", ".mp4")):
            clips.append(f)
    os.makedirs(a.out, exist_ok=True)
    res, rows = {}, []
    for f in clips:
        p = os.path.join(folder, f)
        r = analyse(p, a.window)
        res[f[:8]] = r
        print(f[:8], r, flush=True)
        rows.append(strip(p, r["ss"], a.window, r["focus"],
                          f"{f[:8]}\nss {r['ss']}\nfx {r['focus']}\nact {r['activity']}"))
    json.dump(res, open(os.path.join(a.out, "motion.json"), "w"), indent=1)
    for s in range(0, len(rows), 12):
        part = rows[s:s + 12]
        sheet = Image.new("RGB", (max(r.width for r in part), sum(r.height for r in part)), "black")
        y = 0
        for r in part:
            sheet.paste(r, (0, y))
            y += r.height
        sheet.save(os.path.join(a.out, f"motion-{s // 12 + 1:02d}.jpg"), quality=80)


if __name__ == "__main__":
    main()
