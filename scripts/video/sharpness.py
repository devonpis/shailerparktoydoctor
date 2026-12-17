#!/usr/bin/env python3
"""Sharpness and motion over time inside each clip's portrait crop.

Reads a job's Short, and for every clip piece samples the whole source clip at
4 fps inside the piece's crop (its "focus"), measuring sharpness (variance of the
Laplacian: low = blurry, out of focus or motion-blurred) and motion. Saves the
curves as JSON so pieces can be moved to their sharpest section or dropped.

Usage:
  python3 -I scripts/video/sharpness.py <job> [--short 1] --out FILE.json
"""
import argparse
import glob
import json
import os
import subprocess

import numpy as np

FFMPEG = os.path.expanduser("~/.local/bin/ffmpeg")
FPS, W, H = 4, 960, 540


def frames(path):
    raw = subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-i", path, "-vf",
                          f"fps={FPS},scale={W}:{H},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)


def lap_var(a):
    lap = (-4 * a[1:-1, 1:-1] + a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:])
    return float(lap.var())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("job")
    ap.add_argument("--short", type=int, default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    job = json.load(open(os.path.join(here, "jobs", f"{a.job}.json")))
    folder = os.path.expanduser(job["folder"])
    cw = round(H * 9 / 16)
    res = {}
    for shot in job["shorts"][a.short - 1]["shots"]:
        for p in shot.get("montage", [shot]):
            if "clip" not in p or p["clip"] in res:
                continue
            path = glob.glob(os.path.join(folder, p["clip"] + "*"))[0]
            f = frames(path)
            if f.shape[2] < f.shape[1]:          # portrait clip: use the whole frame
                x0, x1 = 0, f.shape[2]
            else:
                x0 = int(min(max(0, p.get("focus", 0.5) * W - cw / 2), W - cw))
                x1 = x0 + cw
            c = f[:, :, x0:x1]
            sharp = [round(lap_var(fr), 1) for fr in c]
            motion = [0.0] + [round(float(np.abs(c[i] - c[i - 1]).mean()), 2) for i in range(1, len(c))]
            res[p["clip"]] = {"fps": FPS, "sharp": sharp, "motion": motion}
            print(p["clip"], "median sharpness", round(float(np.median(sharp)), 1), flush=True)
    json.dump(res, open(a.out, "w"))


if __name__ == "__main__":
    main()
