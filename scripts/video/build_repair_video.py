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
  python3 -I scripts/video/build_repair_video.py noddy srt             # captions .srt again for exported videos

Every build also writes <video>.srt next to the .mp4 (the captions for YouTube Studio > Subtitles).

Job fields (besides folder, main, shorts, music):
  photo_zoom     "in" (default), "out" or "none": a very subtle centred zoom on every
                 photo slide, the same direction for the whole video
  zoom_amount    how far the zoom goes over one slide (default 0.04 = 4%)
  voiceover      narration audio file in the job folder; each shot's "vo" pieces are
                 cut from it and played from the start of that shot, with the music
                 ducked under the voice

Shot fields:
  photo / clip   file name or unique prefix in the job folder (e.g. "IMG_5922")
  montage        list of clip/photo shots played as quick hard cuts under this shot's
                 one caption (a "dur" on each photo piece, "t"/"speed" on each clip)
  split          before/after slide, the 0:00 hook of every video and Short:
                 {"before": ..., "after": ..., "before_crop": [x0, y0, x1, y1],
                 "after_crop": [...]}. Each picture is a photo name or "CLIP@seconds"
                 for a video frame; crops are fractions of that picture. Side by side
                 in the main video, stacked in a Short, labelled BEFORE and AFTER
                 ("labels" to change) with the thumbnail's badge style.
                 Takes caption, dur and zoom like a photo.
  caption        one sentence ("" or missing = no caption)
  dur            photo seconds (default: reading time, at least 3.5)
  zoom           photo: "none" keeps this one slide still; otherwise it follows the
                 job's "photo_zoom" (one direction per video, never mixed)
  ss, t          clip: source start and length in seconds (default whole clip)
  speed          clip speed-up; lowered automatically so the caption can be read
  rotate         clip or photo: 0, 90, 180 or 270 clockwise
  fit            true = show the whole frame over a blurred fill, false = crop to fill.
                 Default: crop to fill (centred) when the photo/clip already has the
                 frame's orientation, blurred fill only when it doesn't.
  focus          crop centre as a fraction: x for cover crops (default 0.5)
  focus_y        crop centre y fraction (default 0.5)
  zoom           clip: a number above 1 crops that much closer around focus/focus_y
  crop           photo: [x0, y0, x1, y1] fractions to zoom into first (e.g. one paint
                 bottle); then cropped to the frame as usual
  blur           list of [x0, y0, x1, y1] boxes (fractions of the output frame) to blur,
                 e.g. computer screens; check frames across the whole shot
  vo             list of [start, end] seconds in the job's voiceover file, played one
                 after another from the start of the shot (cut out stumbles by
                 splitting a line into pieces). The shot is lengthened to fit: photos
                 stay up longer; clips first lose their speed-up, then run on past
                 "t", then slow down (to 0.5x), and only then hold the last frame.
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
VO_LEAD, VO_TAIL = 0.35, 0.75   # silence before a shot's line, and after it before the cut
VO_PAD = (0.08, 0.15)           # kept around each voiceover piece
VO_GAP = 0.25                   # between pieces of one line


def run(cmd):
    r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write(r.stderr[-3000:])
        raise SystemExit(f"ffmpeg failed: {' '.join(cmd[:6])} ...")
    return r


def probe(path):
    out = run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries",
               "stream=width,height:stream_side_data=rotation:format=duration",
               "-of", "json", path]).stdout
    j = json.loads(out)
    s = j["streams"][0]
    w, h = s["width"], s["height"]
    # Phones store some clips sideways with a rotation flag; ffmpeg turns them
    # upright when decoding, so report the upright size (or the crop gets stretched).
    rot = next((abs(int(d.get("rotation", 0))) for d in s.get("side_data_list", [])), 0)
    if rot % 180 == 90:
        w, h = h, w
    return w, h, float(j["format"]["duration"])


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


def vo_length(shot):
    pieces = shot.get("vo", [])
    if not pieces:
        return 0.0
    return sum(e - s + sum(VO_PAD) for s, e in pieces) + VO_GAP * (len(pieces) - 1)


def vo_need(shot):
    n = vo_length(shot)
    return VO_LEAD + n + VO_TAIL if n else 0.0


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

def photo_comp(src, out, W, H, fit=None, focus=0.5, focus_y=0.5, rotate=0, crop=None):
    """Photo cropped to fill (centred) when its orientation matches the frame,
    otherwise shown whole over a blurred, darkened copy. `fit` forces either.
    `crop` [x0, y0, x1, y1] (fractions, after rotating) zooms into part of it first."""
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    if rotate:
        im = im.rotate(-rotate, expand=True)  # clockwise, like clips
    if crop:
        x0, y0, x1, y1 = crop
        im = im.crop((round(x0 * im.width), round(y0 * im.height),
                      round(x1 * im.width), round(y1 * im.height)))
    if fit is None:
        fit = (im.width >= im.height) != (W >= H)
    im.thumbnail((W * 2, H * 2))
    bg = ImageOps.fit(im, (W, H), centering=(focus, focus_y))
    if not fit:
        bg.save(out, quality=95)
        return
    bg = bg.resize((W // 8, H // 8)).filter(ImageFilter.GaussianBlur(4)).resize((W, H))
    bg = Image.eval(bg, lambda v: int(v * 0.45))
    fg = ImageOps.contain(im, (W, H))
    bg.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
    bg.save(out, quality=95)


def split_picture(folder, name, crop, tmp):
    if "@" in name:
        clip, t = name.rsplit("@", 1)
        frame = os.path.join(tmp, f"frame-{clip}-{t}.png")
        run([FFMPEG, "-nostdin", "-v", "error", "-y", "-ss", t, "-i", find(folder, clip),
             "-frames:v", "1", frame])
        im = Image.open(frame).convert("RGB")
    else:
        im = ImageOps.exif_transpose(Image.open(find(folder, name))).convert("RGB")
    if crop:
        x0, y0, x1, y1 = crop
        im = im.crop((round(x0 * im.width), round(y0 * im.height),
                      round(x1 * im.width), round(y1 * im.height)))
    return im


BADGE_FONT = os.path.join(REPO, "scripts", "fonts", "Bangers-Regular.ttf")
INK, YELLOW = (22, 20, 38), (255, 217, 26)


def split_badge(canvas, text, x, top, pw, after, k):
    """The thumbnail's state badge (make-youtube-thumbnail.py): Bangers on a dark
    box with a white border (before, left) or yellow with a dark border (after,
    right), a hard drop shadow and a slight tilt."""
    s = 1.5 * k  # thumbnail sizes are for a 1280-wide canvas; 1920 wide = 1.5x
    font = ImageFont.truetype(BADGE_FONT, round(58 * s))
    l, t, r, b = ImageDraw.Draw(Image.new("L", (8, 8))).textbbox((0, 0), text, font=font)
    pad_x, pad_y, border = round(20 * s), round(11 * s), round(4 * s)
    w, h = r - l + 2 * (pad_x + border), b - t + 2 * (pad_y + border)
    m, sx, sy = round(8 * s), round(9 * s), round(12 * s)
    fill, ink, edge = (YELLOW, INK, INK) if after else (INK, (255, 255, 255), (255, 255, 255))
    layer = Image.new("RGBA", (w + sx + 2 * m, h + sy + 2 * m), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rectangle((m + sx, m + sy, m + sx + w - 1, m + sy + h - 1), fill=INK + (255,))
    d.rectangle((m, m, m + w - 1, m + h - 1), fill=fill + (255,), outline=edge + (255,), width=border)
    d.text((m + pad_x + border - l, m + pad_y + border - t), text, font=font, fill=ink)
    layer = layer.rotate(-3 if after else 3, expand=True, resample=Image.BICUBIC)
    edge_x = round(30 * s)
    bx = x + pw - edge_x - layer.width + m if after else x + edge_x - m
    canvas.alpha_composite(layer, (bx, max(0, top - m)))


def split_comp(folder, spec, out, W, H, vertical, tmp):
    """Before/after slide: two pictures side by side (stacked in a Short), each
    cropped to fill its half, with a BEFORE / AFTER badge."""
    k = W / (1080 if vertical else 1920)
    line = max(4, round(8 * k))
    pw, ph = (W, (H - line) // 2) if vertical else ((W - line) // 2, H)
    S = Image.new("RGB", (W, H), "white")
    labels = spec.get("labels", ["BEFORE", "AFTER"])
    for n, key in enumerate(("before", "after")):
        im = split_picture(folder, spec[key], spec.get(f"{key}_crop"), tmp)
        im = ImageOps.fit(im, (pw, ph), Image.LANCZOS)
        x, y = (0, n * (ph + line)) if vertical else (n * (pw + line), 0)
        S.paste(im, (x, y))
    S = S.convert("RGBA")
    for n in range(2):
        x, y = (0, n * (ph + line)) if vertical else (n * (pw + line), 0)
        # Top badge of a Short sits below the Shorts header.
        top = y + round((300 if vertical and n == 0 else 50) * k)
        split_badge(S, labels[n].upper(), x, top, pw, after=n == 1, k=k * (1.3 if vertical else 1))
    S.convert("RGB").save(out, quality=95)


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
        z = shot.get("zoom")
        s = max(W / w, H / h) * (z if isinstance(z, (int, float)) and z > 1 else 1)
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
    tag = f"{i:03d}" if isinstance(i, int) else i
    out = os.path.join(tmp, f"s{tag}.mp4")
    inputs, chain = [], ""
    if "montage" in shot:
        # Quick hard cuts under one caption: each piece is a clip or photo shot
        # of its own (no caption), joined, then captioned as one shot.
        parts, D = [], 0.0
        for k, sub in enumerate(shot["montage"]):
            path, d, _ = render_shot(job, {**sub, "caption": "", "piece": True}, f"{tag}m{k:02d}",
                                     W, H, vertical, tmp, crf, preset)
            parts.append(path)
            D += d
        if cap and D < read_time(cap) - 0.05:
            print(f"  warning: shot {i}: caption needs {read_time(cap):.1f}s, montage is {D:.1f}s")
        lst = os.path.join(tmp, f"m{tag}.txt")
        with open(lst, "w") as f:
            f.writelines(f"file '{p}'\n" for p in parts)
        joined = os.path.join(tmp, f"m{tag}.mp4")
        run([FFMPEG, "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
             "-c", "copy", joined])
        inputs += ["-i", joined]
        chain = "[0:v]setsar=1,format=yuv420p[v0]"
        info = {"src": f"montage of {len(parts)}: " + ", ".join(
            str(m.get("clip", m.get("photo")))[:8] for m in shot["montage"])}
    elif "photo" in shot or "split" in shot:
        D = max(shot.get("dur", 0), read_time(cap), 3.5, vo_need(shot))
        if shot.get("piece"):
            D = shot.get("dur", 1.5)  # a photo inside a montage: as long as asked
        comp = os.path.join(tmp, f"p{tag}.jpg")
        direction = job.get("photo_zoom", "in")
        if direction not in ("in", "out", "none"):
            raise SystemExit(f'photo_zoom must be "in", "out" or "none", not {direction!r}')
        zoom = shot.get("zoom", direction)
        if zoom not in ("none", direction):
            raise SystemExit(f"shot {i}: zoom {zoom!r} differs from the video's photo_zoom "
                             f"{direction!r}; keep one direction per video")
        if "split" in shot:
            split_comp(folder, shot["split"], comp, W, H, vertical, tmp)
            src = shot["split"]["before"] + " | " + shot["split"]["after"]
        else:
            src = find(folder, shot["photo"])
            photo_comp(src, comp, W, H, fit=shot.get("fit"),
                       focus=shot.get("focus", 0.5), focus_y=shot.get("focus_y", 0.5),
                       rotate=shot.get("rotate", 0), crop=shot.get("crop"))
        if zoom == "none":
            inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{D:.3f}", "-i", comp]
        else:
            # Rendered frame by frame with sub-pixel sampling so a slow zoom doesn't judder.
            raw = os.path.join(tmp, f"z{tag}.mp4")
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
        need = max(read_time(cap), vo_need(shot))
        if need and t / speed < need:
            speed = max(1, t / need)
        if t / speed < need and vo_need(shot):
            t = min(full - ss, need)            # run on past the planned section
            speed = max(0.5, min(1, t / need))  # then slow down
        D = t / speed
        hold = ""
        if D < need - 0.01 and vo_need(shot):
            hold = f",tpad=stop_mode=clone:stop_duration={need - D:.3f}"
            D = need
        inputs += ["-ss", f"{ss:.3f}", "-t", f"{t:.3f}", "-i", src]
        chain = (f"[0:v]setpts=(PTS-STARTPTS)/{speed:.4f},fps={FPS}{hold},"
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
        png = os.path.join(tmp, f"c{tag}.png")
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
    if shot.get("vo"):
        info["vo"] = shot["vo"]
    return out, D, info


# ---------- music ----------

BGM_DIR = os.path.expanduser("~/Downloads/toy repair/bgm")  # the owner's music library

def bgm_pick(job, job_path, key, length):
    picks = job.setdefault("bgm", {})
    p = picks.get(key)
    track = os.path.expanduser(job["music"]) if job.get("music") else None
    if track and not os.path.isabs(track):
        # A bare file name: the job folder first, then the shared bgm folder.
        folder = os.path.expanduser(job["folder"])
        track = os.path.join(BGM_DIR, track) if not os.path.exists(os.path.join(folder, track)) \
            and os.path.exists(os.path.join(BGM_DIR, track)) else find(folder, track)
    if track and (not p or p["track"] != track or p["length"] < length) \
            and probe_duration(track) < length + 15:
        # Track shorter than the video: loop it from the top with crossfades.
        p = picks[key] = {"track": track, "start": 0, "length": length, "loop": True}
        with open(job_path, "w") as f:
            json.dump(job, f, indent=2, ensure_ascii=False)
            f.write("\n")
        return p
    if p and track and p["track"] != track:
        p = None
    if not p or p["length"] < length:
        cmd = [sys.executable, "-I", os.path.join(REPO, "scripts", "pick-bgm-segment.py"),
               "--length", f"{length:.1f}"]
        if p:
            cmd += ["--seed", str(p["seed"])]
        if track:
            cmd += ["--track", track]
        p = json.loads(run(cmd).stdout)
        picks[key] = p
        with open(job_path, "w") as f:
            json.dump(job, f, indent=2, ensure_ascii=False)
            f.write("\n")
    return p


def probe_duration(path):
    return float(run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                      "-of", "csv=p=0", path]).stdout)


LOOP_XFADE = 3.0


def looped_track(track, length, tmp):
    """The track repeated with LOOP_XFADE-second crossfades until it covers length."""
    d = probe_duration(track)
    n = max(1, math.ceil((length - LOOP_XFADE) / (d - LOOP_XFADE)))
    out = os.path.join(tmp, "music-loop.wav")
    if n == 1:
        run([FFMPEG, "-nostdin", "-v", "error", "-y", "-i", track, out])
        return out
    graph, last = "", "[0:a]"
    for k in range(1, n):
        graph += f"{last}[{k}:a]acrossfade=d={LOOP_XFADE}:c1=tri:c2=tri[x{k}];"
        last = f"[x{k}]"
    run([FFMPEG, "-nostdin", "-v", "error", "-y", *sum([["-i", track] for _ in range(n)], []),
         "-filter_complex", graph.rstrip(";"), "-map", last, out])
    return out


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
    music = looped_track(p["track"], total + 5, tmp) if p.get("loop") else p["track"]
    fades = f"afade=t=in:st=0:d=1.5,afade=t=out:st={total - 3.5:.2f}:d=3.5"
    vo_in = []
    if job.get("voiceover") and any("vo" in s for s in index):
        vo_in = ["-i", voice_track(job, index, total, tmp)]
        # Voice levelled to the target loudness; music sits lower and ducks under it.
        graph = (f"[2:a]highpass=f=90,acompressor=threshold=-24dB:ratio=3:attack=8:release=200,"
                 f"loudnorm=I={lufs}:TP=-2:LRA=7,asplit=2[vo][key];"
                 f"[1:a]{fades},loudnorm=I={lufs - 5}:TP=-2:LRA=11[mus];"
                 f"[mus][key]sidechaincompress=threshold=0.015:ratio=6:attack=20:release=700[bed];"
                 f"[bed][vo]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.89[a]")
    else:
        graph = f"[1:a]{fades},loudnorm=I={lufs}:TP=-1.5:LRA=11,alimiter=limit=0.89[a]"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    run([FFMPEG, "-nostdin", "-v", "error", "-y", "-i", silent,
         "-ss", str(p["start"]), "-t", f"{total:.2f}", "-i", music, *vo_in,
         "-filter_complex", graph, "-map", "0:v", "-map", "[a]",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-t", f"{total:.2f}", "-movflags", "+faststart", out])
    with open(os.path.splitext(out)[0] + ".index.json", "w") as f:
        json.dump({"length": round(total, 2), "bgm": p, "shots": index}, f, indent=2, ensure_ascii=False)
    write_srt(out, index)
    print(f"-> {out} ({total:.1f}s)")


def srt_time(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def write_srt(video, index):
    """Caption file for YouTube Studio (Subtitles): the burned-in captions with their
    shot times; a caption that runs over several shots in a row is one entry."""
    cues = []
    for s in index:
        cap = s.get("caption", "")
        if not cap:
            continue
        if cues and cues[-1][2] == cap and abs(cues[-1][1] - s["start"]) < 0.05:
            cues[-1][1] = s["end"]
        else:
            cues.append([s["start"], s["end"], cap])
    out = os.path.splitext(video)[0] + ".srt"
    with open(out, "w", encoding="utf-8") as f:
        for n, (a, b, cap) in enumerate(cues, 1):
            f.write(f"{n}\n{srt_time(a)} --> {srt_time(b)}\n{cap}\n\n")
    print(f"-> {out} ({len(cues)} captions)")


def voice_track(job, index, total, tmp):
    """One mono WAV the length of the video, each shot's voiceover pieces placed
    VO_LEAD after the shot starts."""
    import wave
    import numpy as np
    sr = 48000
    raw = os.path.join(tmp, "vo-src.wav")
    run([FFMPEG, "-nostdin", "-v", "error", "-y", "-i",
         find(os.path.expanduser(job["folder"]), job["voiceover"]),
         "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", raw])
    with wave.open(raw) as w:
        src = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
    track = np.zeros(int((total + 1) * sr), dtype=np.float32)
    ramp = int(0.015 * sr)
    for s in index:
        at = s["start"] + VO_LEAD
        for a, b in s.get("vo", []):
            piece = src[int((a - VO_PAD[0]) * sr):int((b + VO_PAD[1]) * sr)].copy()
            piece[:ramp] *= np.linspace(0, 1, ramp)
            piece[-ramp:] *= np.linspace(1, 0, ramp)
            i = int(at * sr)
            track[i:i + len(piece)] += piece[:len(track) - i]
            at += len(piece) / sr + VO_GAP
    out = os.path.join(tmp, "vo.wav")
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(np.clip(track, -32768, 32767).astype(np.int16).tobytes())
    return out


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
    ap.add_argument("what", choices=["main", "shorts", "sheet", "srt"])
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
    elif a.what == "srt":
        # Captions file again from an exported video's index (new builds write it themselves).
        vids = [os.path.join(exp, f"{name}-main-final.mp4")] + [
            os.path.join(exp, "shorts", f"{name}-short-{n}-{sh['slug']}.mp4")
            for n, sh in enumerate(job.get("shorts", []), 1)]
        for v in vids:
            ix = os.path.splitext(v)[0] + ".index.json"
            if os.path.exists(ix):
                write_srt(v, json.load(open(ix))["shots"])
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
