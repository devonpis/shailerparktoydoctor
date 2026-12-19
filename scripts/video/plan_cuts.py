#!/usr/bin/env python3
"""Plan Shorts cuts from long work clips: several sharp cuts per clip, each
centred on the object.

For every clip it samples frames at 2 fps and, per frame:
  - finds the object: pixels of the object's colour ("blue" painted miniatures,
    "grey" bare plastic) weighted by local detail, so the in-focus object counts
    and blurry background of the same colour (a wet-palette sponge) does not;
  - measures sharpness (variance of the Laplacian) in a portrait window around it;
  - measures motion.
  - measures action: change between frames on and around the object (the brush
    tip working), and where it happens.
Then it picks the requested number of non-overlapping windows with the most
action among the sharp ones (blurry windows are skipped), and gives each cut its
own crop centre (focus, focus_y), between the object and the action.
Analysis is cached per clip when the plan has "cache": DIR.

Usage:
  python3 -I scripts/video/plan_cuts.py PLAN.json OUT.json
PLAN.json: {"folder": "...", "out_dur": 2.0, "clips": [
    {"clip": "IMG_5707", "cuts": 2, "colour": "blue", "zoom": 1.25,
     "rotate": 90, "speed": 2.0, "out_dur": 2.0}, ...]}
OUT.json: the same clips, each with "cuts": [{ss, t, speed, focus, focus_y,
          zoom, sharp, steady}], sharpest-first scores kept for review.
"""
import glob
import json
import os
import subprocess
import sys

import numpy as np

FFMPEG = os.path.expanduser("~/.local/bin/ffmpeg")
FPS, SW = 2, 480                      # analysis rate and width


def frames(path):
    p = subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-i", path, "-vf",
                        f"fps={FPS},scale={SW}:-2", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True)
    probe = subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-i", path, "-vf",
                            f"scale={SW}:-2", "-frames:v", "1", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    h = len(probe) // (SW * 3)
    a = np.frombuffer(p.stdout, np.uint8)
    return a[: len(a) // (SW * h * 3) * SW * h * 3].reshape(-1, h, SW, 3).astype(np.float32) / 255


def hsv(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn + 1e-6
    h = np.where(mx == r, (g - b) / d % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, d / (mx + 1e-6), mx


def box(a, k):
    """Box blur by k in both directions (cumulative sums)."""
    c = np.cumsum(np.cumsum(np.pad(a, ((k + 1, k), (k + 1, k)), mode="edge"), 0), 1)
    return (c[2 * k + 1:, 2 * k + 1:] - c[:-2 * k - 1, 2 * k + 1:]
            - c[2 * k + 1:, :-2 * k - 1] + c[:-2 * k - 1, :-2 * k - 1]) / (2 * k + 1) ** 2


def lap(g):
    l = np.zeros_like(g)
    l[1:-1, 1:-1] = -4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
    return l


def analyse(path, colour, zoom, rotate=0):
    """Per analysed frame: object centre (cx, cy), action centre (ax, ay),
    action amount, sharpness and motion inside the portrait crop."""
    f = frames(path)
    if rotate:
        f = np.ascontiguousarray(np.rot90(f, k=-rotate // 90, axes=(1, 2)))
    n, h, w, _ = f.shape
    # portrait crop window in analysis pixels (cover crop, then zoom)
    if w > h:
        cw, ch = h * 9 / 16 / zoom, h / zoom
    else:
        cw, ch = w / zoom, w * 16 / 9 / zoom
    cw, ch = int(min(cw, w)), int(min(ch, h))
    ys, xs = np.mgrid[0:h, 0:w]
    out = {k: [] for k in ("cx", "cy", "ax", "ay", "act", "sharp", "motion")}
    prev = None
    for fr in f:
        H, S, V = hsv(fr)
        if colour == "grey":
            m = (S < 0.14) & (V > 0.22) & (V < 0.8)
        else:
            m = (H > 212) & (H < 268) & (S > 0.25) & (V > 0.1) & (V < 0.92)
        g = fr.mean(-1)
        detail = box(np.abs(lap(g)), 3)
        wgt = box(m * detail, 6)
        if wgt.sum() < 1e-3:
            x, y = w / 2, h / 2
            near_obj = np.zeros_like(g)
        else:
            # centre of the strongest blob: weighted mean around the peak
            py, px = np.unravel_index(np.argmax(wgt), wgt.shape)
            disk = ((xs - px) ** 2 + (ys - py) ** 2) < (0.6 * min(cw, ch)) ** 2
            near = wgt * disk
            x, y = (near * xs).sum() / near.sum(), (near * ys).sum() / near.sum()
            near_obj = (box(m.astype(np.float32), 10) > 0.08) & disk
        # action: change between frames on and right around the object
        # (the brush tip working, the model being turned), not hands elsewhere
        if prev is None:
            a, axx, ayy = 0.0, x, y
        else:
            am = box(np.abs(g - prev), 4) * near_obj
            a = float(am.mean() * 1000)
            if am.sum() > 1e-6:
                axx, ayy = (am * xs).sum() / am.sum(), (am * ys).sum() / am.sum()
            else:
                axx, ayy = x, y
        x0 = int(min(max(0, x - cw / 2), w - cw))
        y0 = int(min(max(0, y - ch / 2), h - ch))
        crop = g[y0:y0 + ch, x0:x0 + cw]
        out["sharp"].append(float(lap(crop)[1:-1, 1:-1].var() * 1e4))
        out["motion"].append(0.0 if prev is None else float(np.abs(crop - prev[y0:y0 + ch, x0:x0 + cw]).mean() * 100))
        prev = g
        out["cx"].append(x / w); out["cy"].append(y / h)
        out["ax"].append(axx / w); out["ay"].append(ayy / h)
        out["act"].append(a)
    return {k: np.array(v) for k, v in out.items()}


def pick(A, k, n_win):
    """k non-overlapping windows of n_win frames with the most action on the
    object, among those that are sharp enough (25th-percentile sharpness at
    least 70% of the clip's median) and hold the crop steady."""
    sharp, act = A["sharp"], A["act"]
    fx = 0.4 * A["cx"] + 0.6 * A["ax"]
    fy = 0.4 * A["cy"] + 0.6 * A["ay"]
    N = len(sharp)
    if N <= n_win:
        return [0]
    med = max(np.median(sharp), 1e-6)
    a75 = max(np.percentile(act, 75), 1e-6)
    scores = []
    for s in range(0, N - n_win + 1):
        sl = slice(s, s + n_win)
        sn = np.percentile(sharp[sl], 25) / med
        steady = float(np.hypot(fx[sl].std(), fy[sl].std()))
        sc = (act[sl].mean() / a75) * min(sn, 1.5) * max(0.2, 1 - 5 * steady)
        if sn < 0.7:
            sc *= 0.1
        scores.append(sc)
    scores = np.array(scores)
    chosen = []
    gap = n_win + max(1, n_win // 2)
    for s in np.argsort(-scores):
        if all(abs(s - c) >= gap for c in chosen):
            chosen.append(int(s))
        if len(chosen) == k:
            break
    return sorted(chosen)


def main():
    plan = json.load(open(sys.argv[1]))
    folder = os.path.expanduser(plan["folder"])
    out_dur = plan.get("out_dur", 2.0)
    cache = plan.get("cache")
    res = []
    for c in plan["clips"]:
        path = glob.glob(os.path.join(folder, c["clip"] + "*"))[0]
        zoom, rot, col = c.get("zoom", 1.0), c.get("rotate", 0), c.get("colour", "blue")
        cf = cache and os.path.join(os.path.expanduser(cache), f"{c['clip']}-{col}-{zoom}-{rot}.npz")
        if cf and os.path.exists(cf):
            A = dict(np.load(cf))
        else:
            A = analyse(path, col, zoom, rot)
            if cf:
                os.makedirs(os.path.dirname(cf), exist_ok=True)
                np.savez(cf, **A)
        speed = c.get("speed", 2.0)
        od = c.get("out_dur", out_dur)
        n_win = max(1, round(od * speed * FPS))
        fx = 0.4 * A["cx"] + 0.6 * A["ax"]
        fy = 0.4 * A["cy"] + 0.6 * A["ay"]
        cuts = []
        for s in pick(A, c["cuts"], n_win):
            sl = slice(s, s + n_win)
            cuts.append({"ss": round(s / FPS, 2), "t": round(od * speed, 2), "speed": speed,
                         "focus": round(float(np.median(fx[sl])), 3),
                         "focus_y": round(float(np.median(fy[sl])), 3), "zoom": zoom, "rotate": rot,
                         "sharp": round(float(np.percentile(A["sharp"][sl], 25)), 1),
                         "act": round(float(A["act"][sl].mean()), 2)})
        res.append({**c, "cuts": cuts, "clip_sharp_median": round(float(np.median(A["sharp"])), 1)})
        print(c["clip"], len(A["sharp"]), "frames,", [(x["ss"], x["act"], x["sharp"]) for x in cuts], flush=True)
    json.dump(res, open(sys.argv[2], "w"), indent=1)


if __name__ == "__main__":
    main()
