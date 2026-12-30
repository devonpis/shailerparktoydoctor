#!/usr/bin/env python3
"""The working sounds of a repair video: the clips' own clicks and snips, cleaned and turned up.

build_repair_video.py runs this for shots with "tool_sound":
  python3 -I scripts/video/tool_sounds.py spec.json out.wav

Only what the phone recorded is used. The steady room noise is taken out, then the rest is turned up.
Made-up or added sounds are not wanted: they sounded fake (owner, 2026-12-30). A clip where the tool can't be
heard (sanding, painting) stays quiet under the music.
"""
import json
import os
import subprocess
import sys
import wave

import numpy as np
from scipy import signal

FFMPEG = os.path.expanduser("~/.local/bin/ffmpeg")
SR = 48000
PEAK, MOST = -9, 30  # loudest moment of a shot, and the most a quiet clip is turned up (dB)


def db(v):
    return 10 ** (v / 20)


def read_clip(src, ss, t):
    r = subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-ss", f"{max(0, ss):.3f}", "-t", f"{t:.3f}", "-i", src,
                        "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).copy()


def clean(x):
    """Take out the steady room noise. Each frequency is turned down by an amount that depends on how far it
    rises above its usual level; smoothing over neighbours avoids the watery sound of a hard cut-off."""
    x = signal.sosfilt(signal.butter(4, 180, "hp", fs=SR, output="sos"), x)
    _, _, Z = signal.stft(x, SR, nperseg=1024, noverlap=768)
    p = np.abs(Z) ** 2
    floor = np.median(p, axis=1, keepdims=True) / 0.69 + 1e-14  # average power of the noise
    near = signal.convolve2d(p, np.ones((7, 3)) / 21, mode="same", boundary="symm")
    gain = np.clip(1 - 2.2 * floor / near, 0.05, 1)
    gain = signal.convolve2d(gain, np.ones((5, 3)) / 15, mode="same", boundary="symm")
    _, y = signal.istft(Z * gain, SR, nperseg=1024, noverlap=768)
    return np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)].astype(np.float32)


def edges(x, ms=20):
    n = min(len(x) // 2, int(ms / 1000 * SR))
    x[:n] *= np.linspace(0, 1, n)
    x[-n:] *= np.linspace(1, 0, n)
    return x


def build(spec, out):
    track = np.zeros(int((spec["total"] + 1) * SR), np.float32)
    for s in spec["shots"]:
        lead = min(3.0, s["ss"])  # some sound around the shot, to learn the room noise from
        x = clean(read_clip(s["src"], s["ss"] - lead, s["dur"] + lead + 3))
        x = x[int(lead * SR):int((lead + s["dur"]) * SR)]
        gain = min(db(MOST), db(PEAK) / (float(np.abs(x).max()) + 1e-9))
        extra = 0 if s["tool_sound"] is True else s["tool_sound"]
        i = int(s["start"] * SR)
        x = edges(x * gain * db(extra))[:len(track) - i]
        track[i:i + len(x)] += x
        print(f"  tool sound at {s['start']:.1f}s: {20 * np.log10(gain):+.0f} dB")
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(track, -1, 1) * 32767).astype(np.int16).tobytes())


if __name__ == "__main__":
    build(json.load(open(sys.argv[1])), sys.argv[2])
