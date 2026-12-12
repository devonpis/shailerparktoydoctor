#!/usr/bin/env python3
"""Build a repair video (main 16:9 and vertical Shorts) from a job file.

The job file (scripts/video/jobs/<name>.json) lists the shots; this script
only renders. Raw clips stay in the job's folder (usually Downloads), and
renders go to <folder>/export/. Nothing here is copied into the job folder,
so the folder can be deleted once the videos are uploaded.

Usage:
  python3 -I scripts/video/build_repair_video.py noddy main            # 960x540 preview
  python3 -I scripts/video/build_repair_video.py noddy main --final    # 1920x1080
  python3 -I scripts/video/build_repair_video.py noddy shorts          # all Shorts (1080x1920)
  python3 -I scripts/video/build_repair_video.py noddy shorts --only 1
  python3 -I scripts/video/build_repair_video.py noddy sheet main      # one frame per shot

Job fields (besides folder, main, shorts, music):
  photo_zoom     "in" (default), "out" or "none": a very subtle centred zoom on every
                 photo slide, the same direction for the whole video
  zoom_amount    how far the zoom goes over one slide (default 0.04 = 4%)

Shot fields:
  photo / clip   file name or unique prefix in the job folder (e.g. "IMG_5922")
  caption        one sentence ("" or missing = no caption)
  dur            photo seconds (default: reading time, at least 3.5)
  zoom           photo: "none" keeps this one slide still; otherwise it follows the
                 job's "photo_zoom" (one direction per video, never mixed)
  ss, t          clip: source start and length in seconds (default whole clip)
  speed          clip speed-up; lowered automatically so the caption can be read
  rotate         clip: 0, 90, 180 or 270 clockwise
  fit            true = show the whole frame over a blurred fill, false = crop to fill.
                 Default: crop to fill (centred) when the photo/clip already has the
                 frame's orientation, blurred fill only when it doesn't.
  focus          crop centre as a fraction: x for cover crops (default 0.5)
  focus_y        crop centre y fraction (default 0.5)
  blur           list of [x0, y0, x1, y1] boxes (fractions of the output frame) to blur,
                 e.g. computer screens; check frames across the whole shot
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
FFMPEG = os.path.expanduser("~/.local/bin/ffmpeg")
FFPROBE = os.path.expanduser("~/.local/bin/ffprobe")
FONT = "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf"
FPS = 30
FADE = 0.35
READ_CPS = 16


def run(cmd):
    r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stderr[-3000:])
        raise SystemExit(f"ffmpeg failed: {' '.join(cmd[:6])} ...")
    return r


def probe(path):
    out = run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
               "stream=width,height:format=duration", "-of", "json", path]).stdout
    j = json.loads(out)
    s = j["streams"][0]
    return s["width"], s["height"], float(j["format"]["duration"])


def find(folder, name):
    if name.startswith(("~", "/")):  # a file from another job folder
        path = os.path.expanduser(name)
        if not os.path.exists(path):
            raise SystemExit(f"missing: {path}")
        return path
    if os.path.exists(os.path.join(folder, name)):
        return os.path.join(folder, name)
    hits = [f for f in os.listdir(folder) if f.startswith(name)]
    if len(hits) != 1:
        raise SystemExit(f"'{name}' matches {len(hits)} files in {folder}")
    return os.path.join(folder, hits[0])


def read_time(caption):
    return len(caption) / READ_CPS + 1.0 if caption else 0.0


# ---------- captions ----------

def wrap(draw, text, font, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    if len(lines) > 2:
        raise SystemExit(f"caption too long for two lines: {text}")
    return lines


def caption_png(text, out, W, vertical):
    k = W / (1080 if vertical else 1920)
    size = round((66 if vertical else 46) * k)
    max_w = round((900 if vertical else 1500) * k)
    pad_x, pad_y, gap, radius = round(30 * k), round(18 * k), round(10 * k), round(20 * k)
    font = ImageFont.truetype(FONT, size)
    d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    lines = wrap(d, text, font, max_w)
    asc, desc = font.getmetrics()
    lh = asc + desc
    tw = max(d.textlength(l, font=font) for l in lines)
    bw, bh = int(tw + 2 * pad_x), int(len(lines) * lh + (len(lines) - 1) * gap + 2 * pad_y)
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=radius, fill=(0, 0, 0, 153))
    y = pad_y
    for l in lines:
        dr.text(((bw - dr.textlength(l, font=font)) / 2, y), l, font=font, fill="white")
        y += lh + gap
    im.save(out)
    return bw, bh


# ---------- photos ----------

def photo_comp(src, out, W, H, fit=None):
    """Photo cropped to fill (centred) when its orientation matches the frame,
    otherwise shown whole over a blurred, darkened copy. `fit` forces either."""
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    if fit is None:
        fit = (im.width >= im.height) != (W >= H)
    im.thumbnail((W * 2, H * 2))
    bg = ImageOps.fit(im, (W, H))
    if not fit:
        bg.save(out, quality=95)
        return
    bg = bg.resize((W // 8, H // 8)).filter(ImageFilter.GaussianBlur(4)).resize((W, H))
    bg = Image.eval(bg, lambda v: int(v * 0.45))
    fg = ImageOps.contain(im, (W, H))
    bg.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
    bg.save(out, quality=95)


def zoom_frames(comp, out, W, H, D, direction, amount):
    """Centred zoom on a W x H photo: scale 1 -> 1+amount ("in") or back ("out"),
    at a constant speed, written losslessly enough to re-encode later."""
    im = Image.open(comp).convert("RGB")
    n = max(1, round(D * FPS))
    p = subprocess.Popen([FFMPEG, "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
                          "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for k in range(n):
        f = k / max(1, n - 1)
        z = 1 + amount * (f if direction == "in" else 1 - f)
        bw, bh = W / z, H / z
        x0, y0 = (W - bw) / 2, (H - bh) / 2
        p.stdin.write(im.transform((W, H), Image.EXTENT, (x0, y0, x0 + bw, y0 + bh),
                                   Image.BICUBIC).tobytes())
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg failed while writing zoom frames")


# ---------- shots ----------

def frame_filter(w, h, W, H, shot, vertical):
    """Filter chain turning one input frame into W x H."""
    rot = {0: "", 90: "transpose=1,", 180: "hflip,vflip,", 270: "transpose=2,"}[shot.get("rotate", 0)]
    if shot.get("rotate", 0) in (90, 270):
        w, h = h, w
    fx, fy = shot.get("focus", 0.5), shot.get("focus_y", 0.5)
    fit = shot.get("fit")
    if fit is None:
        # landscape clip in a vertical frame is cropped; portrait clip in a 16:9 frame is filled
        fit = (not vertical) and h > w
    if not fit:
        s = max(W / w, H / h)
        sw, sh = math.ceil(w * s / 2) * 2, math.ceil(h * s / 2) * 2
        x = min(max(0, round(sw * fx - W / 2)), sw - W)
        y = min(max(0, round(sh * fy - H / 2)), sh - H)
        return f"{rot}scale={sw}:{sh},crop={W}:{H}:{x}:{y},setsar=1"
    return (f"{rot}split[a][b];[a]scale={W//8}:{H//8}:force_original_aspect_ratio=increase,"
            f"crop={W//8}:{H//8},boxblur=4,scale={W}:{H},eq=brightness=-0.25[bg];"
            f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1")


def render_shot(job, shot, i, W, H, vertical, tmp, crf, preset):
    folder = os.path.expanduser(job["folder"])
    cap = shot.get("caption", "")
    out = os.path.join(tmp, f"s{i:03d}.mp4")
    inputs, chain = [], ""
    if "photo" in shot:
        src = find(folder, shot["photo"])
        D = max(shot.get("dur", 0), read_time(cap), 3.5)
        comp = os.path.join(tmp, f"p{i:03d}.jpg")
        direction = job.get("photo_zoom", "in")
        if direction not in ("in", "out", "none"):
            raise SystemExit(f'photo_zoom must be "in", "out" or "none", not {direction!r}')
        zoom = shot.get("zoom", direction)
        if zoom not in ("none", direction):
            raise SystemExit(f"shot {i}: zoom {zoom!r} differs from the video's photo_zoom "
                             f"{direction!r}; keep one direction per video")
        photo_comp(src, comp, W, H, fit=shot.get("fit"))
        if zoom == "none":
            inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{D:.3f}", "-i", comp]
        else:
            # Rendered frame by frame with sub-pixel sampling so a slow zoom doesn't judder.
            raw = os.path.join(tmp, f"z{i:03d}.mp4")
            zoom_frames(comp, raw, W, H, D, zoom, job.get("zoom_amount", 0.04))
            inputs += ["-i", raw]
        chain = f"[0:v]scale={W}:{H},setsar=1,format=yuv420p[v0]"
        info = {"src": os.path.basename(src)}
    else:
        src = find(folder, shot["clip"])
        w, h, full = probe(src)
        ss = shot.get("ss", 0)
        t = min(shot.get("t", full - ss), full - ss)
        speed = shot.get("speed", 1)
        need = read_time(cap)
        if need and t / speed < need:
            speed = max(1, t / need)
        D = t / speed
        inputs += ["-ss", f"{ss:.3f}", "-t", f"{t:.3f}", "-i", src]
        chain = (f"[0:v]setpts=(PTS-STARTPTS)/{speed:.4f},fps={FPS},"
                 f"{frame_filter(w, h, W, H, shot, vertical)},format=yuv420p[v0]")
        info = {"src": os.path.basename(src), "ss": ss, "t": round(t, 2), "speed": round(speed, 2)}
    last = "[v0]"
    # Privacy blur: boxes as [x0, y0, x1, y1] fractions of the output frame
    # (computer screens, labels, anything personal). Static for the whole shot,
    # so make each box cover everywhere the thing moves to.
    for n, (x0, y0, x1, y1) in enumerate(shot.get("blur", [])):
        bx, by = round(x0 * W / 2) * 2, round(y0 * H / 2) * 2
        bw, bh = round((x1 - x0) * W / 2) * 2, round((y1 - y0) * H / 2) * 2
        r = max(8, min(bw, bh) // 6)
        chain += (f";{last}split[bb{n}][bs{n}];[bs{n}]crop={bw}:{bh}:{bx}:{by},"
                  f"boxblur={r}:3[bz{n}];[bb{n}][bz{n}]overlay={bx}:{by}[vb{n}]")
        last = f"[vb{n}]"
    if cap:
        png = os.path.join(tmp, f"c{i:03d}.png")
        bw, bh = caption_png(cap, png, W, vertical)
        y = round(1400 * H / 1920 - bh / 2) if vertical else H - bh - round(60 * H / 1080)
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{D:.3f}", "-i", png]
        ci = 1  # caption input index (input 0 is the photo/clip)
        chain += (f";[{ci}:v]format=rgba,fade=t=in:st=0:d={FADE}:alpha=1,"
                  f"fade=t=out:st={max(0, D - FADE):.3f}:d={FADE}:alpha=1[c];"
                  f"{last}[c]overlay=(W-w)/2:{y}:format=auto,format=yuv420p[v1]")
        last = "[v1]"
    run([FFMPEG, "-nostdin", "-v", "error", "-y", *inputs, "-filter_complex", chain,
         "-map", last, "-an", "-t", f"{D:.3f}", "-r", str(FPS),
         "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p", out])
    info.update({"caption": cap, "dur": round(D, 2)})
    return out, D, info


# ---------- music ----------

def bgm_pick(job, job_path, key, length):
    picks = job.setdefault("bgm", {})
    p = picks.get(key)
    if not p or p["length"] < length:
        cmd = [sys.executable, "-I", os.path.join(REPO, "scripts", "pick-bgm-segment.py"),
               "--length", f"{length:.1f}"]
        if p:
            cmd += ["--seed", str(p["seed"])]
        if job.get("music"):
            cmd += ["--track", os.path.expanduser(job["music"])]
        p = json.loads(run(cmd).stdout)
        picks[key] = p
        with open(job_path, "w") as f:
            json.dump(job, f, indent=2, ensure_ascii=False)
            f.write("\n")
    return p


def build(job, job_path, key, shots, W, H, vertical, out, final, lufs):
    tmp = tempfile.mkdtemp(prefix="repairvid-")
    crf, preset = (18, "medium") if final else (23, "veryfast")
    parts, index, t0 = [], [], 0.0
    for i, shot in enumerate(shots):
        path, D, info = render_shot(job, shot, i, W, H, vertical, tmp, crf, preset)
        parts.append(path)
        index.append({"shot": i, "start": round(t0, 2), "end": round(t0 + D, 2), **info})
        t0 += D
        print(f"  {i:3d} {index[-1]['start']:7.2f}s  {info['src'][:40]:40s} {info['caption'][:50]}")
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{p}'\n" for p in parts)
    silent = os.path.join(tmp, "silent.mp4")
    run([FFMPEG, "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
    total = t0
    p = bgm_pick(job, job_path, key, total + 5)
    af = (f"afade=t=in:st=0:d=1.5,afade=t=out:st={total - 3.5:.2f}:d=3.5,"
          f"loudnorm=I={lufs}:TP=-1.5:LRA=11,alimiter=limit=0.89")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    run([FFMPEG, "-nostdin", "-v", "error", "-y", "-i", silent,
         "-ss", str(p["start"]), "-t", f"{total:.2f}", "-i", p["track"],
         "-filter_complex", f"[1:a]{af}[a]", "-map", "0:v", "-map", "[a]",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-t", f"{total:.2f}", "-movflags", "+faststart", out])
    with open(os.path.splitext(out)[0] + ".index.json", "w") as f:
        json.dump({"length": round(total, 2), "bgm": p, "shots": index}, f, indent=2, ensure_ascii=False)
    print(f"-> {out} ({total:.1f}s)")


def sheet(video, out):
    idx = json.load(open(os.path.splitext(video)[0] + ".index.json"))
    tmp = tempfile.mkdtemp(prefix="sheet-")
    frames = []
    for s in idx["shots"]:
        f = os.path.join(tmp, f"{s['shot']:03d}.jpg")
        run([FFMPEG, "-nostdin", "-v", "error", "-y", "-ss", f"{(s['start'] + s['end']) / 2:.2f}",
             "-i", video, "-frames:v", "1", "-vf", "scale=360:-2", f])
        frames.append((s, f))
    ims = [Image.open(f) for _, f in frames]
    w, h = ims[0].size
    cols = 6 if w > h else 8
    rows = math.ceil(len(ims) / cols)
    S = Image.new("RGB", (cols * w, rows * (h + 18)), "white")
    d = ImageDraw.Draw(S)
    for n, ((s, _), im) in enumerate(zip(frames, ims)):
        x, y = (n % cols) * w, (n // cols) * (h + 18)
        S.paste(im, (x, y + 18))
        d.text((x + 3, y + 3), f"{s['shot']} @{s['start']:.0f}s {s['src'][:28]}", fill="black")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    S.save(out, quality=80)
    print(f"-> {out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("job")
    ap.add_argument("what", choices=["main", "shorts", "sheet"])
    ap.add_argument("which", nargs="?", help="for sheet: main or short number")
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--only", type=int, help="Short number to build")
    a = ap.parse_args()
    job_path = os.path.join(HERE, "jobs", f"{a.job}.json")
    job = json.load(open(job_path))
    exp = os.path.join(os.path.expanduser(job["folder"]), "export")
    name = job["name"]
    if a.what == "main":
        W, H = (1920, 1080) if a.final else (960, 540)
        out = os.path.join(exp, f"{name}-main-{'final' if a.final else 'preview'}.mp4")
        build(job, job_path, "main", job["main"], W, H, False, out, a.final, -16)
    elif a.what == "shorts":
        for n, sh in enumerate(job["shorts"], 1):
            if a.only and a.only != n:
                continue
            out = os.path.join(exp, "shorts", f"{name}-short-{n}-{sh['slug']}.mp4")
            build(job, job_path, f"short-{n}", sh["shots"], 1080, 1920, True, out, True, -14)
    else:
        if a.which in (None, "main"):
            v = os.path.join(exp, f"{name}-main-preview.mp4")
            if not os.path.exists(v):
                v = os.path.join(exp, f"{name}-main-final.mp4")
            sheet(v, os.path.join(exp, "sheets", "main-shots.jpg"))
        else:
            n = int(a.which)
            sh = job["shorts"][n - 1]
            v = os.path.join(exp, "shorts", f"{name}-short-{n}-{sh['slug']}.mp4")
            sheet(v, os.path.join(exp, "sheets", f"short-{n}-shots.jpg"))


if __name__ == "__main__":
    main()
