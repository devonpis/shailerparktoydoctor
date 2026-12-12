# Repair video workflow

How to turn phone clips and photos of a repair into a main YouTube video, a few vertical Shorts and a thumbnail, then the YouTube copy and a website project.

**Each repair is different.** Clip choice, length, speed, cuts and captions are decided for that job. Do not copy another video's timestamps, shots or music treatment. An older job's build scripts are a toolbox, not a template.

**Do not commit raw video** to this repo. Keep clips, exports and build scripts in the job's folder (Downloads or USB). Only story stills and `config.json` come into `projects/` when a website project is added.

---

## The usual sequence

1. **Analyse** every clip and photo. Say what each one shows, and ask about anything unclear.
2. **Main video preview** at 960×540, with captions and music.
3. **Propose Shorts** and build them at full size.
4. **Thumbnail** for the main video.
5. The owner reviews. Fix what they flag, then render the **main video final** at 1080p.
6. **YouTube copy** (titles, descriptions, tags, release plan) drafted in chat. The owner uploads.
7. When they send the links, **add the website project** and publish when asked.

Steps 2 to 4 can be delivered together for one review round.

---

## Where the files live

**Build scripts live in this repo, not in the job folder**, because the owner deletes job folders once the videos are up:

```
scripts/video/build_repair_video.py   # renders main, Shorts and shot sheets from a job file
scripts/video/jobs/<name>.json        # one per repair: folder, shot list, captions, music picks
```

```bash
python3 -I scripts/video/build_repair_video.py <name> main            # 960x540 preview
python3 -I scripts/video/build_repair_video.py <name> main --final    # 1920x1080
python3 -I scripts/video/build_repair_video.py <name> shorts [--only N]
python3 -I scripts/video/build_repair_video.py <name> sheet main|N    # one frame per shot
```

The job folder holds only the raw material and the renders:

```
toy repair/<this repair>/
  IMG_* / VID_*                       # phone photos and clips
  *.mp3                               # (optional) music for this job only
  narrative*.m4a                      # voiceover, only if the owner records one
  export/
    <name>-main-preview.mp4           # 960x540 review copy (+ .index.json per-shot times)
    <name>-main-final.mp4             # 1920x1080 upload copy
    <name>-long-thumbnail.jpg         # Comic Split thumbnail
    shorts/<name>-short-N-<slug>.mp4  # 1080x1920 Shorts
    <name>-youtube-upload-details.md  # titles, descriptions, tags, release plan
```

ffmpeg and ffprobe live in `~/.local/bin`. Always pass **`-nostdin`** in loops, or ffmpeg eats the loop's input. In zsh, a glob with no matches aborts the whole command line, so list files explicitly.

---

## 1. Analyse the material

- Probe every clip for length, size, **rotation metadata** and audio.
- Make contact sheets: photos by capture time, and frames from each clip (about 16 per clip).
- Match the footage to the owner's description of the repair. Say what each clip shows, and ask about anything you had to guess, such as a tool, a liquid or which part was replaced.
- Find the **demo clip**: the finished toy working, played through at normal speed. Note when the action happens in it.
- Check every frame you plan to use for **customer details** (postage labels, names, addresses) and for **computer, laptop or phone screens that are switched on**, even at the edge of the frame or for a moment. Check frames across the whole shot, not just the middle. Blur them with the shot's `blur` boxes (`[x0, y0, x1, y1]` fractions of the output frame, sized to cover everywhere the screen moves), crop them out, or leave the shot out. Screens that are off (black) are fine. The owner asked for this on 2026-12-06.

## 2. Main video

**Frame:** 1920×1080 at 30 fps for the final, 960×540 for the preview.

**Story:** arrival and what's wrong, the cause, the repair in order, reassembly, then the demo. Cover the whole repair, not only the first clips.

**Captions, not voiceover, by default.** One descriptive sentence per shot, in a black rounded box at about 60% opacity, with white Arial Rounded Bold text. The box is bottom centre, at most two lines, and fades in and out with its shot. Don't use step titles unless the owner asks. If the owner records a voiceover instead, place each line on its picture and keep the voice clearly louder than the music.

**Voiceover recorded over the preview** (first done 2026-12-12 for the antique doll): the reader watches the preview slowed down (for example 0.5×) and reads each caption as it appears, so line *n* starts a second or so after `shot start × slowdown` in the recording. Transcribe it with faster-whisper (the `base` model is cached; `python3 -I`, `word_timestamps=True`) and find each line's exact start and end from the waveform's silences, since Whisper's word times drift at line edges. Put the pieces on each shot as `"vo": [[start, end], ...]` and set `"voiceover"` in the job. Split a line into pieces to drop false starts and repeats ("Lying, mesh lines…" → "mesh lines…"), and leave out noises and off-script talk. Re-transcribe each cut piece to check nothing is clipped. The builder lengthens each shot to fit its line (photos stay up longer; clips lose their speed-up, run on past `t`, slow to 0.5×, and only then hold the last frame), levels the voice to the video's loudness and ducks the music under it. Keep the captions as written: they double as subtitles when the reader's words differ a little.

**Photos:** **centred, with a very subtle centre zoom** (about 4% over the slide; the owner allowed this on 2026-12-12, replacing the fully static rule of 2026-12-05). Use **one zoom direction for the whole video**: every photo zooms in, or every photo zooms out, set once with `"photo_zoom"` in the job file (default `"in"`). Never change direction within a slide, and don't mix directions between slides; a single slide can stay still with `"zoom": "none"`. No panning. When the photo already has the video's orientation (landscape in the main video, portrait in a Short) it is cropped to fill the screen from the centre; only when the orientation differs is it shown whole over a blurred, darkened copy. Set `"fit": true` on a shot only if the centre crop would cut off something important. This applies to Shorts too. Each one stays on screen for at least the time it takes to read the caption (about 16 characters per second, plus a second).

**Clips:**
- **Prefer the video's own orientation** (landscape for the main video, portrait for a Short). Check every clip whose orientation doesn't match. If turning it 90° doesn't hurt the viewing much (overhead shots, close-ups of hands at work, parts on the desk, nothing that obviously looks sideways such as an upright face, readable text or a standing toy), set `"rotate": 90` or `270` so it fills the frame, choosing the direction that puts the toy's head at the top or left. Only clips that would look wrong sideways sit over a blurred, darkened fill (main video) or get a centre crop with `focus` (Shorts). The owner asked for this on 2026-12-05 and widened it beyond overhead clips on 2026-12-12.
- **Use a short section, not the whole clip.** Pick 6 to 14 seconds of source where the work is in frame and play it at normal speed up to **2×**, or **1.5×** at most for big movements (scrubbing, turning the toy, hand-held shots). Each shot runs about 4 to 8 seconds. Don't speed up whole long clips 5× to 20×; the owner found it too fast to watch (2026-12-07).
- When speeding up, limit the **source** first (`-ss` and `-t` before `-i`), then use `setpts`.

**Demo:**
- Plays at normal speed, **with its own sound** when the sound matters, as when sound was part of the repair.
- Duck the music to about a quarter under it.
- Split it into a few shots so captions can land on the action ("Now it waits...", "...and it jumps!"), with no caption in between.

**Outro:** the last caption is "Thanks for watching, and see you next time for the next repair!"

**Music:** the owner keeps all background music in `Downloads/toy repair/bgm/`. Use the track the owner names. If none is named, use the default café track, `Downloads/toy repair/bgm/Musicas Para O Dia a Dia - Café e Leitura.mp3` (about 2 hours), and say so. Take a random segment of it with `python3 -I scripts/pick-bgm-segment.py --length <video seconds + 5>`. Each Short gets its own pick. The builder does this itself and saves the pick under `bgm` in the job file, so re-renders keep the same music; delete that entry for new music. The music runs under the whole video with a short fade in and a 3.5-second fade out. Put the owner's track in the job as `"music"`: a bare file name is looked up in the job folder, then in the `bgm` folder. When it is shorter than the video, the builder loops it from the top with 3-second crossfades; otherwise it takes a random segment as above. Loudness: about −16 LUFS for the main video, −14 LUFS for Shorts, with a limiter.

**Cuts:** times refer to the **current** picture. After each change, later times move. Keep a per-shot index (`index.json`) so feedback like "the slide at 1:37" maps to a shot.

## 3. Shorts

**One summary Short by default** (owner, 2026-12-12): under 60 seconds, the whole repair in short steps from the broken toy to the finished one, ending on the finished toy with the CTA that sends viewers to the long video. No voiceover in Shorts, even when the main video has one. Make themed Shorts (one technique, one wow moment, a demo) only when the owner asks for them.

- **Frame:** 1080×1920 at 30 fps. Crop each landscape clip to the subject with a per-shot horizontal focus. Show whole landscape photos ("fit") over a blurred fill.
- **Captions:** the same black rounded box, larger text, centred at about y = 1400, which is clear of the Shorts interface.
- **Sound:** music starts at an interesting point in the track. The demo keeps its own sound.
- If the owner already posted a demo Short, don't make another plain demo.

- **Keep the work in the frame.** Landscape clips are cropped to a vertical slice, so set `focus` per shot to where the hands, tool and damage are, checked on frames across the clip, not just the middle.
- **Avoid landscape slides** (a landscape photo or clip shown whole over a blurred fill) unless there is no other way to show the step. Drop the shot or use a portrait/cropped one instead.
- **No separate end slide.** End on the finished toy, with "Watch the full video for every step!" as that slide's caption, and set the main video as the Short's related video.

Check the Short with a contact sheet showing one frame per shot. Look for subjects cropped out of frame or shots that are too zoomed in.

## 4. Thumbnail

Follow [youtube-thumbnail-style-guide.md](youtube-thumbnail-style-guide.md) (Comic Split) and run `scripts/make-youtube-thumbnail.py`.

- Use real photos or sharp video frames.
- **No blurred fill** in thumbnails. If no photo fits, take a frame from the video.
- The before side shows the problem. The after side shows the toy working, with its face visible.
- Save it as `<name>-long-thumbnail.jpg` in `export/`.

## 5. Review and final

- Report: video length, what each Short is for, anything you guessed, and anything not checked. Frames and audio levels are checked, but nobody has watched the video at full speed.
- Files over about 30 MB only open in the desktop app on the Mac. Say so.
- After approval, run `build_main.py --final`.
- `node scripts/compress-video-for-upload.mjs "<file>"` makes a smaller copy, about 5 Mbps at 1080p, if the upload needs one.

## 6. YouTube copy

Draft this in chat and save it to `<name>-youtube-upload-details.md`. The owner uploads.

- **Title:** the problem and the repair, with the shop name.
- **Description:** a short story, then chapters (starting at `0:00`, each at least 10 seconds), then `https://sptoydoctor.com.au/`. Swap in the project page URL once it is live.
- **Hashtags** at the end of the description. YouTube shows the first three above the title.
- **Studio tags** with no `#`.
- **Release plan:** the main video first, then its Shorts, one video every 3 days at 6:30 pm (see the schedule for the pattern). Each Short links to the main video as its related video. Suggest dates and times from [youtube-release-schedule.md](youtube-release-schedule.md), and add each slot there once the owner schedules it.

When the owner sends the links, store `youtubeUrl`, and store `youtubeShortUrl` plus `additionalYoutubeUrls` for the Shorts.

## 7. Website project

Only when the owner asks. Follow the usual project flow: before, WIP and after photos (bench photos or sharp video frames), `config.json`, and status `WIP`. Publish only after `DONE` and `publish <id> to webpage`. Never commit raw video.

---

## Say in chat

| You say | Agent does |
|---------|------------|
| **Create the video for <repair>** | Steps 1 to 4: analysis, main preview, proposed Shorts, thumbnail. |
| **Use this BGM** | Swap the music into the main video and the Shorts. |
| **New music** | Pick another random segment of the default café track and re-render. |
| **Remove the slide at 1:37** | Map the time to a shot through the index, cut it, and re-render. |
| **Render final** | Main video at 1080p. |
| **Prepare them** | YouTube titles, descriptions, tags and release plan. |
| **Add this project** | Website folder with status WIP and the YouTube links. |
| **Compress for YouTube** | `node scripts/compress-video-for-upload.mjs "/path/to/video.mp4"` |
