#!/usr/bin/env python3
"""Render an STL part slowly turning, as a vertical clip for a repair Short.

Usage: python3 scripts/video/render_stl.py PART.stl OUT.mp4 [--seconds 10]
"""
import argparse
import os
import subprocess

import cv2
import numpy as np

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("stl")
ap.add_argument("out")
ap.add_argument("--seconds", type=float, default=10)
ap.add_argument("--turn", type=float, default=150, help="degrees turned over the clip")
args = ap.parse_args()
W, H, FPS, SS = 1080, 1920, 30, 2

raw = open(args.stl, "rb").read()
n = int.from_bytes(raw[80:84], "little")
rec = np.frombuffer(raw[84:], np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), n)
tri = rec["v"].astype(float)
tri -= (tri.reshape(-1, 3).max(0) + tri.reshape(-1, 3).min(0)) / 2
size = np.linalg.norm(tri.reshape(-1, 3), axis=1).max()

yy = np.linspace(0, 1, H * SS)[:, None, None]
bg = np.repeat((1 - yy) * np.array([232, 238, 242]) + yy * np.array([196, 208, 216]), W * SS, 1).astype(np.uint8)  # BGR
shadow = np.zeros((H * SS, W * SS), np.uint8)
cv2.ellipse(shadow, (W * SS // 2, int(H * SS * .60)), (int(W * SS * .33), int(H * SS * .045)), 0, 0, 360, 90, -1)
small = cv2.GaussianBlur(cv2.resize(shadow, (W // 4, H // 4)), (0, 0), 12)
shadow = cv2.resize(small, (W * SS, H * SS))[..., None] / 255
bg = (bg * (1 - shadow)).astype(np.uint8)
light = np.array([-.45, .75, .6]); light /= np.linalg.norm(light)
half = light + [0, 0, 1]; half /= np.linalg.norm(half)
ffmpeg = os.path.expanduser("~/.local/bin/ffmpeg")
enc = subprocess.Popen([ffmpeg if os.path.exists(ffmpeg) else "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", args.out], stdin=subprocess.PIPE)
tilt = np.radians(-52)
RX = np.array([[1, 0, 0], [0, np.cos(tilt), -np.sin(tilt)], [0, np.sin(tilt), np.cos(tilt)]])
total = round(args.seconds * FPS)
for k in range(total):
    a = np.radians(args.turn * k / total)
    RZ = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    v = tri @ (RX @ RZ).T                       # x right, y up, z towards the viewer
    nor = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]); nor /= np.linalg.norm(nor, axis=1, keepdims=True) + 1e-12
    p = v[..., :2] * (14 * size / (14 * size - v[..., 2:])) * (W * SS * .40 / size)
    p = np.stack([W * SS / 2 + p[..., 0], H * SS * .47 - p[..., 1]], -1)
    lum = .16 + .5 * np.clip(nor @ light, 0, 1) + .35 * np.clip(nor @ half, 0, 1) ** 24
    col = np.clip(lum[:, None] * np.array([150, 138, 130]), 0, 255)
    img = bg.copy()
    vis = np.where(nor[:, 2] > 0)[0]
    for i in vis[np.argsort(v[vis, :, 2].mean(1))]:
        q = np.round(p[i] * 16).astype(np.int32)
        cv2.fillConvexPoly(img, q, col[i].tolist(), cv2.LINE_8, 4)
        cv2.polylines(img, [q], True, col[i].tolist(), 1, cv2.LINE_8, 4)
    enc.stdin.write(cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA).tobytes())
enc.stdin.close()
raise SystemExit(enc.wait())
