#!/usr/bin/env python3
"""Hold the part being worked on still on the screen.

A stabiliser removes camera shake. Here the phone is on a stand and it is the hands that drift, so this
tracks the part itself and moves the crop with it: the part and the brush point stay put, and the (soft)
background moves a little instead. The crop stops gently at the edge of the picture.

  python3 -I scripts/video/follow_part.py CLIP SS T X Y ZOOM W H OUT
X, Y: where the part is at SS (fractions of the picture). ZOOM: at least 1.2, or there is no room to move.
The builder calls it for a shot's "follow".
"""
import os
import subprocess
import sys

import cv2
import numpy as np

FF = os.path.expanduser("~/.local/bin/ffmpeg")
SW, SH, FPS = 1920, 1080, 30


def read(src, ss, t, w, h, fmt, size):
    p = subprocess.Popen([FF, "-nostdin", "-v", "error", "-ss", str(ss), "-t", str(t), "-i", src, "-an", "-vf",
                          f"fps={FPS},scale={w}:{h}:in_color_matrix=bt709,format={fmt}", "-f", "rawvideo", "-"],
                         stdout=subprocess.PIPE)
    while True:
        raw = p.stdout.read(size)
        if len(raw) < size:
            break
        yield np.frombuffer(raw, np.uint8)
    p.wait()


def track(src, ss, t, x, y):
    """Where the part is in every frame (fractions of the picture)."""
    w, h = 960, 540
    r = int(0.13 * w)
    pos, prev, path = np.array([x * w, y * h]), None, []
    for raw in read(src, ss, t, w, h, "bgr24", w * h * 3):
        im = raw.reshape(h, w, 3)
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        if prev is not None:
            mask = np.zeros((h, w), np.uint8)
            cv2.circle(mask, (int(pos[0]), int(pos[1])), r, 255, -1)
            mask[(hsv[..., 0] > 55) & (hsv[..., 0] < 100) & (hsv[..., 1] > 45)] = 0  # not the green mat
            pts = cv2.goodFeaturesToTrack(prev, 150, 0.01, 6, mask=mask)
            if pts is not None and len(pts) >= 6:
                lk = dict(winSize=(25, 25), maxLevel=3)
                q, ok, _ = cv2.calcOpticalFlowPyrLK(prev, g, pts, None, **lk)
                back, ok2, _ = cv2.calcOpticalFlowPyrLK(g, prev, q, None, **lk)
                good = (ok.ravel() == 1) & (ok2.ravel() == 1) & (np.abs(back - pts).max(axis=(1, 2)) < 1)
                if good.sum() >= 5:
                    a, b = pts[good].reshape(-1, 2), q[good].reshape(-1, 2)
                    m, _ = cv2.estimateAffinePartial2D(a, b, ransacReprojThreshold=1.5)
                    step = (m @ np.array([pos[0], pos[1], 1]) - pos) if m is not None else np.median(b - a, axis=0)
                    if np.hypot(*step) < 40:
                        pos = pos + step
                        pos = np.clip(pos, [0, 0], [w, h])
        path.append(pos / [w, h])
        prev, hsv = g, cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    return np.array(path)


def smooth(p, sigma):
    k = np.exp(-0.5 * (np.arange(-4 * sigma, 4 * sigma + 1) / sigma) ** 2)
    pad = np.pad(p, ((4 * sigma, 4 * sigma), (0, 0)), mode="edge")
    return np.stack([np.convolve(pad[:, i], k / k.sum(), "valid") for i in range(2)], axis=1)


def main():
    src, out = sys.argv[1], sys.argv[9]
    ss, t, x, y, zoom = map(float, sys.argv[2:7])
    W, H = int(sys.argv[7]), int(sys.argv[8])
    part = track(src, ss, t, x, y)
    # The crop, with the frame's own shape; its size as fractions of the picture.
    cw, ch = min(1, (W / H) / (SW / SH)) / zoom, min(1, (SW / SH) / (W / H)) / zoom
    # Follow closely enough to hold the part still, softly enough not to pass on the tracker's own jitter.
    see = smooth(part, 3)
    lo, hi = np.array([cw / 2, ch / 2]), np.array([1 - cw / 2, 1 - ch / 2])
    # A part near the edge is held a little off-centre, so the crop never runs out of picture.
    for i in (0, 1):
        need_lo, need_hi = lo[i] - see[:, i].min(), hi[i] - see[:, i].max()
        see[:, i] += np.clip(0, need_lo, need_hi) if need_lo <= need_hi else (need_lo + need_hi) / 2
    see = smooth(np.clip(see, lo, hi), 4)
    see = np.clip(see, lo, hi)
    enc = subprocess.Popen([FF, "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,"
                            "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709,format=yuv420p",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", out], stdin=subprocess.PIPE)
    k = W / (cw * SW)
    for i, raw in enumerate(read(src, ss, t, SW, SH, "bgr24", SW * SH * 3)):
        cx, cy = see[min(i, len(see) - 1)] * [SW, SH]
        m = np.float32([[k, 0, W / 2 - k * cx], [0, k, H / 2 - k * cy]])
        enc.stdin.write(cv2.warpAffine(raw.reshape(SH, SW, 3), m, (W, H), flags=cv2.INTER_CUBIC,
                                       borderMode=cv2.BORDER_REPLICATE).tobytes())
    enc.stdin.close()
    enc.wait()
    before = np.abs(part - part[0]).max(axis=0) * 100
    after = (np.abs((part - see) - (part[0] - see[0])).max(axis=0) * 100)
    print(f"part drifted {before[0]:.1f}% x {before[1]:.1f}% of the picture, now {after[0]:.1f}% x {after[1]:.1f}%")


if __name__ == "__main__":
    main()
