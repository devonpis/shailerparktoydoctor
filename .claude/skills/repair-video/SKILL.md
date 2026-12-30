---
name: repair-video
description: Make or change a Toy Doctor repair video or YouTube Short from a folder of phone clips and photos, including the storyboard, captions, music, blurring of private details, thumbnail options, and YouTube title, description, chapters and tags. Use whenever the owner asks to create a video or Short from a toy repair folder, gives feedback on a cut ("at 1:37..."), wants new music, a thumbnail, tags or upload text, or sends a finished YouTube link.
---

# Repair video

All paths are from the repo root.

1. Read `docs/video-narration-workflow.md` in full. It holds the owner's rules, and it wins over older habits or job files.
2. For a thumbnail, also read `docs/youtube-thumbnail-style-guide.md`.
3. Before writing a job file, read the notes at the top of `scripts/video/build_repair_video.py` (every job and shot option). For a recent example, see `scripts/video/jobs/chantilly-hope.json` (long, story first) or `scripts/video/jobs/donald-duck.json` (Short). Copy the format, not the choices.

## Order for a new video or Short

- Look at every clip and photo, and match them to the owner's story and repair order (it wins over the dates in the filenames). Ask about anything you would have to guess.
- Write `scripts/video/jobs/<name>.json`, draw the `storyboard`, and review and fix it yourself. For a long video, show it to the owner and wait for their go-ahead before building.
- Long video: 960×540 preview, owner's feedback, then `main --final`. Short: `shorts` builds at full size.
- Check the finished file (section 5 of the guide), then hand over the video, `.srt`, thumbnail options A/B/C and upload text.

## For feedback on an existing video

- Find the shot by its time in the export's `.index.json`, and change only what was asked.
- Keep the same music from one preview to the next, unless the owner asks for a change.
- Music or sound levels on the main video only: use `sound`, which keeps the picture.
- The owner deletes a job folder once its videos are uploaded and its repo project exists. That is normal. To change such a video, ask them to restore the folder; the job file alone can't rebuild it.

## YouTube text

Titles, descriptions, tags and links are in each project's `youtube.md`, or `docs/youtube-text/` when there is no project yet. Look there first when the owner asks for tags or a description. Save new text there, and update it when the owner changes something or sends a link.

## Always

- Blur or crop out switched-on screens, names, phone numbers, labels, papers, faces and family photos. Check across each whole shot.
- Say what was guessed or not checked. You can measure sound but not listen to it.
- Ask before committing, and before publishing to the website or social media. Never commit raw video.
- When feedback should apply to every future video, add it to the guide with the date, so the next session has it.
- Store every new script, technique or skill in the repo, never only in the job folder, a temporary folder or the chat. Check this before finishing, and ask to commit it.
