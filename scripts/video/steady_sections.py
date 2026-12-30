#!/usr/bin/env python3
"""Find the sharp, steady sections of long hand-work clips (painting under a phone on a stand).

For every clip it samples 3 frames a second and measures, around the sharpest thing in the picture
(the part being painted, not the soft background):
  sharp   how crisp it is (local detail, 0 to about 100)
  still   how far it moves between samples, in % of the frame width (lower = steadier)
  x, y    where it is (fractions of the frame), for the crop
Then it picks the best sections of --window seconds, sharp all through and steady.

Usage (needs cv2, so no -I):
  python3 scripts/video/steady_sections.py FOLDER FIRST LAST --out DIR [--window 9] [--jobs 3]
Writes DIR/<clip>.json and DIR/<clip>.jpg (the chosen sections, start, middle and end).
Clips already measured are skipped.
"""
import argparse
import glob
import json
import os
import re
import subprocess
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np

FF = os.path.expanduser("~/.local/bin/ffmpeg")
FPS, W, H = 3, 640, 360
BOX = 0.30  # side of the watched area, as a fraction of the width


def measure(job):
    path, out, window = job
    name = re.match(r"IMG_\d+", os.path.basename(path)).group(0)
    if os.path.exists(f"{out}/{name}.json"):
        return name
    p = subprocess.Popen([FF, "-nostdin", "-v", "error", "-hwaccel", "videotoolbox", "-i", path, "-an", "-vf",
                          f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=decrease,"
                          f"pad={W}:{H}:-1:-1,format=bgr24", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    rows, small, prev, spot = [], [], None, None
    k = int(BOX * W)
    while True:
        raw = p.stdout.read(W * H * 3)
        if len(raw) < W * H * 3:
            break
        im = np.frombuffer(raw, np.uint8).reshape(H, W, 3)
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
        # Detail that belongs to the part: not skin, not the green mat.
        h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
        skin = (h < 22) & (s > 30) & (s < 150) & (v > 110)
        mat = (h > 55) & (h < 100) & (s > 45)
        keep = cv2.erode((~(skin | mat)).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32)
        lap = np.abs(cv2.Laplacian(cv2.GaussianBlur(g, (3, 3), 0), cv2.CV_32F))
        heat = cv2.blur(lap * keep, (k, k))
        # A small pull to the middle and to where it was before, so it doesn't jump about.
        yy, xx = np.mgrid[0:H, 0:W]
        pull = 1 - 0.25 * np.hypot((xx / W - 0.5), (yy / H - 0.5))
        if spot is not None:
            pull = pull - 0.35 * np.hypot((xx - spot[0]) / W, (yy - spot[1]) / H)
        _, _, _, (cx, cy) = cv2.minMaxLoc(heat * pull)
        spot = (cx, cy)
        x0, y0 = max(0, min(W - k, cx - k // 2)), max(0, min(H - k, cy - k // 2))
        patch = lap[y0:y0 + k, x0:x0 + k]
        sharp = float(np.percentile(patch, 97))
        move = 0.0
        if prev is not None:
            pts = cv2.goodFeaturesToTrack(prev[y0:y0 + k, x0:x0 + k], 60, 0.02, 5)
            if pts is not None and len(pts) > 5:
                pts = pts + np.float32([x0, y0])
                q, ok, _ = cv2.calcOpticalFlowPyrLK(prev, g, pts, None, winSize=(31, 31), maxLevel=4)
                d = (q - pts)[ok.ravel() == 1].reshape(-1, 2)
                if len(d) > 4:
                    move = float(np.hypot(*np.median(d, axis=0))) / W * 100
                else:
                    move = 20.0
        rows.append([round(sharp, 1), round(move, 2), round(cx / W, 3), round(cy / H, 3)])
        small.append(cv2.resize(im, (320, 180)))
        prev = g
    p.wait()
    R = np.array(rows)
    n = len(R)
    w = min(n, int(window * FPS))
    picks = []
    if n >= 6:
        sm, mv = R[:, 0], np.minimum(R[:, 1], 20)
        cand = []
        for i in range(0, n - w + 1):
            a, m = sm[i:i + w], mv[i + 1:i + w]
            cand.append((float(np.percentile(a, 20) - 2.2 * np.percentile(m, 80)), i))
        cand.sort(reverse=True)
        for sc, i in cand:
            if all(abs(i - j) >= w for _, j in picks):
                picks.append((sc, i))
            if len(picks) >= max(1, min(4, round(n / FPS / 22))):
                break
        picks.sort(key=lambda t: t[1])
    secs = [{"ss": round(i / FPS, 2), "t": round(w / FPS, 2), "score": round(sc, 1),
             "sharp": round(float(np.median(R[i:i + w, 0])), 1), "still": round(float(np.median(R[i + 1:i + w, 1])), 2),
             "x": round(float(np.median(R[i:i + w, 2])), 3), "y": round(float(np.median(R[i:i + w, 3])), 3)} for sc, i in picks]
    if picks:
        strip = []
        for s, (_, i) in zip(secs, picks):
            r = np.hstack([small[min(n - 1, i + int(w * f))] for f in (0.08, 0.5, 0.92)]).copy()
            cv2.putText(r, f"{name[4:]} @{s['ss']} s{s['sharp']:.0f} m{s['still']}", (4, 16), 0, 0.5, (0, 0, 0), 4)
            cv2.putText(r, f"{name[4:]} @{s['ss']} s{s['sharp']:.0f} m{s['still']}", (4, 16), 0, 0.5, (0, 255, 255), 1)
            strip.append(r)
        cv2.imwrite(f"{out}/{name}.jpg", np.vstack(strip), [1, 85])
    json.dump({"clip": name, "fps": FPS, "rows": rows, "sections": secs}, open(f"{out}/{name}.json", "w"))
    return name


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("folder")
    ap.add_argument("first", type=int)
    ap.add_argument("last", type=int)
    ap.add_argument("--out", required=True)
    ap.add_argument("--window", type=float, default=9)
    ap.add_argument("--jobs", type=int, default=3)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    clips = [p for p in sorted(glob.glob(os.path.join(os.path.expanduser(a.folder), "IMG_*.M*")))
             if a.first <= int(re.search(r"IMG_(\d+)", p).group(1)) <= a.last]
    with ProcessPoolExecutor(a.jobs) as ex:
        for k, n in enumerate(ex.map(measure, [(p, a.out, a.window) for p in clips]), 1):
            print(f"{k}/{len(clips)} {n}", flush=True)


if __name__ == "__main__":
    main()
