#!/usr/bin/env python3
"""Build a YouTube thumbnail in the Toy Doctor "Comic Split" style.

1280x720 for long videos (before left, after right, title at the bottom), or with
--vertical 1080x1920 for Shorts. A Shorts thumbnail is normally one work-in-progress
photo with the title (--wip PHOTO --hook ...); with --before/--after it is
split top and bottom instead.

Style guide: docs/youtube-thumbnail-style-guide.md

Example:
  python3 -I scripts/make-youtube-thumbnail.py \
    --before before.jpg --after after.jpg \
    --from BITTEN --to "SAVED!" --hook "FUR TRANSPLANT" \
    --before-crop 0.08,0.04,0.92,0.70 --after-crop 0.08,0.04,0.92,0.70 \
    --out thumbnail.jpg

Bangers and Luckiest Guy are expected in scripts/fonts/. Use --badge-font or --hook-font
to point somewhere else.
"""
import argparse
import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H, S = 1280, 720, 2
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BADGE_FONT = os.path.join(HERE, "fonts", "Bangers-Regular.ttf")
DEFAULT_HOOK_FONT = os.path.join(HERE, "fonts", "LuckiestGuy-Regular.ttf")
# Title lines with Chinese/Japanese characters (e.g. a kit's kanji name) use the
# heaviest macOS Japanese system font, since the comic fonts have no CJK glyphs.
CJK_HOOK_FONT = "/System/Library/Fonts/ヒラギノ角ゴシック W9.ttc"
INK, WHITE, YELLOW = (22, 20, 38), (255, 255, 255), (255, 217, 26)
SHADOW = (9, 12)
DIVIDER = 5
EDGE = 30
BADGE_SIZE, BADGE_PAD_X, BADGE_PAD_Y, BADGE_BORDER, BADGE_TILT = 58, 20, 11, 4, 3
HOOK_SIZE, HOOK_MIN, HOOK_MAX_W, HOOK_STROKE = 110, 72, 1000, 10


def crop_box(text):
    values = tuple(float(v) for v in text.split(","))
    if len(values) != 4 or not (0 <= values[0] < values[2] <= 1 and 0 <= values[1] < values[3] <= 1):
        raise argparse.ArgumentTypeError("crop must be left,top,right,bottom fractions from 0 to 1")
    return values


def photo(path, crop, rotate, size):
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    if rotate:
        im = im.rotate(-rotate, expand=True)
    area = (int(crop[0] * im.width), int(crop[1] * im.height), int(crop[2] * im.width), int(crop[3] * im.height))
    return ImageOps.fit(im.crop(area), size, Image.LANCZOS, centering=(.5, .42))


def require_font(path):
    if not os.path.exists(path):
        raise SystemExit(f"Font not found: {path}\nSee docs/youtube-thumbnail-style-guide.md for font setup.")
    return path


def badge(canvas, text, font_path, fill, ink, border, right, top=0):
    font = ImageFont.truetype(font_path, BADGE_SIZE * S)
    probe = ImageDraw.Draw(Image.new("L", (8, 8)))
    l, t, r, b = probe.textbbox((0, 0), text, font=font)
    w = r - l + 2 * (BADGE_PAD_X + BADGE_BORDER) * S
    h = b - t + 2 * (BADGE_PAD_Y + BADGE_BORDER) * S
    margin = 8 * S
    shadow_x, shadow_y = SHADOW[0] * S, SHADOW[1] * S
    layer = Image.new("RGBA", (w + shadow_x + margin * 2, h + shadow_y + margin * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rectangle((margin + shadow_x, margin + shadow_y, margin + shadow_x + w - 1, margin + shadow_y + h - 1), fill=INK + (255,))
    d.rectangle((margin, margin, margin + w - 1, margin + h - 1), fill=fill + (255,), outline=border + (255,), width=BADGE_BORDER * S)
    d.text((margin + (BADGE_PAD_X + BADGE_BORDER) * S - l, margin + (BADGE_PAD_Y + BADGE_BORDER) * S - t), text, font=font, fill=ink)
    layer = layer.rotate(-BADGE_TILT if right else BADGE_TILT, expand=True, resample=Image.BICUBIC)
    x = W * S - EDGE * S - layer.width + margin if right else EDGE * S - margin
    canvas.alpha_composite(layer, (x, max(0, (top + EDGE) * S - margin)))


def is_cjk(ch):
    return "\u3040" <= ch <= "\u9fff"


def runs(line):
    """Split a line into runs of CJK and non-CJK text (spaces stay with their run)."""
    out = []
    for ch in line:
        kind = out[-1][0] if ch == " " and out else is_cjk(ch)
        if out and out[-1][0] == kind:
            out[-1][1] += ch
        else:
            out.append([kind, ch])
    return out


def layout(d, line, latin, kanji):
    """Runs on a shared baseline: [(text, font, x)], plus the line's box (l, t, r, b)."""
    pieces, x, box = [], 0, None
    for kind, text in runs(line):
        font = kanji if kind else latin
        l, t, r, b = d.textbbox((x, 0), text, font=font, anchor="ls", stroke_width=HOOK_STROKE * S)
        box = (l, t, r, b) if box is None else (min(box[0], l), min(box[1], t), max(box[2], r), max(box[3], b))
        pieces.append((text, font, x))
        x += d.textlength(text, font=font)
    return pieces, box


def hook(canvas, text, font_path, centre=False, y_frac=None):
    """The title in yellow with an ink outline and shadow. "|" starts a new line;
    Chinese/Japanese characters use CJK_HOOK_FONT, on the same baseline."""
    d = ImageDraw.Draw(canvas)
    lines = [l.strip() for l in text.split("|")]
    for size in range(HOOK_SIZE, HOOK_MIN - 1, -1):
        latin = ImageFont.truetype(font_path, size * S)
        kanji = ImageFont.truetype(CJK_HOOK_FONT, round(size * 0.9) * S)
        laid = [layout(d, l, latin, kanji) for l in lines]
        if max(b[2] - b[0] for _, b in laid) <= HOOK_MAX_W * S:
            break
    else:
        raise SystemExit(f"Title is too long for the template: {text}")
    heights = [b[3] - b[1] for _, b in laid]
    gap = round(max(heights) * 0.12)
    block = sum(heights) + gap * (len(lines) - 1)
    y0 = (H - EDGE) * S - SHADOW[1] * S - block
    if centre:
        y0 = (H * S - block) / 2
    if y_frac is not None:
        y0 = H * S * y_frac - block / 2
    if len(lines) > 1 and y_frac is not None:
        y0 = max(y0, EDGE * S)              # keep a tall block on the canvas
    y = y0
    for pieces, (l, t, r, b) in laid:
        dx = (W * S - (r - l)) / 2 - l
        base = y - t                          # baseline so the line's top lands on y
        for colour, off in ((INK, SHADOW), (YELLOW, (0, 0))):
            for text_, font, x in pieces:
                d.text((dx + x + off[0] * S, base + off[1] * S), text_, font=font, fill=colour,
                       anchor="ls", stroke_width=HOOK_STROKE * S, stroke_fill=INK)
        y += b - t + gap


parser = argparse.ArgumentParser(description="Build a Toy Doctor long-video thumbnail.")
parser.add_argument("--before")
parser.add_argument("--after")
parser.add_argument("--wip", help="Shorts: one full-frame photo instead of a before/after split")
parser.add_argument("--wip-crop", type=crop_box, default=(0, 0, 1, 1))
parser.add_argument("--hook-y", type=float, default=0.22,
                    help="--wip: title centre as a fraction of the height. Keep the default (low enough that "
                         "YouTube's top crop in the feed misses it) so every "
                         "Shorts thumbnail has its title in the same place.")
parser.add_argument("--from", dest="state_from", help="One word for the arrival state")
parser.add_argument("--to", dest="state_to", help="One word for the repaired state")
parser.add_argument("--hook", required=True, help='Two or three short words for the repair; "|" starts a new line')
parser.add_argument("--before-crop", type=crop_box, default=(0, 0, 1, 1))
parser.add_argument("--after-crop", type=crop_box, default=(0, 0, 1, 1))
parser.add_argument("--before-rotate", type=int, choices=(0, 90, 180, 270), default=0, help="Clockwise degrees")
parser.add_argument("--after-rotate", type=int, choices=(0, 90, 180, 270), default=0, help="Clockwise degrees")
parser.add_argument("--badge-font", default=DEFAULT_BADGE_FONT)
parser.add_argument("--hook-font", default=DEFAULT_HOOK_FONT)
parser.add_argument("--vertical", action="store_true", help="1080x1920 Shorts layout")
parser.add_argument("--out", required=True)
args = parser.parse_args()
if args.vertical:
    W, H = 1080, 1920
    BADGE_SIZE, HOOK_SIZE, HOOK_MIN, HOOK_MAX_W, EDGE = 80, 150, 80, 960, 60
badge_font, hook_font = require_font(args.badge_font), require_font(args.hook_font)

canvas = Image.new("RGBA", (W * S, H * S), WHITE + (255,))
if args.wip:
    if not args.vertical:
        raise SystemExit("--wip is for Shorts; add --vertical")
    canvas.paste(photo(args.wip, args.wip_crop, 0, (W * S, H * S)), (0, 0))
    hook(canvas, args.hook.upper(), hook_font, y_frac=args.hook_y)
elif not (args.before and args.after and args.state_from and args.state_to):
    raise SystemExit("--before, --after, --from and --to are required without --wip")
elif args.vertical:
    half = (H - DIVIDER) // 2
    canvas.paste(photo(args.before, args.before_crop, args.before_rotate, (W * S, half * S)), (0, 0))
    canvas.paste(photo(args.after, args.after_crop, args.after_rotate, (W * S, (H - half - DIVIDER) * S)), (0, (half + DIVIDER) * S))
    badge(canvas, args.state_from.upper(), badge_font, INK, WHITE, WHITE, False)
    badge(canvas, args.state_to.upper(), badge_font, YELLOW, INK, INK, True, top=half + DIVIDER + 90)
    hook(canvas, args.hook.upper(), hook_font, centre=True)
else:
    half = (W - DIVIDER) // 2
    canvas.paste(photo(args.before, args.before_crop, args.before_rotate, (half * S, H * S)), (0, 0))
    canvas.paste(photo(args.after, args.after_crop, args.after_rotate, ((W - half - DIVIDER) * S, H * S)), ((half + DIVIDER) * S, 0))
    badge(canvas, args.state_from.upper(), badge_font, INK, WHITE, WHITE, False)
    badge(canvas, args.state_to.upper(), badge_font, YELLOW, INK, INK, True)
    hook(canvas, args.hook.upper(), hook_font)

final = canvas.convert("RGB").resize((W, H), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1, 25, 2))
os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
final.save(args.out, quality=91, optimize=True, subsampling=0)
print(args.out, final.size, f"{os.path.getsize(args.out) / 1e6:.2f} MB")
