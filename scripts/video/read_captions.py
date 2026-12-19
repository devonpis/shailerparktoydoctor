#!/usr/bin/env python3
"""Make an .srt from a finished video's burned-in captions (for videos built without
a job file, or whose export is gone; new builds write their own .srt).

Reads the caption band (bottom quarter of the frame) with macOS Vision: a fast pass at
5 fps finds when each caption is on screen, then an accurate pass reads each caption
once. With --job, each caption's text is replaced by the closest caption in that job's
main video, so the wording is exact.

Usage:
  python3 -I scripts/video/read_captions.py VIDEO.mp4 [--job noddy] [--out VIDEO.srt]

Check the result: OCR can misread punctuation (e.g. "..." as ".."). Needs Xcode's swift.
"""
import argparse, difflib, json, os, re, shutil, subprocess, tempfile
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
FFMPEG = os.path.expanduser("~/.local/bin/ffmpeg")
FPS = 5


def ocr_tool():
    exe = os.path.join(tempfile.gettempdir(), "toydoctor-caption-ocr")
    src = os.path.join(HERE, "ocr.swift")
    if not os.path.exists(exe) or os.path.getmtime(exe) < os.path.getmtime(src):
        subprocess.run(["swiftc", "-O", src, "-o", exe], check=True)
    return exe


def ocr(exe, folder, fast):
    r = subprocess.run([exe, folder] + (["fast"] if fast else []), capture_output=True, check=True)
    return json.loads(r.stdout)


def caption_lines(obs):
    # Caption lines are centred and one text size; anything else is background text.
    keep = [o for o in obs if abs(o[2] - 0.5) < 0.06 and 0.11 < o[5] < 0.24]
    return " ".join(o[0] for o in sorted(keep, key=lambda o: -o[3]))


def norm(t):
    return re.sub(r"[^a-z0-9]+", "", t.lower())


def srt_time(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def read(video):
    exe = ocr_tool()
    work = tempfile.mkdtemp(prefix="captions-")
    try:
        subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-i", video, "-vf",
                        f"fps={FPS},crop=iw:ih*0.25:0:ih*0.75", f"{work}/%06d.png"], check=True)
        fast = ocr(exe, work, True)
        frames = sorted(fast)
        texts = [caption_lines(fast[f]) for f in frames]
        segs = []
        for i, t in enumerate(texts):
            n = norm(t)
            if len(n) < 4:
                continue
            if segs and i - segs[-1][1] <= 2 and \
                    difflib.SequenceMatcher(None, norm(texts[segs[-1][1]]), n).ratio() > 0.75:
                segs[-1][1] = i
                continue
            segs.append([i, i])
        segs = [s for s in segs if s[1] - s[0] >= 2]  # on screen at least ~0.6 s
        pick = os.path.join(work, "pick")
        os.makedirs(pick)
        for k, (a, b) in enumerate(segs):
            shutil.copy(os.path.join(work, frames[(a + b) // 2]), os.path.join(pick, f"{k:04d}.png"))
        acc = ocr(exe, pick, False)
        out = []
        for k, (a, b) in enumerate(segs):
            mode = Counter(texts[i] for i in range(a, b + 1) if norm(texts[i])).most_common(1)[0][0]
            t = caption_lines(acc.get(f"{k:04d}.png", []))
            if len(norm(t)) < 0.9 * len(norm(mode)):  # the accurate pass missed a line
                t = mode
            t = re.sub(r"^[-–•]\s*", "", re.sub(r"\s+[-–]\s+(?=[a-z])", " ", t)).strip()
            out.append({"start": a / FPS, "end": (b + 1) / FPS, "text": t})
        return out
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("video")
    ap.add_argument("--job", help="job name in scripts/video/jobs/ whose main captions to use")
    ap.add_argument("--out", help="default: the video's name with .srt")
    a = ap.parse_args()
    segs = read(a.video)
    if a.job:
        job = json.load(open(os.path.join(HERE, "jobs", f"{a.job}.json")))
        caps = [s["caption"] for s in job["main"] if s.get("caption")]
        for s in segs:
            s["text"] = max(caps, key=lambda c: difflib.SequenceMatcher(None, norm(s["text"]), norm(c)).ratio())
    cues = []
    for s in segs:  # one caption split by a brief misread becomes one cue again
        if cues and cues[-1]["text"] == s["text"] and s["start"] - cues[-1]["end"] < 1.0:
            cues[-1]["end"] = s["end"]
        else:
            cues.append(dict(s))
    out = a.out or os.path.splitext(a.video)[0] + ".srt"
    with open(out, "w", encoding="utf-8") as f:
        for n, c in enumerate(cues, 1):
            f.write(f"{n}\n{srt_time(c['start'])} --> {srt_time(c['end'])}\n{c['text']}\n\n")
    odd = [c["text"] for c in cues if not re.search(r'[.!?"…]$', c["text"])]
    print(f"-> {out} ({len(cues)} captions)")
    for t in odd:
        print(f"  check: {t}")


if __name__ == "__main__":
    main()
