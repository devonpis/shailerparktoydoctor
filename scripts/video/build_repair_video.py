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
  python3 -I scripts/video/build_repair_video.py noddy storyboard 1    # small picture of every shot, to review first
  python3 -I scripts/video/build_repair_video.py noddy sound           # only the sound again (new music), picture kept
  python3 -I scripts/video/build_repair_video.py noddy srt             # captions .srt again for exported videos

Every build also writes <video>.srt next to the .mp4 (the captions for YouTube Studio > Subtitles).

Job fields (besides folder, main, shorts):
  music_level    how loud the music is next to a voice-level video, in dB (default -2)
  music          track file name (job folder, or anywhere in the bgm folder). Leave it out
                 for a random track from bgm/cafe; the pick is saved in the job's "bgm",
                 so building again keeps the same music
  photo_zoom     "in" (default), "out" or "none": a very subtle centred zoom on every
                 photo slide, the same direction for the whole video
  zoom_amount    how far the zoom goes over one slide (default 0.08 = 8%); a photo shot
                 can set its own, e.g. a little more on the damage
  voiceover      narration audio file in the job folder; each shot's "vo" pieces are
                 cut from it and played from the start of that shot, with the music
                 ducked under the voice
  dissolve       seconds of soft cross-fade between shots (default 0 = straight cuts);
                 neighbouring shots overlap by this much


Shot fields:
  dissolve       cross-fade from the shot before into this one, in seconds (default: the job's
                 "dissolve"). For hard cuts while working and soft ones in the finished-toy scene
  fade_in, fade_out  seconds from black at the start, or to black at the end of the shot
  black          clip: seconds of black held after "fade_out" (1 before the finished-toy scene)
  glide          clip: [x0, y0, x1, y1]: a box around the toy at "ss" (fractions). Takes the shake out of a
                 hand-held move around a toy by following the toy itself (smooth_object.py); much steadier
                 than "stabilise". Crops in up to 25%. With "speed" below 1 (0.8) the move is slowed down smoothly.
                 Only when the toy stands still: when a hand turns it, the background seems to shake
  music_db       music louder or quieter in this shot than the job's "music_level", in dB
                 (e.g. 9 for the finished-toy scene); changes glide over 1.5 seconds
  tool_sound     clip: true = the clip's own clicks and snips with the room noise taken out and turned up, with
                 low music under it (tool_sounds.py); a number adds that many dB. Plays at normal speed.
                 Real sound only, never added effects. Not for shots where someone talks
  caption        one sentence ("" or missing = no caption)
  caption_y      Short: height of the caption's middle (default 0.73); only for a shot where
                 the usual place would hide the thing to look at
  big            list of large comic-style words over the shot, e.g. countdown numbers or "HAPPY\nNEW YEAR":
                 {"text": ..., "at": [start, end] seconds in the shot, "x", "y": centre (fractions of
                 the frame, default 0.5), "size": letter height in px on a 1080-wide Short
                 (1920-wide main video)}. Not written to the .srt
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
                 clip: the same, cut out first (e.g. to leave a person or a wall out)
  pan            photo: [[x0, y0, x1, y1], [x0, y0, x1, y1]]: a slow camera move from the first
                 part of the photo to the second (instead of the zoom)
  move           clip: the same slow camera move as "pan", on a moving picture: a push-in when the
                 second box is smaller, a glide when it is the same size. Replaces crop/focus/fit/level
  extend         clip with "move": [left, right, trim]: carry a plain wall and table on past the sides
                 of an upright clip, so a whole toy fits a landscape frame. left and right are how much
                 to add, trim is how much of each edge to replace (all fractions of the clip's width).
                 The added sides fade into shadow, like a soft spotlight on the toy.
                 The "move" boxes may then go below 0 and above 1 in x. Plain backgrounds only
  circle         photo: [cx, cy, rx, ry] fractions of the output frame: a red ring fades in
                 around the part to look at and moves with the zoom
  blur           list of [x0, y0, x1, y1] boxes (fractions of the output frame) to blur,
                 e.g. computer screens; check frames across the whole shot
  blur_left      clip: {"bottom": y, "edge": [[t, x], ...]} blurs the wall left of a moving toy:
                 everything from the left side of the frame to x at time t (fractions).
                 Better: blur_behind.py makes a copy of the clip where the blur follows the toy
  level          clip: degrees to turn it clockwise so a tilted table edge is horizontal
                 (minus = anticlockwise); zooms in just enough to hide the corners
  soft           [cx, cy, rx, ry] (fractions of the output frame): keep this oval sharp and
                 softly blur the rest, like a shallow camera focus
  grade          [gamma, contrast, saturation, cool]: gentle colour correction, e.g.
                 [1.12, 1.04, 0.95, 0.05] for a dim, yellow workshop clip (1, 1, 1, 0 = no change;
                 cool 0.05 takes out some yellow; an optional fifth number turns the colours by that
                 many degrees, to match the same toy between two cameras). Never use it to make a before/after look better
  hdr            clip: true = an iPhone HDR clip (ffprobe shows arib-std-b67): use the normal colours
                 the phone shows. Without this, reds go orange and the picture looks washed out.
                 It needs no "grade"
  stabilise      clip: true = take the hand shake out (crops in slightly)
  follow         clip: [x, y, zoom]: hold the part being worked on still on the screen while the hands
                 drift (follow_part.py). x, y = where it is at "ss" (steady_sections.py prints it),
                 zoom 1.25 to 1.6. Replaces crop/focus/zoom; don't combine it with "move"
  sound_t        with sound: keep only the first N seconds of it (e.g. someone speaks later)
  sound          clip: true = keep the clip's own sound (a talking toy), levelled, with the
                 music turned down to a quarter under it. The clip then plays at normal speed.
  duck           with sound: how far the music goes down under it, 0 to 1 (default: the job's
                 "duck", or 0.75 = down to a quarter; 1 = no music at all, e.g. when the toy sings)
  vo             list of [start, end] seconds in the job's voiceover file, played one
                 after another from the start of the shot (cut out stumbles by
                 splitting a line into pieces). The shot is lengthened to fit: photos
                 stay up longer; clips first lose their speed-up, then run on past
                 "t", then slow down (to 0.5x), and only then hold the last frame.
"""
import argparse
import atexit
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
FFMPEG = os.path.expanduser("~/.local/bin/ffmpeg")
FFPROBE = os.path.expanduser("~/.local/bin/ffprobe")
FONT = "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf"
FPS = 30
QUICK_FPS = 20  # storyboard and quick_preview.py, unless the job sets "quick_fps"
FADE = 0.35
READ_CPS = 16
VO_LEAD, VO_TAIL = 0.35, 0.75   # silence before a shot's line, and after it before the cut
VO_PAD = (0.08, 0.15)           # kept around each voiceover piece
VO_GAP = 0.25                   # between pieces of one line


def work_dir(prefix):
    """Temporary folder that is deleted when the build ends (they once filled 18 GB)."""
    path = tempfile.mkdtemp(prefix=prefix)
    atexit.register(shutil.rmtree, path, ignore_errors=True)
    return path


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
    if len(lines) == 2:  # even out the two lines instead of leaving one word on the second
        fits = [(" ".join(words[:k]), " ".join(words[k:])) for k in range(1, len(words))]
        fits = [f for f in fits if max(draw.textlength(l, font=font) for l in f) <= max_w]
        if fits:
            lines = list(min(fits, key=lambda f: abs(draw.textlength(f[0], font=font) - draw.textlength(f[1], font=font))))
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


def big_png(text, out, W, vertical, size):
    """Large yellow title letters with a dark outline and shadow, like the thumbnails."""
    k = W / (1080 if vertical else 1920)
    size = round(size * k)
    edge, drop, gap = max(2, round(size * 0.07)), round(size * 0.05), round(size * 0.12)
    font = ImageFont.truetype(BIG_FONT, size)
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    boxes = [(line, *d.textbbox((0, 0), line, font=font)) for line in text.split("\n")]
    bw = max(r - l for _, l, _, r, _ in boxes) + 2 * edge + drop
    bh = sum(b - t for _, _, t, _, b in boxes) + gap * (len(boxes) - 1) + 2 * edge + drop
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    for off, fill in ((drop, INK), (0, YELLOW)):
        y = edge + off
        for line, l, t, r, b in boxes:
            x = (bw - drop - (r - l)) / 2 + off
            dr.text((x - l, y - t), line, font=font, fill=fill, stroke_width=edge, stroke_fill=INK)
            y += b - t + gap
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


def split_picture(folder, name, crop, tmp, hdr=False):
    if "@" in name:
        clip, t = name.rsplit("@", 1)
        frame = os.path.join(tmp, f"frame-{clip}-{t}.png")
        src = find(folder, clip)
        if hdr:
            src, t = natural(src, float(t), 0.5, tmp, f"split-{clip}-{t}"), "0"
        run([FFMPEG, "-nostdin", "-v", "error", "-y", "-ss", t, "-i", src,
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
BIG_FONT = os.path.join(REPO, "scripts", "fonts", "LuckiestGuy-Regular.ttf")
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


def split_frames(folder, spec, out, W, H, D, direction, amount, vertical, tmp):
    """Before/after slide: two pictures side by side (stacked in a Short), each cropped to
    fill its half and zoomed inside it. The line and the BEFORE / AFTER badges stay still."""
    k = W / (1080 if vertical else 1920)
    line = max(4, round(8 * k))
    pw, ph = (W, (H - line) // 2) if vertical else ((W - line) // 2, H)
    base = Image.new("RGB", (W, H), "white")
    badges = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    labels = spec.get("labels", ["BEFORE", "AFTER"])
    big = 1 if direction == "none" else 1.2  # larger than the frame, so zooming in stays sharp
    pics = []
    for n, key in enumerate(("before", "after")):
        im = split_picture(folder, spec[key], spec.get(f"{key}_crop"), tmp, key in spec.get("hdr", []))
        im = ImageOps.fit(im, (round(pw * big), round(ph * big)), Image.LANCZOS)
        x, y = (0, n * (ph + line)) if vertical else (n * (pw + line), 0)
        pics.append((im, x, y))
        # Top badge of a Short sits below the Shorts header.
        top = y + round((300 if vertical and n == 0 else 50) * k)
        if spec.get("badge_y"):  # height of each badge in its own half
            top = round(((ph + line) * n if vertical else 0) + spec["badge_y"][n] * ph)
        split_badge(badges, labels[n].upper(), x, top, pw, after=n == 1, k=k * (1.3 if vertical else 1))
    n = max(1, round(D * FPS))
    p = subprocess.Popen([FFMPEG, "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
                          "-pix_fmt", "yuv444p", out], stdin=subprocess.PIPE)
    for i in range(n):
        u = 0 if direction == "none" else i / max(1, n - 1)
        z = 1 + amount * (1 - u if direction == "out" else u)
        for im, x, y in pics:
            bw, bh = im.width / z, im.height / z
            x0, y0 = (im.width - bw) / 2, (im.height - bh) / 2
            base.paste(im.transform((pw, ph), Image.EXTENT, (x0, y0, x0 + bw, y0 + bh), Image.BICUBIC), (x, y))
        frame = base.copy()
        frame.paste(badges, (0, 0), badges)
        p.stdin.write(frame.tobytes())
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg failed while writing before/after frames")


def zoom_frames(comp, out, W, H, D, direction, amount, circle=None):
    """Centred zoom on a W x H photo: scale 1 -> 1+amount ("in") or back ("out"),
    at a constant speed, written losslessly enough to re-encode later."""
    im = Image.open(comp).convert("RGB")  # may be larger than the frame, so zooming in stays sharp
    iw, ih = im.size
    n = max(1, round(D * FPS))
    ringed = None
    if circle:
        cx, cy, rx, ry = circle
        mask = Image.new("L", (iw, ih), 0)
        ImageDraw.Draw(mask).ellipse(((cx - rx) * iw, (cy - ry) * ih, (cx + rx) * iw, (cy + ry) * ih),
                                     outline=255, width=max(3, round(iw / 160)))
        ringed = Image.composite(Image.new("RGB", (iw, ih), (230, 30, 30)), im,
                                 mask.filter(ImageFilter.GaussianBlur(iw / 1600)))
    p = subprocess.Popen([FFMPEG, "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
                          "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for k in range(n):
        f = k / max(1, n - 1)
        z = 1 + amount * (f if direction == "in" else 1 - f)
        bw, bh = iw / z, ih / z
        x0, y0 = (iw - bw) / 2, (ih - bh) / 2
        pic = im
        if ringed:  # the ring fades in between 0.9 and 1.5 seconds
            a = min(1, max(0, (k / FPS - 0.9) / 0.6))
            pic = ringed if a == 1 else Image.blend(im, ringed, a) if a else im
        p.stdin.write(pic.transform((W, H), Image.EXTENT, (x0, y0, x0 + bw, y0 + bh),
                                   Image.BICUBIC).tobytes())
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg failed while writing zoom frames")


def pan_frames(src, out, W, H, D, start, end, rotate=0):
    """Slow camera move over a photo, from box `start` to box `end` (fractions [x0, y0, x1, y1]),
    easing in and out. Each box is trimmed to the frame's shape, so nothing is stretched."""
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    if rotate:
        im = im.rotate(-rotate, expand=True)

    def box(c):
        x0, y0, x1, y1 = c[0] * im.width, c[1] * im.height, c[2] * im.width, c[3] * im.height
        w = min(x1 - x0, (y1 - y0) * W / H)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        return cx - w / 2, cy - w * H / W / 2, cx + w / 2, cy + w * H / W / 2
    a, b = box(start), box(end)
    k = min(1, 2 * W / (a[2] - a[0]))
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    n = max(2, round(D * FPS))
    p = subprocess.Popen([FFMPEG, "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
                          "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for i in range(n):
        f = min(1, max(0, (i / (n - 1) - 0.08) / 0.8))  # rest briefly at both ends
        f = f * f * (3 - 2 * f)
        q = [(u + (v - u) * f) * k for u, v in zip(a, b)]
        p.stdin.write(im.transform((W, H), Image.EXTENT, q, Image.BICUBIC).tobytes())
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg failed while writing pan frames")


# ---------- shots ----------

def frame_filter(w, h, W, H, shot, vertical):
    """Filter chain turning one input frame into W x H."""
    rot = {0: "", 90: "transpose=1,", 180: "hflip,vflip,", 270: "transpose=2,"}[shot.get("rotate", 0)]
    if shot.get("rotate", 0) in (90, 270):
        w, h = h, w
    if "crop" in shot:
        x0, y0, x1, y1 = shot["crop"]
        cw, ch = round((x1 - x0) * w / 2) * 2, round((y1 - y0) * h / 2) * 2
        rot += f"crop={cw}:{ch}:{round(x0 * w)}:{round(y0 * h)},"
        w, h = cw, ch
    fx, fy = shot.get("focus", 0.5), shot.get("focus_y", 0.5)
    fit = shot.get("fit")
    if fit is None:
        # landscape clip in a vertical frame is cropped; portrait clip in a 16:9 frame is filled
        fit = (not vertical) and h > w
    turn = math.radians(shot.get("level", 0))
    if turn and not fit:
        # Cut out a slightly larger piece around the wanted view, then turn it about its middle.
        ca, sa = math.cos(turn), abs(math.sin(turn))
        pw, ph = math.ceil((W * ca + H * sa) / 2) * 2 + 4, math.ceil((H * ca + W * sa) / 2) * 2 + 4
        z = shot.get("zoom")
        s = max(pw / w, ph / h, max(W / w, H / h) * (z if isinstance(z, (int, float)) and z > 1 else 1))
        sw, sh = math.ceil(w * s / 2) * 2, math.ceil(h * s / 2) * 2
        x = min(max(0, round(sw * fx - pw / 2)), sw - pw)
        y = min(max(0, round(sh * fy - ph / 2)), sh - ph)
        return f"{rot}scale={sw}:{sh},crop={pw}:{ph}:{x}:{y},rotate={turn:.6f}:ow={W}:oh={H},setsar=1"
    if turn:
        # Whole clip: keep its full height, trim the sides a little, and fill the thin
        # corner wedges by mirroring the picture at its edge.
        p = math.ceil(h * abs(math.sin(turn)) / 2 / 2) * 2 + 4
        rot += (f"pad={w + 2 * p}:{h + 2 * p}:{p}:{p},"
                f"fillborders=left={p}:right={p}:top={p}:bottom={p}:mode=mirror,"
                f"rotate={turn:.6f}:ow={round(w * 0.94 / 2) * 2}:oh={h},")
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


def side_shade(w, h, left, right, cut):
    """See-through picture that darkens the sides added by "extend" towards black."""
    path = os.path.join(tempfile.gettempdir(), f"repairvid-shade-{w}-{h}-{left}-{right}-{cut}.png")
    if not os.path.exists(path):
        full, reach, inner = w + left + right, 0.62 * w, 0.06 * w
        row = Image.new("L", (full, 1))
        for x in range(full):
            d = max(left + cut + inner - x, x - (left + w - cut - inner), 0) / reach
            d = min(1, d)
            row.putpixel((x, 0), round(255 * d * d * (3 - 2 * d)))
        img = Image.new("RGBA", (full, h), (0, 0, 0, 255))
        img.putalpha(row.resize((full, h)))
        img.save(path)
    return path


def move_filter(w, h, W, H, shot, D):
    """Filter chain for a clip's "move": the view glides from box one to box two, with sub-pixel
    sampling so a slow move doesn't judder. Boxes are trimmed to the frame's shape (no stretching)."""
    turn = shot.get("rotate", 0)
    pre = {0: "", 90: "transpose=1,", 180: "hflip,vflip,", 270: "transpose=2,"}[turn]
    if turn in (90, 270):
        w, h = h, w
    left = 0
    if "extend" in shot:
        el, er, trim = shot["extend"]
        left, right, cut = (round(v * w / 2) * 2 for v in (el, er, trim))
        side = "gblur=sigma=12:sigmaV=3,crop=2:ih:15:0"
        pre += (f"format=yuv444p,crop={w - 2 * cut}:{h}:{cut}:0,split=3[xa][xl][xr];"
                f"[xl]crop=32:{h}:0:0,{side},scale={left + cut}:{h}[xm];"
                f"[xr]crop=32:{h}:{w - 2 * cut - 32}:0,{side},scale={right + cut}:{h}[xn];"
                f"[xm][xa][xn]hstack=3[xh];movie={side_shade(w, h, left, right, cut)}[xs];"
                f"[xh][xs]overlay=0:0:format=yuv444,")
    full_w = w + (left + right if "extend" in shot else 0)

    def box(c):
        bw = min((c[2] - c[0]) * w, (c[3] - c[1]) * h * W / H)
        bh = bw * H / W
        x = min(max(0, (c[0] + c[2]) / 2 * w + left - bw / 2), full_w - bw)
        y = min(max(0, (c[1] + c[3]) / 2 * h - bh / 2), h - bh)
        return x, y, x + bw, y + bh
    a, b = map(box, shot["move"])
    # Keep only the part both boxes need, large enough for the frame.
    ux, uy = math.floor(min(a[0], b[0]) / 2) * 2, math.floor(min(a[1], b[1]) / 2) * 2
    uw = min(full_w - ux, math.ceil((max(a[2], b[2]) - ux) / 2) * 2)
    uh = min(h - uy, math.ceil((max(a[3], b[3]) - uy) / 2) * 2)
    k = max(1, W / uw, H / uh)
    sw, sh = math.ceil(uw * k / 2) * 2, math.ceil(uh * k / 2) * 2
    f = f"clip((on/{max(1, round(D * FPS) - 1)}-0.05)/0.9,0,1)"
    f = f"({f}*{f}*(3-2*{f}))"  # ease in and out

    def at(n, off, scale):
        return f"'({a[n] - off:.3f}+({b[n] - a[n]:.3f})*{f})*{scale:.6f}'"
    x0, x1 = at(0, ux, sw / uw), at(2, ux, sw / uw)
    y0, y1 = at(1, uy, sh / uh), at(3, uy, sh / uh)
    return (f"{pre}crop={uw}:{uh}:{ux}:{uy},scale={sw}:{sh},format=yuv444p,"
            f"perspective=x0={x0}:y0={y0}:x1={x1}:y1={y0}:x2={x0}:y2={y1}:x3={x1}:y3={y1}:"
            f"interpolation=cubic:sense=source:eval=frame,scale={W}:{H},setsar=1")


def steady(src, ss, t, tmp, tag):
    """The wanted part of a clip with the hand shake taken out."""
    cut, trf, out = (os.path.join(tmp, f"{k}{tag}.{e}") for k, e in (("k", "mkv"), ("k", "trf"), ("y", "mkv")))
    keep = ["-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "10"]
    run([FFMPEG, "-nostdin", "-v", "error", "-y", "-ss", f"{ss:.3f}", "-t", f"{t:.3f}", "-i", src, *keep, cut])
    run([FFMPEG, "-nostdin", "-v", "error", "-y", "-i", cut, "-vf",
         f"vidstabdetect=shakiness=6:accuracy=15:result={trf}", "-an", "-f", "null", "-"])
    run([FFMPEG, "-nostdin", "-v", "error", "-y", "-i", cut, "-vf",
         f"vidstabtransform=input={trf}:smoothing=40:optzoom=1:interpol=bicubic", *keep, out])
    return out


def natural(src, ss, t, tmp, tag):
    """The wanted part of an iPhone HDR clip in normal colours, converted by macOS itself,
    so it looks the way the phone shows it."""
    out = os.path.join(tmp, f"n{tag}.mp4")
    run(["/usr/bin/avconvert", "--preset", "Preset1920x1080", "--source", src, "--output", out, "--replace",
         "--start", f"{ss:.3f}", "--duration", f"{t:.3f}"])
    return out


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
            raw = os.path.join(tmp, f"z{tag}.mp4")
            split_frames(folder, shot["split"], raw, W, H, D, zoom,
                         shot.get("zoom_amount", job.get("zoom_amount", 0.08)), vertical, tmp)
            src = shot["split"]["before"] + " | " + shot["split"]["after"]
        else:
            src = find(folder, shot["photo"])
            if src.lower().endswith(".heic"):
                jpg = os.path.join(tmp, f"h{tag}.jpg")
                run(["/usr/bin/sips", "-s", "format", "jpeg", "-s", "formatOptions", "95", src, "--out", jpg])
                src = jpg
            big = 1 if zoom == "none" else 1.2
            photo_comp(src, comp, round(W * big), round(H * big), fit=shot.get("fit"),
                       focus=shot.get("focus", 0.5), focus_y=shot.get("focus_y", 0.5),
                       rotate=shot.get("rotate", 0), crop=shot.get("crop"))
        if "split" in shot:
            inputs += ["-i", raw]
        elif "pan" in shot:
            raw = os.path.join(tmp, f"z{tag}.mp4")
            pan_frames(src, raw, W, H, D, *shot["pan"], rotate=shot.get("rotate", 0))
            inputs += ["-i", raw]
        elif zoom == "none":
            inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{D:.3f}", "-i", comp]
        else:
            # Rendered frame by frame with sub-pixel sampling so a slow zoom doesn't judder.
            raw = os.path.join(tmp, f"z{tag}.mp4")
            zoom_frames(comp, raw, W, H, D, zoom,
                        shot.get("zoom_amount", job.get("zoom_amount", 0.08)), shot.get("circle"))
            inputs += ["-i", raw]
        # Photos arrive in the old colour standard and clips in the HD one; use HD for both.
        chain = (f"[0:v]scale={W}:{H}:in_color_matrix=bt601:out_color_matrix=bt709:out_range=tv,"
                 f"setsar=1,format=yuv420p[v0]")
        info = {"src": os.path.basename(src)}
    else:
        src = find(folder, shot["clip"])
        w, h, full = probe(src)
        ss = shot.get("ss", 0)
        t = min(shot.get("t", full - ss), full - ss)
        speed = 1 if any(shot.get(k) for k in ("sound", "tool_sound")) else shot.get("speed", 1)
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
        if shot.get("black"):
            hold = f",tpad=stop_mode=clone:stop_duration={D - t / speed + shot['black']:.3f}"
            D += shot["black"]
        use, at = src, ss
        if shot.get("hdr"):
            use, at = natural(src, ss, t, tmp, tag), 0
        if shot.get("stabilise"):
            use, at = steady(use, at, t, tmp, tag), 0
        if "glide" in shot:
            held = os.path.join(tmp, f"g{tag}.mp4")
            log = run([sys.executable, "-I", os.path.join(HERE, "smooth_object.py"), use, str(at), str(t),
                       *map(str, shot["glide"]), "1.0", held, str(min(1, speed))]).stdout
            print(f"  shot {i}: {log.strip()}")
            use, at, w, h = held, 0, 1920, 1080
            t, speed = t / min(1, speed), max(1, speed)
        if "follow" in shot:
            held = os.path.join(tmp, f"o{tag}.mp4")
            run([sys.executable, "-I", os.path.join(HERE, "follow_part.py"), use, str(at), str(t),
                 *map(str, shot["follow"]), str(W), str(H), held])
            use, at, w, h = held, 0, W, H
        inputs += ["-ss", f"{at:.3f}", "-t", f"{t:.3f}", "-i", use]
        view = (move_filter(w, h, W, H, shot, D) if "move" in shot
                else frame_filter(w, h, W, H, shot, vertical))
        chain = (f"[0:v]setpts=(PTS-STARTPTS)/{speed:.4f},fps={FPS}{hold},"
                 f"{view},"
                 f"format=yuv420p[v0]")
        info = {"src": os.path.basename(src), "ss": ss, "t": round(t, 2), "speed": round(speed, 2)}
    last = "[v0]"
    if "grade" in shot:
        g, con, sat, cool, *turn = shot["grade"]
        chain += (f";{last}eq=gamma={g}:contrast={con}:saturation={sat},"
                  f"colorbalance=rm={-cool}:bm={cool}:rh={-cool / 2}:bh={cool / 2},"
                  f"{f'hue=h={turn[0]},' if turn else ''}format=yuv420p[vg]")
        last = "[vg]"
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
    if "blur_left" in shot:
        # One blurred strip with a soft right and bottom side that slides along the toy's edge.
        import numpy as np
        pts = shot["blur_left"]["edge"]
        bw, bh = round(max(x for _, x in pts) * W / 2) * 2, round(shot["blur_left"]["bottom"] * H / 2) * 2
        edge = f"{pts[-1][1]}"
        for (t0, x0), (t1, x1) in reversed(list(zip(pts, pts[1:]))):
            edge = f"if(lt(t,{t1}),{x0}+({x1 - x0:.4f})*(t-{t0})/{t1 - t0:.3f},{edge})"
        side = np.clip((bw - np.arange(bw)) / (W * 0.02), 0, 1)[None, :]
        foot = np.clip((bh - np.arange(bh)) / (H * 0.12), 0, 1)[:, None]
        mask = os.path.join(tmp, f"l{tag}.png")
        Image.fromarray((255 * side * foot).astype("uint8")).save(mask)
        chain += (f";movie='{mask}',loop=-1:1,format=gray[lm];{last}split[la][lb];[lb]crop={bw}:{bh}:0:0,"
                  f"boxblur={max(8, W // 40)}:3[lc];[lc][lm]alphamerge=shortest=1[ld];"
                  f"[la][ld]overlay=x='W*({edge})-w':y=0:shortest=1,format=yuv420p[vl]")
        last = "[vl]"
    if "soft" in shot:
        import numpy as np
        cx, cy, rx, ry = shot["soft"]
        yy, xx = np.mgrid[0:H, 0:W]
        far = np.hypot((xx / W - cx) / rx, (yy / H - cy) / ry)
        m = np.clip((far - 1) / 0.7, 0, 1)
        mask = os.path.join(tmp, f"f{tag}.png")
        Image.fromarray((255 * m * m * (3 - 2 * m)).astype("uint8")).save(mask)
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{D:.3f}", "-i", mask]
        chain += (f";{last}split[fa][fb];[fb]gblur=sigma={W / 1080 * shot.get('soft_blur', 7):.1f}[fc];"
                  f"[1:v]format=gray[fm];[fc][fm]alphamerge[fd];[fa][fd]overlay=shortest=1,format=yuv420p[vf]")
        last = "[vf]"
    if cap:
        png = os.path.join(tmp, f"c{tag}.png")
        bw, bh = caption_png(cap, png, W, vertical)
        y = round(shot.get("caption_y", 1400 / 1920) * H - bh / 2) if vertical else H - bh - round(60 * H / 1080)
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{D:.3f}", "-i", png]
        ci = inputs.count("-i") - 1
        # A caption that carries on over a hard cut stays put instead of blinking.
        before, after = shot.get("cap_runs", (False, False))
        fades = ([] if before else [f"fade=t=in:st=0:d={FADE}:alpha=1"]) + (
            [] if after else [f"fade=t=out:st={max(0, D - FADE):.3f}:d={FADE}:alpha=1"])
        chain += (f";[{ci}:v]{','.join(['format=rgba', *fades])}[c];"
                  f"{last}[c]overlay=(W-w)/2:{y}:format=auto,format=yuv420p[v1]")
        last = "[v1]"
    for n, b in enumerate(shot.get("big", [])):
        png = os.path.join(tmp, f"b{tag}-{n}.png")
        bw, bh = big_png(b["text"], png, W, vertical, b.get("size", 200))
        t0, t1 = b.get("at", [0, D])
        x, y = round(b.get("x", 0.5) * W - bw / 2), round(b.get("y", 0.5) * H - bh / 2)
        k = inputs.count("-i")
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{D:.3f}", "-i", png]
        chain += (f";[{k}:v]format=rgba,fade=t=in:st={t0:.3f}:d=0.12:alpha=1,"
                  f"fade=t=out:st={max(t0, t1 - 0.15):.3f}:d=0.15:alpha=1[g{n}];"
                  f"{last}[g{n}]overlay={x}:{y}:format=auto:enable='between(t,{t0:.3f},{t1:.3f})',format=yuv420p[w{n}]")
        last = f"[w{n}]"
    for way, st in (("in", 0), ("out", D - shot.get("fade_out", 0) - shot.get("black", 0))):
        if shot.get(f"fade_{way}"):
            chain += f";{last}fade=t={way}:st={st:.3f}:d={shot[f'fade_{way}']}[q{way}]"
            last = f"[q{way}]"
    chain += f";{last}setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709[vz]"
    last = "[vz]"
    run([FFMPEG, "-nostdin", "-v", "error", "-y", *inputs, "-filter_complex", chain,
         "-map", last, "-an", "-r", str(FPS), "-frames:v", str(round(D * FPS)),
         "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p", out])
    info.update({"caption": cap, "dur": round(D, 2)})
    if shot.get("vo"):
        info["vo"] = shot["vo"]
    if shot.get("tool_sound"):
        info["tools"] = {"src": src, "tool_sound": shot["tool_sound"]}
    if shot.get("sound") and "clip" in shot:
        info["sound"] = src
        if "sound_t" in shot:
            info["sound_t"] = shot["sound_t"]
    return out, D, info


def drop_old_shots(days=7):
    """Delete saved shots that no build has used for a week."""
    cache = os.path.join(tempfile.gettempdir(), "repairvid-shots")
    if not os.path.isdir(cache):
        return
    for e in list(os.scandir(cache)):
        if e.is_file() and e.stat().st_mtime < time.time() - days * 86400:
            os.remove(e.path)


def cached_shot(job, shot, i, W, H, vertical, tmp, crf, preset):
    """render_shot, but a shot that hasn't changed since an earlier build is reused.
    The key covers the shot, the size and quality, its source files and this script."""
    import hashlib
    folder = os.path.expanduser(job["folder"])
    names = []
    for s in [shot, *shot.get("montage", [])]:
        names += [s[k] for k in ("photo", "clip") if k in s]
        names += [s["split"][k].rsplit("@", 1)[0] for k in ("before", "after") if "split" in s]
    files = [(p, os.path.getsize(p), os.path.getmtime(p)) for p in (find(folder, n) for n in names)]
    with open(os.path.abspath(__file__), "rb") as f:
        code = hashlib.sha256(f.read()).hexdigest()
    key = hashlib.sha256(json.dumps([shot, W, H, vertical, crf, preset, job.get("photo_zoom"),
                                     job.get("zoom_amount"), files, code, FPS],
                                    sort_keys=True).encode()).hexdigest()[:24]
    cache = os.path.join(tempfile.gettempdir(), "repairvid-shots")
    os.makedirs(cache, exist_ok=True)
    video, meta = os.path.join(cache, key + ".mp4"), os.path.join(cache, key + ".json")
    if os.path.exists(video) and os.path.exists(meta):
        with open(meta) as f:
            D, info = json.load(f)
        os.utime(video)  # still in use: see drop_old_shots
        os.utime(meta)
        return video, D, info
    path, D, info = render_shot(job, shot, i, W, H, vertical, tmp, crf, preset)
    shutil.copy(path, video)
    with open(meta, "w") as f:  # written last: a half-finished copy is never reused
        json.dump([D, info], f)
    return path, D, info


# ---------- music ----------

BGM_DIR = os.path.expanduser("~/Downloads/toy repair/bgm")  # the owner's music library, in folders by mood
DEFAULT_BGM = "cafe"  # videos without a "music" field get a random track from here


def bgm_find(name):
    """The track's path in the bgm folder or one of its subfolders, or None."""
    for folder in [BGM_DIR, *sorted(e.path for e in os.scandir(BGM_DIR) if e.is_dir())]:
        if os.path.exists(os.path.join(folder, name)):
            return os.path.join(folder, name)
    return None


def random_bgm():
    folder = os.path.join(BGM_DIR, DEFAULT_BGM)
    return random.choice([os.path.join(folder, f) for f in sorted(os.listdir(folder))
                          if f.lower().endswith((".mp3", ".m4a", ".wav")) and f[0] != "."])


def bgm_pick(job, job_path, key, length):
    picks = job.setdefault("bgm", {})
    p = picks.get(key)
    if p and not os.path.exists(p["track"]):  # the track was moved to another folder
        moved = bgm_find(os.path.basename(p["track"]))
        p = picks[key] = {**p, "track": moved} if moved else None
    track = os.path.expanduser(job["music"]) if job.get("music") else None
    if track and not os.path.isabs(track):
        # A bare file name: the job folder first, then the shared bgm folders.
        folder = os.path.expanduser(job["folder"])
        in_job = os.path.exists(os.path.join(folder, track))
        track = (None if in_job else bgm_find(track)) or find(folder, track)
    if not track:
        track = p["track"] if p else random_bgm()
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
    # Many tracks start or end with seconds of silence, which would leave a gap at every repeat.
    cut = "silenceremove=start_periods=1:start_threshold=-45dB"
    trimmed = os.path.join(tmp, "music-trimmed.wav")
    run([FFMPEG, "-nostdin", "-v", "error", "-y", "-i", track, "-af", f"{cut},areverse,{cut},areverse", trimmed])
    track = trimmed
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


def cap_runs(shots, joins):
    """Mark captions that carry on from or into a neighbouring shot over a hard cut."""
    out = []
    for i, s in enumerate(shots):
        cap = s.get("caption")
        runs = [bool(cap) and i > 0 and not joins[i - 1] and shots[i - 1].get("caption") == cap,
                bool(cap) and i + 1 < len(shots) and not joins[i] and shots[i + 1].get("caption") == cap]
        out.append({**s, "cap_runs": runs} if any(runs) else s)
    return out


def music_curve(index, shots):
    """ffmpeg volume expression for the shots' "music_db", gliding over 1.5 s at each change."""
    expr, now = "0", 0
    for s in index:
        want = shots[s["shot"]].get("music_db", 0)
        if want != now:
            expr += f"+({want - now})*clip((t-{max(0, s['start'] - 0.5):.2f})/1.5,0,1)"
            now = want
    return f"pow(10,({expr})/20)"


def tool_track(index, total, tmp):
    spec, out = os.path.join(tmp, "tools.json"), os.path.join(tmp, "tools.wav")
    with open(spec, "w") as f:
        json.dump({"total": total, "shots": [{"start": s["start"], "ss": s.get("ss", 0), "dur": s["dur"], **s["tools"]}
                                             for s in index if "tools" in s]}, f)
    run([sys.executable, "-I", os.path.join(HERE, "tool_sounds.py"), spec, out])
    return out


def build(job, job_path, key, shots, W, H, vertical, out, final, lufs):
    drop_old_shots()
    tmp = work_dir(prefix="repairvid-")
    crf, preset = (18, "medium") if final else (23, "veryfast")
    parts, index, t0 = [], [], 0.0
    # joins[i]: how long shot i cross-fades into the next one (0 = hard cut)
    joins = [s.get("dissolve", job.get("dissolve", 0)) for s in shots[1:]] + [0]
    dis = any(joins)
    shots = cap_runs(shots, joins)
    for i, shot in enumerate(shots):
        path, D, info = cached_shot(job, shot, i, W, H, vertical, tmp, 12 if dis else crf, preset)
        if dis:
            D = round(D * FPS) / FPS - round(joins[i] * FPS) / FPS
        else:
            D = round(D * FPS) / FPS
        parts.append(path)
        index.append({"shot": i, "start": round(t0, 2), "end": round(t0 + D, 2), **info})
        t0 += D
        print(f"  {i:3d} {index[-1]['start']:7.2f}s  {info['src'][:40]:40s} {info['caption'][:50]}")
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{p}'\n" for p in parts)
    silent = os.path.join(tmp, "silent.mp4")
    run([FFMPEG, "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent]) \
        if not dis else None
    total = join_dissolve(parts, W, H, joins, silent, crf, preset) if dis else t0
    if abs(total - t0) > 0.2:
        raise SystemExit(f"shots add up to {t0:.2f}s but the video is {total:.2f}s")
    add_sound(job, job_path, key, shots, index, silent, total, out, lufs, tmp)


# Tells players the picture is in the HD colour standard (no re-encode).
HD_LABEL = ["-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1"]


def add_sound(job, job_path, key, shots, index, silent, total, out, lufs, tmp):
    """Music, voiceover and the clips' own sound put onto the finished picture."""
    p = bgm_pick(job, job_path, key, total + 5)
    music = looped_track(p["track"], total + 5, tmp) if p.get("loop") else p["track"]
    fades = f"afade=t=in:st=0:d=1.5,afade=t=out:st={total - 3.5:.2f}:d=3.5"
    vo_in = []
    if any("tools" in s for s in index):
        if job.get("voiceover") or any("sound" in s for s in index):
            raise SystemExit('"tool_sound" can\'t be used with a voiceover or "sound" shots yet')
        vo_in = ["-i", tool_track(index, total, tmp)]
        graph = (f"[1:a]{fades},loudnorm=I={lufs + job.get('music_level', -2)}:TP=-3:LRA=7,aresample=48000,"
                 f"volume='{music_curve(index, shots)}':eval=frame[bed];"
                 f"[2:a]pan=stereo|c0=c0|c1=c0[own];[bed][own]amix=inputs=2:duration=first:normalize=0,"
                 f"alimiter=limit=0.84:level=false[a]")
    elif job.get("voiceover") and any("vo" in s for s in index):
        vo_in = ["-i", voice_track(job, index, total, tmp)]
        # Voice levelled to the target loudness; music sits lower and ducks under it.
        graph = (f"[2:a]highpass=f=90,acompressor=threshold=-24dB:ratio=3:attack=8:release=200,"
                 f"loudnorm=I={lufs}:TP=-2:LRA=7,asplit=2[vo][key];"
                 f"[1:a]{fades},loudnorm=I={lufs - 5}:TP=-2:LRA=11[mus];"
                 f"[mus][key]sidechaincompress=threshold=0.015:ratio=6:attack=20:release=700[bed];"
                 f"[bed][vo]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.89[a]")
    elif any("sound" in s for s in index):
        vo_in = ["-i", clip_sound_track(index, total, lufs, tmp)]
        bed = "1"
        for s in index:  # music down over a second before each talking shot, up again after it
            if "sound" in s:
                amount = shots[s["shot"]].get("duck", job.get("duck", 0.75))
                bed = (f"min({bed},1-{amount}*clip(min(t-{s['start'] - 1:.2f},"
                       f"{s['start'] + s.get('sound_t', s['end'] - s['start']) + 1:.2f}-t),0,1))")
        # Music evened out and a little under the toy's voice, so the talking stands out.
        graph = (f"[1:a]dynaudnorm=f=500:g=31:m=6:p=0.5,{fades},loudnorm=I={lufs + job.get('music_level', -2)}:TP=-3:LRA=6,aresample=48000,"
                 f"volume='{bed}':eval=frame[bed];"
                 f"[2:a]pan=stereo|c0=c0|c1=c0[own];[bed][own]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.84:level=false[a]")
    else:
        graph = f"[1:a]{fades},loudnorm=I={lufs}:TP=-1.5:LRA=11,alimiter=limit=0.89[a]"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    run([FFMPEG, "-nostdin", "-v", "error", "-y", "-i", silent,
         "-ss", str(p["start"]), "-t", f"{total:.2f}", "-i", music, *vo_in,
         "-filter_complex", graph, "-map", "0:v", "-map", "[a]",
         "-c:v", "copy", *HD_LABEL, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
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


def clip_sound_track(index, total, lufs, tmp):
    """One mono WAV the length of the video with the own sound of every "sound" shot,
    each levelled to `lufs` (at most +24 dB) and faded at its ends."""
    import re
    import wave
    import numpy as np
    sr = 48000
    track = np.zeros(int((total + 1) * sr), dtype=np.float32)
    for s in index:
        if "sound" not in s:
            continue
        raw = os.path.join(tmp, f"own{s['shot']}.wav")
        log = subprocess.run([FFMPEG, "-nostdin", "-y", "-ss", f"{s['ss']:.3f}", "-t", f"{min(s['dur'], s.get('sound_t', s['dur'])):.3f}",
                              "-i", s["sound"], "-vn", "-af", "highpass=f=120,acompressor=threshold=-32dB:ratio=5:attack=3:release=120,ebur128", "-ac", "1",
                              "-ar", str(sr), "-c:a", "pcm_s16le", raw], capture_output=True, text=True)
        if log.returncode:
            raise SystemExit(f"no sound could be read from {s['src']}")
        level = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log.stderr)[-1])
        gain = min(24.0, lufs - level)
        with wave.open(raw) as w:
            a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
        a = a * 10 ** (gain / 20)
        n = min(len(a) // 2, int(0.4 * sr))
        a[:n] *= np.linspace(0, 1, n)
        a[-n:] *= np.linspace(1, 0, n)
        i = int(s["start"] * sr)
        a = a[:len(track) - i]
        track[i:i + len(a)] += a
        print(f"  own sound, shot {s['shot']}: {level:.1f} LUFS, {gain:+.1f} dB")
    peak = float(np.abs(track).max())
    if peak > 60000:  # keep rare clicks from forcing hard clipping
        print(f"  own sound peaks {20 * math.log10(peak / 32768):.1f} dB over full scale, soft-limited")
    track = np.where(np.abs(track) > 24000,
                     np.sign(track) * (24000 + 8000 * np.tanh((np.abs(track) - 24000) / 8000)), track)
    out = os.path.join(tmp, "own.wav")
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(track.astype(np.int16).tobytes())
    return out


def join_dissolve(parts, W, H, d, out, crf, preset):
    """Join the shots; d[i] is the cross-fade in seconds from shot i to the next (0 = hard cut).
    Returns the length."""
    import numpy as np
    size, total, tail = W * H * 3, 0, []
    enc = subprocess.Popen([FFMPEG, "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0", "-c:v", "libx264",
                            "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p", out],
                           stdin=subprocess.PIPE)
    for path, join in zip(parts, d):
        k = round(join * FPS)
        dec = subprocess.Popen([FFMPEG, "-nostdin", "-v", "error", "-i", path, "-f", "rawvideo",
                                "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        n, hold, prev = 0, [], tail
        while len(b := dec.stdout.read(size)) == size:
            f = np.frombuffer(b, np.uint8)
            if n < len(prev):
                m = (n + 1) / (len(prev) + 1)
                f = (prev[n] * (1 - m) + f * m + 0.5).astype(np.uint8)
            hold.append(f)
            n += 1
            if len(hold) > k:
                enc.stdin.write(hold.pop(0).tobytes())
                total += 1
        if dec.wait() or n <= k + len(prev):
            raise SystemExit(f"could not cross-fade {path} ({n} frames)")
        tail = hold[-k:] if k else []
    for f in tail:
        enc.stdin.write(f.tobytes())
        total += 1
    enc.stdin.close()
    if enc.wait():
        raise SystemExit("ffmpeg failed while joining the shots")
    return total / FPS


def sheet(video, out):
    idx = json.load(open(os.path.splitext(video)[0] + ".index.json"))
    tmp = work_dir(prefix="sheet-")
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


def storyboard(job, shots, vertical, out):
    """Every shot small, with its real crop, blur and caption, before the full build:
    photos at the end of their zoom (a pan at both ends), clips at their start, middle and end."""
    from concurrent.futures import ThreadPoolExecutor
    W, H = (360, 640) if vertical else (640, 360)
    tmp = work_dir(prefix="story-")

    def one(a):
        i, shot = a
        path, D, info = cached_shot(job, shot, i, W, H, vertical, tmp, 20, "veryfast")
        ims = []
        for f in ((0.12, 0.5, 0.88) if "clip" in shot else (0.12, 0.88) if "pan" in shot else (0.88,)):
            jpg = os.path.join(tmp, f"{i}-{f}.jpg")
            run([FFMPEG, "-nostdin", "-v", "error", "-y", "-ss", f"{D * f:.2f}", "-i", path,
                 "-frames:v", "1", jpg])
            ims.append(Image.open(jpg).convert("RGB"))
        return [(im, i, D, info["src"]) for im in ims]

    shots = cap_runs(shots, [s.get("dissolve", job.get("dissolve", 0)) for s in shots[1:]] + [0])
    with ThreadPoolExecutor(3) as ex:
        rows = list(ex.map(one, enumerate(shots)))
    total = sum(row[0][2] for row in rows) - sum(s.get("dissolve", job.get("dissolve", 0)) for s in shots[1:])
    print(f"{len(rows)} shots, about {total:.0f}s")
    # A long video goes over several pages, about 45 pictures each.
    pages, page = [], []
    for row in rows:
        if page and len(page) + len(row) > 45:
            pages.append(page)
            page = []
        page += row
    pages.append(page)
    for n, page in enumerate(pages, 1):
        name = out if len(pages) == 1 else out.replace(".jpg", f"-{n}.jpg")
        storyboard_page(page, vertical, W, H, name)


def storyboard_page(cells, vertical, W, H, out):
    cols = 8 if vertical else 5
    S = Image.new("RGB", (cols * W, math.ceil(len(cells) / cols) * (H + 24)), "white")
    d = ImageDraw.Draw(S)
    font = ImageFont.truetype(FONT, 17)
    for n, (im, i, D, src) in enumerate(cells):
        x, y = n % cols * W, n // cols * (H + 24)
        S.paste(im, (x, y + 24))
        d.text((x + 4, y + 2), f"{i}  {D:.1f}s  {src[-25:]}", font=font, fill="black")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    S.save(out, quality=85)
    print(f"-> {out}")


def main():
    global FPS
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("job")
    ap.add_argument("what", choices=["storyboard", "main", "shorts", "sound", "sheet", "srt"])
    ap.add_argument("which", nargs="?", help="for storyboard and sheet: main or short number")
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--only", type=int, help="Short number to build")
    a = ap.parse_args()
    job_path = os.path.join(HERE, "jobs", f"{a.job}.json")
    job = json.load(open(job_path))
    exp = os.path.join(os.path.expanduser(job["folder"]), "export")
    name = job["name"]
    if a.what == "storyboard":
        FPS = job.get("quick_fps", QUICK_FPS)
        which = a.which or ("main" if "main" in job else "1")
        shots = job["main"] if which == "main" else job["shorts"][int(which) - 1]["shots"]
        storyboard(job, shots, which != "main", os.path.join(exp, f"storyboard-{which}.jpg"))
    elif a.what == "main":
        W, H = (1920, 1080) if a.final else (960, 540)
        out = os.path.join(exp, f"{name}-main-{'final' if a.final else 'preview'}.mp4")
        build(job, job_path, "main", job["main"], W, H, False, out, a.final, -16)
    elif a.what == "shorts":
        for n, sh in enumerate(job["shorts"], 1):
            if a.only and a.only != n:
                continue
            out = os.path.join(exp, "shorts", f"{name}-short-{n}-{sh['slug']}.mp4")
            build(job, job_path, f"short-{n}", sh["shots"], 1080, 1920, True, out, True, -14)
    elif a.what == "sound":
        # New music or music levels on an exported main video; the picture is copied as it is.
        out = os.path.join(exp, f"{name}-main-{'final' if a.final else 'preview'}.mp4")
        with open(os.path.splitext(out)[0] + ".index.json") as f:
            ix = json.load(f)
        if [s["caption"] for s in ix["shots"]] != [s.get("caption", "") for s in job["main"]]:
            raise SystemExit("the shots have changed since this video was built; build it again with main")
        tmp = work_dir(prefix="repairvid-")
        silent = os.path.join(tmp, "silent.mp4")
        run([FFMPEG, "-nostdin", "-v", "error", "-y", "-i", out, "-map", "0:v", "-c", "copy", silent])
        for s, shot in zip(ix["shots"], job["main"]):  # tool sounds may have changed too
            if "clip" in shot and shot.get("tool_sound"):
                s["tools"] = {"src": find(os.path.expanduser(job["folder"]), shot["clip"]),
                              "tool_sound": shot["tool_sound"]}
            else:
                s.pop("tools", None)
        add_sound(job, job_path, "main", job["main"], ix["shots"], silent, ix["length"], out, -16, tmp)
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
