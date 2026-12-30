#!/usr/bin/env python3
"""Time difference between two recordings of the same song (e.g. a singing toy filmed twice).

Run without -I (it needs numpy):
  python3 scripts/video/song_offset.py "first.mp4" "second.mp4"

It compares several places in the song. When the difference is the same everywhere, the clips can be
joined in the middle of the song: a moment at T in the first clip is at T + difference in the second,
so set the second clip's "ss" to that. When the difference drifts, they play at different speeds;
don't join them.
"""
import os
import subprocess
import sys

import numpy as np

RATE = 8000


def sound(path):
    r = subprocess.run([os.path.expanduser("~/.local/bin/ffmpeg"), "-nostdin", "-v", "error", "-i", path,
                        "-vn", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"], capture_output=True)
    if r.returncode or not r.stdout:
        raise SystemExit(f"no sound could be read from {path}")
    return np.frombuffer(r.stdout, np.int16).astype(float)


def find(piece, other):
    """Best position of a piece in the other recording (seconds), and how well it matches (0 to 1)."""
    piece = piece - piece.mean()
    n = 1 << (len(other) + len(piece)).bit_length()
    c = np.fft.irfft(np.fft.rfft(other, n) * np.conj(np.fft.rfft(piece, n)), n)[:len(other) - len(piece)]
    total = np.cumsum(np.r_[0, other * other])
    size = np.sqrt((total[len(piece):][:len(c)] - total[:len(c)]) * (piece * piece).sum())
    score = c / (size + 1)
    k = int(score.argmax())
    return k / RATE, float(score[k])


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    a, b = sound(sys.argv[1]), sound(sys.argv[2])
    part = 6
    if min(len(a), len(b)) < part * 3 * RATE:
        raise SystemExit("both recordings must be at least 18 seconds long")
    good = []
    for t in np.linspace(0.1, 0.85, 7) * len(a) / RATE:
        piece = a[int(t * RATE):int((t + part) * RATE)]
        if len(piece) < part * RATE:
            continue
        at, score = find(piece, b)
        print(f"{t:6.1f}s in the first = {at:7.2f}s in the second   difference {at - t:+.3f}s   match {score:.2f}")
        if score >= 0.4:
            good.append(at - t)
    if len(good) < 3:
        print("Not enough clear matches: probably not the same song, or too noisy.")
    elif max(good) - min(good) > 0.05:
        print("The difference changes: don't join these two.")
    else:
        print(f"Same speed. Difference: {np.median(good):+.3f}s")


if __name__ == "__main__":
    main()
