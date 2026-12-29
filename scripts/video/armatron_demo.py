#!/usr/bin/env python3
"""Armatron after-repair demo Short: 2 clips with their original sound and very faint music.

Kept apart from build_repair_video.py because that builder drops clip sound.
  python3 scripts/video/armatron_demo.py
"""
import os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_repair_video as B

F = os.path.expanduser("~/Downloads/toy repair/armatron")
CTRL, PICK = F + "/VID_20261226_031451.mp4", F + "/IMG_6349.MOV"
MUSIC, MUSIC_AT = B.BGM_DIR + "/Musicas Para O Dia a Dia - Café e Leitura.mp3", 7.7  # first song starts here
W, H, S = 1080, 1920, 1.12          # S = gentle speed-up to stay under 3 minutes
HOLD = 2.0                          # last frame stays up so the ending can be read
c = dict(zoom=1.15, focus=0.40, focus_y=1.0)
p = dict()                          # full frame: the gripper reaches the right edge
z = dict(zoom=1.6, focus=0.62, focus_y=0.36)
# Facts: 1981 and the inventor from MIT Technology Review (2025, interview with Watanabe);
# single motor and gear carriers from starborneworks.com ?p=22; stick functions from the toy's own panel.
SHOTS = [  # clip, start, end, framing, caption (stays up for the whole shot)
    (CTRL, 1.5, 4.6, c, "Radio Shack Armatron"),
    (CTRL, 5.3, 10.5, c, "A robot arm toy, first released in 1981"),
    (CTRL, 10.5, 16.4, c, "Made by Tomy, the Japanese toy company"),
    (CTRL, 16.4, 22.5, c, "Sold by Radio Shack, owned by Tandy"),
    (CTRL, 22.5, 29.7, c, "Invented by Hiroyuki Watanabe at Tomy"),
    (CTRL, 32.3, 38.5, c, "Every movement comes from just ONE motor!"),
    (CTRL, 38.5, 44.5, c, "No computer chips. It's all gears."),
    (CTRL, 44.5, 54.0, c, "Each joystick slides different gears into place"),
    (CTRL, 54.0, 64.5, c, "Push a little for slow, push further for fast"),
    (CTRL, 64.5, 73.0, c, "2 joysticks control 6 movements"),
    (CTRL, 73.0, 81.5, c, "Left stick: elbow, wrist and gripper"),
    (CTRL, 81.5, 93.5, c, "Right stick: lift, turn and spin"),
    (CTRL, 93.5, 98.5, c, "Both sticks tilt and twist"),
    (CTRL, 98.5, 113.0, c, "The Energy Level meter is really a timer"),
    (CTRL, 113.0, 129.3, c, "When time runs out, the motor stops"),
    (PICK, 0, 12, p, "Now a full play demo by my kid 😄"),
    (PICK, 12, 28, p, "Mission: pick up the eraser and drop it in the cup"),
    (PICK, 28, 47, p, ""),
    (PICK, 50.5, 53, p, ""),
    (PICK, 53, 57, p, "Got it!"),
    (PICK, 57, 66, p, ""),
    (PICK, 77, 82.5, z, ""),
    (PICK, 82.5, 86.2, z, "Full repair demo coming soon. Please subscribe!"),
]
tmp = tempfile.mkdtemp(prefix="armatron-")
run = lambda *a: B.run([B.FFMPEG, "-nostdin", "-v", "error", "-y", *a])

def wrap(d, text, font, max_w):
    """One line if it fits, else the most even two-line split. Splits on plain spaces
    only, so the no-break spaces that hold the emoji's place survive."""
    if d.textlength(text, font=font) <= max_w: return [text]
    w = text.split(" ")
    best = min(([" ".join(w[:k]), " ".join(w[k:])] for k in range(1, len(w))),
               key=lambda ls: max(d.textlength(l, font=font) for l in ls))
    assert max(d.textlength(l, font=font) for l in best) <= max_w, text
    return best
B.wrap = wrap

def caption(text, png):
    """B.caption_png, plus one emoji at the end (the caption font has none)."""
    m = re.match(r"(.*?)\s*([\U0001F300-\U0001FAFF])$", text)
    if not m: return B.caption_png(text, png, W, True)
    font = ImageFont.truetype(B.FONT, 66)
    full = m[1] + "\u00a0" * 5
    size = B.caption_png(full, png, W, True)
    im = Image.open(png).convert("RGBA"); d = ImageDraw.Draw(im)
    e = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    ImageDraw.Draw(e).text((10, 10), m[2], font=ImageFont.truetype("/System/Library/Fonts/Apple Color Emoji.ttc", 160), embedded_color=True)
    e = e.crop(e.getbbox()).resize((68, 68), Image.LANCZOS)
    right = (im.width + d.textlength(wrap(d, full, font, 900)[-1], font=font)) / 2
    im.alpha_composite(e, (int(right - 68), im.height - 18 - 74)); im.save(png)
    return size

def shot(a):
    i, (src, s, e, fr, cap) = a
    hold = HOLD if i == len(SHOTS) - 1 else 0
    n = round(((e - s) / S + hold) * B.FPS); d = n / B.FPS
    if cap and d < B.read_time(cap) - .4: print(f"  shot {i}: {d:.1f}s is short for: {cap}")
    w, h, _ = B.probe(src)
    g = (f"[0:v]setpts=(PTS-STARTPTS)/{S},fps=30,{B.frame_filter(w, h, W, H, fr, True)}"
         f"{f',tpad=stop_mode=clone:stop_duration={hold + .5}' if hold else ''},format=yuv420p[v]")
    inp, last = ["-ss", str(s), "-t", str(e - s if hold else e - s + .3), "-i", src], "[v]"
    if cap:
        png = f"{tmp}/c{i}.png"; _, bh = caption(cap, png)
        y = (400 if src == CTRL else 1500) - bh // 2   # clear of the toy
        inp += ["-loop", "1", "-framerate", "30", "-t", f"{d:.3f}", "-i", png]
        g += (f";[1:v]format=rgba,fade=t=in:st=0:d=0.25:alpha=1,fade=t=out:st={d-.25:.3f}:d=0.25:alpha=1[c];"
              f"[v][c]overlay=(W-w)/2:{y}:eof_action=pass,format=yuv420p[o]"); last = "[o]"
    out = f"{tmp}/s{i:02d}.mp4"
    run(*inp, "-filter_complex", g, "-map", last, "-an", "-frames:v", str(n), "-r", "30", "-c:v", "libx264",
        "-preset", "veryfast", "-crf", "19", "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709",
        "-color_trc", "bt709", "-video_track_timescale", "15360", out)
    wav = f"{tmp}/a{i:02d}.wav"
    run("-ss", str(s), "-t", str(e - s), "-i", src, "-map", "0:a:0", "-af",
        f"highpass=f=110,atempo={S},apad,atrim=0:{d:.4f},afade=t=in:d=0.02,afade=t=out:st={(e-s)/S-.03:.4f}:d=0.02",
        "-ac", "2", "-ar", "48000", wav)
    return out, d, wav

with ThreadPoolExecutor(3) as ex: R = list(ex.map(shot, enumerate(SHOTS)))
total = sum(r[1] for r in R)
assert total < 179, total
for nm, k, keep in (("l", 0, None), ("ctrl", 2, CTRL), ("pick", 2, PICK)):
    open(f"{tmp}/{nm}.txt", "w").writelines(f"file '{r[k]}'\n" for r, s in zip(R, SHOTS) if keep in (None, s[0]))
    if keep: run("-f", "concat", "-safe", "0", "-i", f"{tmp}/{nm}.txt", "-c", "copy", f"{tmp}/{nm}.wav")
run("-ss", str(MUSIC_AT), "-t", f"{total:.3f}", "-i", MUSIC, "-ac", "2", "-ar", "48000", f"{tmp}/m.wav")

def lufs(f):
    t = subprocess.run([B.FFMPEG, "-nostdin", "-i", f, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", t)[-1])
gn = {k: t - lufs(f"{tmp}/{k}.wav") for k, t in (("ctrl", -20), ("pick", -19), ("m", -28))}
out = F + "/export/armatron-after-repair-short.mp4"; os.makedirs(F + "/export", exist_ok=True)
run("-f", "concat", "-safe", "0", "-i", f"{tmp}/l.txt", "-i", f"{tmp}/ctrl.wav", "-i", f"{tmp}/pick.wav", "-i", f"{tmp}/m.wav",
    "-filter_complex", f"[1:a]volume={gn['ctrl']}dB[a];[2:a]volume={gn['pick']}dB[b];[a][b]concat=n=2:v=0:a=1[fx];"
    f"[3:a]volume={gn['m']}dB[m];[fx][m]amix=inputs=2:normalize=0,alimiter=limit=0.84:level=0,afade=t=in:d=0.3,afade=t=out:st={total-1.5:.2f}:d=1.5[o]",
    "-map", "0:v", "-map", "[o]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}", "-movflags", "+faststart", out)
t, idx = 0, []
for (_, d, _), s in zip(R, SHOTS):
    idx.append(dict(start=t, end=t + d, caption=s[4])); t += d
B.write_srt(out, idx); print("total", round(total, 1), gn, "mix", lufs(out))
