#!/usr/bin/env python3
"""A very small (640x360, 20 fps) preview of a main video, built from the storyboard's own shots.

Draw the storyboard first. Its shots are already rendered at this size, so only changed shots are
rendered again and the rest is joining them and adding the music. For checking story, captions and pace;
use "build_repair_video.py <job> main" (960x540) or --final to judge sharpness.

Usage:
  python3 -I scripts/video/quick_preview.py <job>      # -> export/<name>-main-quick.mp4 (+ .srt, .index.json)
"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("build_repair_video", os.path.join(HERE, "build_repair_video.py"))
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

shot_as_storyboard = b.cached_shot


def cached_shot(job, shot, i, W, H, vertical, tmp, crf, preset):
    return shot_as_storyboard(job, shot, i, W, H, vertical, tmp, 20, "veryfast")  # storyboard()'s settings


b.cached_shot = cached_shot
job_path = os.path.join(HERE, "jobs", f"{sys.argv[1]}.json")
with open(job_path) as f:
    job = json.load(f)
b.FPS = job.get("quick_fps", b.QUICK_FPS)
out = os.path.join(os.path.expanduser(job["folder"]), "export", f"{job['name']}-main-quick.mp4")
b.build(job, job_path, "main", job["main"], 640, 360, False, out, False, -16)
