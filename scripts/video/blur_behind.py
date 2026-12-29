#!/usr/bin/env python3
"""Blur a part of the background BEHIND the toy (certificates, names, family photos).

Unlike a blurred box, the blur follows the toy's outline: the Mac's own subject cut-out
(subject_mask.swift, macOS 14+) finds the toy in every frame, and only the wall outside it,
inside the given region, is blurred. The source clip is not changed.

  python3 scripts/video/blur_behind.py IN.mp4 OUT.mp4 START LENGTH x0,y0,x1,y1 [--still[=FROM,LENGTH]]

START and LENGTH are seconds; the region is in fractions of the upright frame, with a soft
bottom edge. Stop x1 at a door edge or corner. Then use OUT.mp4 as a clip in the job, and
check frames across the whole shot: hands or people in front count as "subject" and stay sharp.

--still: for a camera on a stand. The empty wall is first worked out from the frames where the toy
is somewhere else, and anything that looks like that wall is taken out of the cut-out. Use it when
bits of paper stick to the toy's edge. It does not work on a hand-held clip.
Give FROM,LENGTH (seconds) to look for the empty wall in a longer part of the clip, when the toy never
moves off some of the paper during the shot itself. The blurred wall is then one still picture, and the
outline is steadied over 3 frames, so neither of them flickers.
"""
import os
import subprocess
import sys
import tempfile

import numpy as np
from scipy.ndimage import binary_closing, binary_erosion, binary_fill_holes, binary_opening, distance_transform_edt, gaussian_filter, label, maximum_filter, minimum_filter

HERE = os.path.dirname(os.path.abspath(__file__))
FFMPEG = os.path.expanduser("~/.local/bin/ffmpeg")
W, H, FPS = 720, 1280, 30


def mask_tool():
    src = os.path.join(HERE, "subject_mask.swift")
    exe = os.path.join(tempfile.gettempdir(), "toydoctor_subject_mask")
    if not os.path.exists(exe) or os.path.getmtime(exe) < os.path.getmtime(src):
        subprocess.run(["swiftc", "-O", src, "-o", exe], check=True)
    return exe


def empty_wall(src, start, length, rows, fps=5):
    """Median wall colour per pixel over the frames where the toy does not cover it, and where that is known."""
    cmd = [FFMPEG, "-nostdin", "-v", "error", "-ss", start, "-t", length, "-i", src,
           "-vf", f"fps={fps:.3f},scale={W}:{H}", "-pix_fmt", "rgba", "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    masks = subprocess.run([mask_tool(), str(W), str(H)], input=raw, capture_output=True, check=True).stdout
    img = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 4)[:, :rows, :, :3]
    seen = np.stack([maximum_filter(m, 25) < 40 for m in np.frombuffer(masks, np.uint8).reshape(-1, H, W)[:, :rows]])
    wall = np.zeros((rows, W, 3), np.float32)
    for y in range(rows):  # a row at a time keeps the memory use small
        wall[y] = np.nan_to_num(np.nanmedian(np.where(seen[:, y, :, None], img[:, y], np.nan), axis=0))
    return wall, seen.sum(0) >= 4


def main():
    still = next((v for v in sys.argv if v.startswith("--still")), None)
    sys.argv = [v for v in sys.argv if v != still]
    src, out, start, length, region = sys.argv[1:6]
    x0, y0, x1, y1 = [float(v) for v in region.split(",")]
    a, b, c, d = round(x0 * W), round(y0 * H), round(x1 * W), round(y1 * H)
    hard = np.zeros((H, W), np.float32)
    hard[b:d, a:c] = 1
    yy = np.arange(H)[:, None]
    soft = hard * np.clip((d - yy) / 50, 0, 1).astype(np.float32)

    if still:
        import warnings
        warnings.simplefilter("ignore", RuntimeWarning)  # pixels the toy always covers
        part = still.partition("=")[2].split(",") if "=" in still else [start, length]
        wall, known = empty_wall(src, *part, d, min(5, 120 / float(part[1])))  # at most 120 frames in memory
        low, high = minimum_filter(wall, (3, 3, 1)), maximum_filter(wall, (3, 3, 1))  # forgives a pixel of shake
        # Yellow paper is close to a yellow toy, so there the match has to be much closer.
        near = np.where(wall[..., 0] - wall[..., 2] < 90, 30, 14)[..., None]
    rd = subprocess.Popen([FFMPEG, "-nostdin", "-v", "error", "-ss", start, "-t", length, "-i", src,
                           "-vf", f"fps={FPS},scale={W}:{H}", "-pix_fmt", "rgba", "-f", "rawvideo", "-"],
                          stdout=subprocess.PIPE)
    wr = subprocess.Popen([FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-ss", start, "-t", length, "-i", src,
                           "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast",
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", out], stdin=subprocess.PIPE)
    seg = subprocess.Popen([mask_tool(), str(W), str(H)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    k = 4  # the blur itself is worked out small, which is much faster and looks the same

    def blurred(img, keep):
        """The wall inside the region, blurred, using only the pixels where keep is 1 (no halo from the toy)."""
        s = 26 / k
        keep = keep[::k, ::k]
        norm = gaussian_filter(keep, s) + 1e-4
        small = np.stack([gaussian_filter(img[::k, ::k, i] * keep, s) / norm for i in range(3)], -1)
        big = np.repeat(np.repeat(small, k, 0), k, 1)
        return np.stack([gaussian_filter(big[b:d, a:c, i], 3) for i in range(3)], -1)

    if still:
        plate = np.zeros((H, W, 3), np.float32)
        plate[:d] = wall
        seen = np.zeros((H, W), np.float32)
        seen[:d] = known
        behind = blurred(plate, seen * hard)

    def frames():
        """Every frame with the toy's mask."""
        n = 0
        while True:
            raw = rd.stdout.read(W * H * 4)
            if len(raw) < W * H * 4:
                return
            seg.stdin.write(raw)
            seg.stdin.flush()
            m = np.frombuffer(seg.stdout.read(W * H), np.uint8).reshape(H, W).astype(np.float32) / 255
            if m.max() < 0.5:
                raise SystemExit(f"no subject found in frame {n}")
            img = np.frombuffer(raw, np.uint8).reshape(H, W, 4)[..., :3]
            if still:
                same = known & ((img[:d] > low - near) & (img[:d] < high + near)).all(-1)
                toy = binary_opening(binary_closing((m[:d] > 0.5) & ~same, iterations=3), iterations=3)
                parts, count = label(toy)
                if count > 1:  # specks of paper that are not joined to the toy
                    size = np.bincount(parts.ravel())
                    size[0] = 0
                    toy = size[parts] > 0.05 * size.max()
                # A white eye against a white wall gets bites taken out of it: fill narrow dents in the outline.
                pad = np.pad(toy, 20, mode="edge")
                grown = distance_transform_edt(~pad) <= 16
                toy |= (distance_transform_edt(grown) > 16)[20:-20, 20:-20] & (m[:d] > 0.5)
                toy = binary_erosion(binary_fill_holes(toy), iterations=2)  # shave off the last thin fringe
                m = m.copy()
                m[:d] = np.minimum(m[:d], toy)
            yield img, m
            n += 1

    def steady():
        """The masks as the middle value of 3 frames: a moving edge stays put, a one-frame flicker goes.
        (More frames would lag behind when the toy turns back quickly.)"""
        last = this = None
        for new in frames():
            if this:
                yield this[0], np.median(np.stack([f[1][:d] for f in (last or this, this, new)]), axis=0), this[1]
            last, this = this, new
        yield this[0], this[1][:d], this[1]

    n = 0
    prev = None
    for img, m in (((i, np.concatenate([top, m[d:]])) for i, top, m in steady()) if still else frames()):
        img = img.astype(np.float32)
        now = gaussian_filter(m, 1.2)
        if still:
            wide = maximum_filter(m[:d:k, ::k], 5) < 0.1
            ok = wide & known[::k, ::k] & (hard[:d:k, ::k] > 0) & (wall[::k, ::k].min(-1) > 60)
            light = np.median(img[:d:k, ::k][ok] / wall[::k, ::k][ok], axis=0)  # follows the camera's own exposure
            big = behind * light
            edge = now
        else:
            big = blurred(img, (1 - maximum_filter(m, 9)) * hard)
            edge = now if prev is None else np.maximum(now, 0.4 * prev + 0.6 * now)
        prev = now
        al = (soft * (1 - edge))[b:d, a:c, None]
        res = img.copy()
        res[b:d, a:c] = img[b:d, a:c] * (1 - al) + big * al
        wr.stdin.write(res.clip(0, 255).astype(np.uint8).tobytes())
        n += 1
    seg.stdin.close()
    wr.stdin.close()
    if wr.wait() or rd.wait():
        raise SystemExit("ffmpeg failed")
    print(out, n, "frames")


if __name__ == "__main__":
    main()
