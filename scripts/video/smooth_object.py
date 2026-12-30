#!/usr/bin/env python3
"""Smooth a hand-held clip around the toy, so the toy glides instead of shaking.

The builder's "stabilise" steadies the whole picture. When the camera moves around a toy, the background
moves differently from the toy, so the toy still wobbles. This follows points on the toy only, works out the
camera's path, smooths it, and shifts, turns and scales every frame onto the smooth path. The picture is cropped
just enough to hide the moving edges. Nothing is bent: every frame keeps its shape.

Used by build_repair_video.py for a shot's "glide". On its own:
  python3 -I scripts/video/smooth_object.py CLIP start seconds x0 y0 x1 y1 smooth out.mp4 [speed]
x0..y1: a box around the toy at the start (fractions). smooth: seconds of smoothing (1.0 is a good start).
speed: 0.8 plays it slower; in-between frames are mixed after lining up the toy, so it stays sharp.
Prints how much the toy shakes before and after.
"""
import os
import subprocess
import sys

import cv2
import numpy as np

FFMPEG = os.path.expanduser("~/.local/bin/ffmpeg")
W, H, FPS = 1920, 1080, 30


def frames(src, ss, t):
    p = subprocess.Popen([FFMPEG, "-nostdin", "-v", "error", "-ss", str(ss), "-t", str(t), "-i", src, "-an", "-vf",
                          f"fps={FPS},scale={W}:{H}:in_color_matrix=bt709,format=bgr24", "-f", "rawvideo", "-"],
                         stdout=subprocess.PIPE)
    while len(b := p.stdout.read(W * H * 3)) == W * H * 3:
        yield np.frombuffer(b, np.uint8).reshape(H, W, 3)
    p.wait()


def soften(a, seconds):
    """Gaussian smoothing over time; the ends carry on in the direction they were going."""
    s = seconds * FPS
    n = int(3 * s)
    k = np.exp(-0.5 * (np.arange(-n, n + 1) / s) ** 2)
    k /= k.sum()
    out = np.empty_like(a)
    for c in range(a.shape[1]):
        v = a[:, c]
        m = min(n, len(v) - 1)
        left, right = 2 * v[0] - v[m:0:-1], 2 * v[-1] - v[-2:-m - 2:-1]
        v = np.r_[np.full(n - m, left[0]), left, v, right, np.full(n - m, right[-1])]
        out[:, c] = np.convolve(v, k, "valid")
    return out


def track(src, ss, t, box):
    """The toy's place in every frame: x, y of its middle, log size and angle."""
    k = 2
    w, h = W // k, H // k
    b = np.array([box[0] * w, box[1] * h, box[2] * w, box[3] * h])
    mid = np.array([(b[0] + b[2]) / 2, (b[1] + b[3]) / 2])
    half = np.array([b[2] - b[0], b[3] - b[1]]) / 2
    size, angle, path, prev, pts = 0.0, 0.0, [], None, None
    for f in frames(src, ss, t):
        g = cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (w, h), interpolation=cv2.INTER_AREA)
        if prev is not None:
            r = half * np.exp(size) * 0.9
            mask = np.zeros((h, w), np.uint8)
            cv2.ellipse(mask, tuple(int(v) for v in mid), tuple(int(max(8, v)) for v in r), 0, 0, 360, 255, -1)
            pts = cv2.goodFeaturesToTrack(prev, 400, 0.01, 7, mask=mask)
            if pts is not None and len(pts) > 15:
                q, ok, _ = cv2.calcOpticalFlowPyrLK(prev, g, pts, None, winSize=(25, 25), maxLevel=4)
                back, ok2, _ = cv2.calcOpticalFlowPyrLK(g, prev, q, None, winSize=(25, 25), maxLevel=4)
                good = (ok[:, 0] == 1) & (ok2[:, 0] == 1) & (np.abs(back - pts).max((1, 2)) < 0.7)
                if good.sum() > 12:
                    M, _ = cv2.estimateAffinePartial2D(pts[good], q[good], ransacReprojThreshold=2.0)
                    if M is not None:
                        mid = M[:, :2] @ mid + M[:, 2]
                        size += float(np.log(np.hypot(M[0, 0], M[1, 0])))
                        angle += float(np.arctan2(M[1, 0], M[0, 0]))
        path.append([mid[0] * k, mid[1] * k, size, angle])
        prev = g
    return np.array(path)


def fix(p, q):
    """Matrix that moves a frame from the shaky place p to the smooth place q."""
    s, a = np.exp(q[2] - p[2]), q[3] - p[3]
    R = s * np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    return np.c_[R, q[:2] - R @ p[:2]]


def zoom_needed(mats):
    """Smallest zoom about the middle that keeps every moved frame's edges out of sight."""
    c, corners = np.array([W / 2, H / 2]), np.array([[0, 0], [W, 0], [W, H], [0, H]], float)
    for z in np.arange(1, 1.6, 0.005):
        view = c + (corners - c) / z
        if all(((p := (view - M[:, 2]) @ np.linalg.inv(M[:, :2]).T) >= -0.5).all() and
               (p[:, 0] <= W + 0.5).all() and (p[:, 1] <= H + 0.5).all() for M in mats):
            return z
    return 1.6


def shake(p):
    """Jerkiness: how much the toy's speed changes from one frame to the next, in pixels of a 1920-wide frame."""
    return float(np.sqrt((np.diff(p[:, :2], 2, axis=0) ** 2).sum(1).mean()))


def main():
    src, ss, t = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    box, smooth, out = [float(v) for v in sys.argv[4:8]], float(sys.argv[8]), sys.argv[9]
    speed = float(sys.argv[10]) if len(sys.argv) > 10 else 1.0
    path = track(src, ss, t, box)
    # Less smoothing if it would need too much cropping.
    while True:
        goal = soften(path, smooth)
        mats = [fix(p, q) for p, q in zip(path, goal)]
        z = zoom_needed(mats)
        if z <= 1.25 or smooth < 0.3:
            break
        smooth *= 0.85
    c = np.array([W / 2, H / 2])
    enc = subprocess.Popen([FFMPEG, "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "10", out], stdin=subprocess.PIPE)
    source, n, pair = frames(src, ss, t), 0, {}
    for k in range(int((len(path) - 1) / speed) + 1):
        at = k * speed
        a = min(int(at), len(path) - 1)
        b = min(a + 1, len(path) - 1)
        mix = at - a
        q = goal[a] * (1 - mix) + goal[b] * mix
        while n <= b:
            pair[n] = next(source)
            n += 1
        pair = {i: f for i, f in pair.items() if i >= a}

        def placed(i):
            M = fix(path[i], q)
            M = np.c_[M[:, :2] * z, (M[:, 2] - c) * z + c]
            return cv2.warpAffine(pair[i], M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        f = placed(a) if mix < 0.02 or a == b else cv2.addWeighted(placed(a), 1 - mix, placed(b), mix, 0)
        enc.stdin.write(f.tobytes())
    enc.stdin.close()
    if enc.wait():
        raise SystemExit("ffmpeg failed")
    after = track(out, 0, t / speed, box)
    print(f"shake {shake(path):.2f} -> {shake(after):.2f} px, smoothing {smooth:.2f}s, zoom {z:.2f}")


if __name__ == "__main__":
    main()
