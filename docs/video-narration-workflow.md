# Repair video workflow

How to turn phone clips and photos of a repair into a main YouTube video, a few vertical Shorts and a thumbnail, then the YouTube copy and a website project.

**Each repair is different.** Clip choice, length, speed, cuts and captions are decided for that job. Do not copy another video's timestamps, shots or music treatment. An older job file is a toolbox, not a template.

**This guide is the one place for the video rules.** The Claude skill `.claude/skills/repair-video/SKILL.md` and the Cursor rule only point here. When the owner gives feedback that should apply to every future video, add it here with the date.

**Do not commit raw video** to this repo. Keep clips and exports in the job's folder (Downloads or USB); build scripts and job files go in `scripts/video/`. Only story stills and `config.json` come into `projects/` when a website project is added.

---

## The usual sequence

1. **Analyse** every clip and photo. Say what each one shows, and ask about anything unclear.
2. **Storyboard** (a small picture of every shot). Review it yourself, fix it, then show the owner. Nothing slow is rendered before this is right.
3. **Main video preview** at 960×540, with captions and music, plus **thumbnail options** A/B/C.
4. The owner reviews. Fix what they flag, then render the **main video final** at 1080p.
5. **YouTube copy** (title, description, tags). The owner uploads and picks the date.
6. **One summary Short**, when the owner asks for it.
7. When they send the links, **update or add the website project**, and publish only after a preview and a clear yes.

---

## Where the files live

**The job folder is temporary.** Once all its videos are on YouTube and the repo project exists, the owner deletes it to save space (owner, 2026-12-29). A missing folder is normal, not a problem to report, unless the owner asks to change that video; then ask them to restore it.

**So anything worth keeping goes in this repo as soon as it is made**, never only in the job folder, a temporary folder or one chat:

- new or changed scripts: `scripts/video/`
- shot lists: `scripts/video/jobs/<name>.json`
- YouTube titles, descriptions and tags: `youtube.md` in the project folder (section 6)
- new techniques and owner feedback: this guide
- how Claude should start and run the work: `.claude/skills/repair-video/`

At the end of each video, check that nothing new was left out, and ask the owner to approve a commit.

```
scripts/video/build_repair_video.py   # renders main, Shorts and shot sheets from a job file
scripts/video/jobs/<name>.json        # one per repair: folder, shot list, captions, music picks
```

```bash
python3 -I scripts/video/build_repair_video.py <name> storyboard main|N  # small picture of every shot, first
python3 -I scripts/video/build_repair_video.py <name> main            # 960x540 preview
python3 -I scripts/video/build_repair_video.py <name> main --final    # 1920x1080
python3 -I scripts/video/build_repair_video.py <name> shorts [--only N]
python3 -I scripts/video/build_repair_video.py <name> sheet main|N    # one frame per shot
python3 -I scripts/video/build_repair_video.py <name> sound [--final] # main video: new music or levels only, picture kept
python3 -I scripts/video/build_repair_video.py <name> srt             # write the caption files again
```

Every job and shot option (`split`, `crop`, `pan`, `move`, `grade`, `blur`, `soft`, `level`, `duck`, `badge_y` and so on) is explained at the top of `build_repair_video.py`. Read that before writing a job file. Add a missing feature to the builder as a new option instead of writing a separate script for one job.

**Helper scripts** in `scripts/video/`:

| Script | Use it to |
|--------|-----------|
| `motion_focus.py` | find the busiest part of long clips and where to crop it |
| `plan_cuts.py`, `sharpness.py` | pick sharp, active sections and avoid blurry ones |
| `steady_sections.py` | find the sharp, steady sections of many long painting clips, with the part's position (run without `-I`) |
| `smooth_object.py` | camera path smoothing for a shot's `glide`; tried and not wanted (2026-12-30) |
| `tool_sounds.py` | clean and turn up the clips' own clicks and snips; the builder runs it for `tool_sound` |
| `follow_part.py` | hold the part being painted still on the screen; the builder runs it for a shot's `follow` |
| `quick_preview.py` | a 640x360, 20 fps preview made from the storyboard's saved shots: the fastest way to check story, captions and pace (owner asked for speed over quality, 2026-12-30) |
| `blur_behind.py` | blur papers or photos on the wall behind a moving toy (run without `-I`) |
| `song_offset.py` | check whether two recordings of the same song can be joined (run without `-I`) |
| `read_captions.py` | make an `.srt` from an old video that has no job file |
| `render_stl.py` | show a 3D-printed part slowly turning |

`armatron_demo.py`, `coupe_short.py` and `focus_blur_test.py` were made for one job each. Don't start a new video from them.

The job folder holds only the raw material and the renders:

```
toy repair/<this repair>/
  IMG_* / VID_*                       # phone photos and clips
  *.mp3                               # (optional) music for this job only
  narrative*.m4a                      # voiceover, only if the owner records one
  export/
    <name>-main-preview.mp4           # 960x540 review copy (+ .index.json per-shot times)
    <name>-main-final.mp4             # 1920x1080 upload copy
    *.srt                             # captions, one beside each video, for YouTube Studio > Subtitles
    <name>-long-thumbnail.jpg         # Comic Split thumbnail
    shorts/<name>-short-N-<slug>.mp4  # 1080x1920 Shorts
```

The builder deletes its working files when it ends, and saved shots after a week without use. A build that is stopped halfway can leave a `repairvid-…` folder in the Mac's temporary folder.

ffmpeg and ffprobe live in `~/.local/bin`. Always pass **`-nostdin`** in loops, or ffmpeg eats the loop's input. In zsh, a glob with no matches aborts the whole command line, so list files explicitly.

---

## 1. Analyse the material

- Probe every clip for length, size, **rotation metadata** and audio.
- Make contact sheets: photos by capture time, and frames from each clip (about 16 per clip).
- **The owner's repair order comes first.** Capture times in the filenames help sort the material, but follow the order the owner describes when they differ, and tell them where they do (owner, 2026-12-29: the bear's wash photos were taken before the circuit check, but the wash belongs after the new brain was tested). A photo taken later may show an earlier fault more clearly; that is fine.
- Match the footage to the owner's description of the repair. Say what each clip shows, and ask about anything you had to guess, such as a tool, a liquid or which part was replaced.
- Find the **demo clip**: the finished toy working, played through at normal speed. Note when the action happens in it.
- Don't guess product names, materials or claims in a caption (an epoxy type, "only sold in Australia"). Ask, or leave them out.
- Check every frame you plan to use for **customer details** (postage labels, names, phone numbers, addresses, handwritten notes, letters), **faces, children and family photos**, **certificates, papers and lanyards**, and for **computer, laptop or phone screens that are switched on**, even at the edge of the frame or for a moment. Check frames across the whole shot, not just the middle. Blur them with the shot's `blur` boxes (`[x0, y0, x1, y1]` fractions of the output frame, sized to cover everywhere the screen moves), crop them out, or leave the shot out. Screens that are off (black) are fine. The owner asked for this on 2026-12-06.

## 2. Main video

**Frame:** 1920×1080 at 30 fps for the final, 960×540 for the preview.

**Opening:** a before/after `split` slide at 0:00, then introduce the toy (what it is, how old, what it should do) before the repair starts. Only the two pictures zoom in; the dividing line and the BEFORE/AFTER labels stay still (owner, 2026-12-30; the builder does this). Take both pictures from iPhone clips or photos with a similar pose and angle, so the colours match.

**Story:** arrival and what's wrong, the cause, the repair in order, reassembly, then the demo. Cover the whole repair, not only the first clips.

**Captions, not voiceover, by default.** One descriptive sentence per shot, in a black rounded box at about 60% opacity, with white Arial Rounded Bold text. The box is bottom centre, at most two lines, and fades in and out with its shot. Don't use step titles unless the owner asks. If the owner records a voiceover instead, place each line on its picture and keep the voice clearly louder than the music.

**Voiceover recorded over the preview** (first done 2026-12-12 for the antique doll): the reader watches the preview slowed down (for example 0.5×) and reads each caption as it appears, so line *n* starts a second or so after `shot start × slowdown` in the recording. Transcribe it with faster-whisper (the `base` model is cached; `python3 -I`, `word_timestamps=True`) and find each line's exact start and end from the waveform's silences, since Whisper's word times drift at line edges. Put the pieces on each shot as `"vo": [[start, end], ...]` and set `"voiceover"` in the job. Split a line into pieces to drop false starts and repeats ("Lying, mesh lines…" → "mesh lines…"), and leave out noises and off-script talk. Re-transcribe each cut piece to check nothing is clipped. The builder lengthens each shot to fit its line (photos stay up longer; clips lose their speed-up, run on past `t`, slow to 0.5×, and only then hold the last frame), levels the voice to the video's loudness and ducks the music under it. Keep the captions as written: they double as subtitles when the reader's words differ a little.

**Photos:** **centred, with a very subtle centre zoom** (about 8% over the slide since 2026-12-28, when the owner asked for a bit more than the earlier 4%). Use **one zoom direction for the whole video**: every photo zooms in, or every photo zooms out, set once with `"photo_zoom"` in the job file (default `"in"`). Never change direction within a slide, and don't mix directions between slides; a single slide can stay still with `"zoom": "none"`. Limits for long videos are in Camera and pace. When the photo already has the video's orientation (landscape in the main video, portrait in a Short) it is cropped to fill the screen from the centre; only when the orientation differs is it shown whole over a blurred, darkened copy. Set `"fit": true` on a shot only if the centre crop would cut off something important. This applies to Shorts too. Each one stays on screen for at least the time it takes to read the caption (about 16 characters per second, plus a second).

**Clips:**
- **Prefer the video's own orientation** (landscape for the main video, portrait for a Short). Check every clip whose orientation doesn't match. If turning it 90° doesn't hurt the viewing much (overhead shots, close-ups of hands at work, parts on the desk, nothing that obviously looks sideways such as an upright face, readable text or a standing toy), set `"rotate": 90` or `270` so it fills the frame, choosing the direction that puts the toy's head at the top or left. Only clips that would look wrong sideways sit over a blurred, darkened fill (main video) or get a centre crop with `focus` (Shorts). The owner asked for this on 2026-12-05 and widened it beyond overhead clips on 2026-12-12.
- **Use a short section, not the whole clip.** Pick 6 to 14 seconds of source where the work is in frame and play it at normal speed up to **2×**, or **1.5×** at most for big movements (scrubbing, turning the toy, hand-held shots). Each shot runs about 4 to 8 seconds. Don't speed up whole long clips 5× to 20×; the owner found it too fast to watch (2026-12-07).
- **Leave out** blurry or shaky shots, shots where nothing happens, and people talking in the background (`sound_t` keeps only the first seconds of a clip's sound).
- **No warping.** Never bend or reshape the toy to match a before/after cut; the owner said it doesn't look authentic (2026-12-27). Use crop, zoom, a small rotation and a simple wipe.
- Soft cross-fades between shots: `"dissolve": 0.5`.
- When speeding up, limit the **source** first (`-ss` and `-t` before `-i`), then use `setpts`.

**Camera and pace** (owner, 2026-12-29: "use a more professional camera usage"). First used for the Chantilly Lane bear, `jobs/chantilly-hope.json`:
- **Write the story first**: why the toy matters (in general words only: no death, illness or family details about the customer, owner 2026-12-29), the false hope, the low point, the turn, the payoff. Then choose shots for it.
- **Change the shot size.** Go wide, medium, close-up through a scene. Avoid the same framing twice in a row, except for a match cut.
- **Keep the camera gentle, but not flat.** On the bear video the owner found 25 to 70% zooms dizzying, then 5% with still clips too subtle (2026-12-29). The middle setting is the one they approved: photos zoom up to 15% or glide up to 20% of the frame, clips up to 8%, always slow and eased. Hold still for bad news and match cuts. Get variety from shot sizes too. Push in only, except for one slow zoom-out as the finale (owner's request).
- **Finale:** when a toy sings, play the whole song. For the last third, zoom out slowly to the full body and hold until it ends. For an upright clip with a plain background, `extend` fills the landscape frame and fades the sides into shadow. Two recordings of the same song can be joined if they run at the same speed: measure the time difference with `song_offset.py` first.
- **Vary the length:** about 4.5 to 8.5 seconds a shot, up to 10 when the toy performs, with some shots left without a caption.
- **One subject at a time.** Use `soft` to blur a busy workbench behind it. Strength: `soft_blur` about 9 with a medium oval around the subject (used in the approved final). On the bear video, 7 with a wide oval barely showed and 15 with a tight oval was too strong (owner, 2026-12-29). Keep it to a few close shots, and check that the subject and the working hands stay sharp. Place the toy off-centre when there is clean wall beside it.
- **iPhone HDR clips** (ffprobe shows `arib-std-b67`) look washed out and turn red into orange. Set `"hdr": true`: macOS converts them to the colours the phone shows. **No colour filter on top** (`grade`), and leave photos as shot; the owner asked for the filter to be removed on Sinanju part 3 (2026-12-30).
- **Shaky hand-held clips:** `"stabilise": true`. It took out about 70% of the jerk on the Sinanju clips.
- **Painting and other hand work:** keep the part and the brush point as still as possible, sharp, and about the same size from shot to shot (owner, 2026-12-30). Find sections with `steady_sections.py`, then set `"follow": [x, y, 1.4]` (1.25 when the part is turned to show it). On the long Sinanju video this cut the usual drift from about 4.5% of the picture to 1%. Leave out blurry shots.
- **Match cut:** the before face, then the finished face, at the same size and place in the frame. Use crops only.
- **Colour:** `grade` only takes the yellow or dimness out of workshop shots. Leave before and finished-toy shots as filmed.
- **Keep the same music between previews.** The random pick is saved in the job file's `bgm`. If a script rewrites the job file, set `music` to that track, or the next build picks a new one (this happened on 2026-12-29).
- **A song in several shots:** start each shot's `ss` one dissolve before the previous one ends, so the song runs on without a jump.
- Cropping far into a 1080p clip gets soft. Keep a landscape box at least about 0.4 wide.

**Calm restoration style: tried on Sinanju, not the default** (owner, 2026-12-30). The owner compared a full preview (`jobs/sinanju-recut.json`) with the original and kept the original. **For now, make every future video in the previous relaxing style** (as in `jobs/sinanju-long.json`), from intro to ending. Notes from the trial:
- **Intro and working scenes:** the original style is better. Keep its longer shots and soft fades; don't switch to many short hard cuts unless the owner asks.
- **Reveal:** the owner liked the new one better, but it is not the default. Offer it as an option at the storyboard: a full second of black first (`black`), fade up, then slow, calm shots with a simple soft fade between them, and the music a little louder. No unpainted "before" shot and no speed in/out. Close-ups go on the front, low enough to show the face and chest, never on the back.
- **No smooth path:** don't use `glide` (camera path smoothing around the toy), in the reveal or anywhere else.
- **Sound:** never add made-up tool sounds; they sounded fake. If tool sounds are wanted, use only the clips' own, cleaned and turned up (`tool_sound`), and check that nobody talks in the shot.
- **Keep shots authentic:** never darken, replace or restyle the background. No black bars. Captions keep the usual black box.
- **Good footage matters more than editing.** The owner plans to film more still shots for future videos. Filming tips that help the edit most:
  - Phone on a stand, focus and exposure locked, 4K if there is space (a close crop from 1080p goes soft).
  - Film each step twice, wide and then close, and hold still for about 10 seconds each time.
  - Keep the part in the middle of the frame, with the brush hand not covering it.
  - For the reveal: a turntable or a still phone, not a hand-held walk around the toy.
  - Don't talk while clicking parts together, and keep the phone close if the sound matters.

**Demo:**
- Plays at normal speed, **with its own sound** when the sound matters, as when sound was part of the repair.
- Duck the music to about a quarter under it. When the toy talks or sings, its voice must not be covered: use `"duck": 0.9` or `1`, and a lower `music_level` (−5 worked for Santa Homer).
- Split it into a few shots so captions can land on the action ("Now it waits...", "...and it jumps!"), with no caption in between.

**Ending** (owner, 2026-12-29): after the demo, say in general words how happy the owner was and that the toy can stay with the family for years to come. Use **video clips, not photos**, for these last shots, each with a different framing or background, so the toy keeps moving gently to the end. If the toy sings in them, leave its sound off.

**Outro:** the last caption is "Please subscribe to follow more of our toy repairs." (owner, 2026-12-27)

**Music:** the owner keeps all background music in `Downloads/toy repair/bgm/`. Use only those tracks, never copyrighted music from elsewhere. Use the track the owner names. If none is named, leave `"music"` out: the builder picks a random track from `bgm/cafe` (owner, 2026-12-28) and, when the track is long, a random starting point. Say which track was picked. Each Short gets its own pick. The builder saves the pick under `bgm` in the job file, so re-renders keep the same music; delete that entry for new music. The music runs under the whole video with a short fade in and a 3.5-second fade out. Put the owner's track in the job as `"music"`: a bare file name is looked up in the job folder, then in the `bgm` folder and its subfolders (`cafe`, `military`, `rock`). When it is shorter than the video, the builder loops it from the top with 3-second crossfades; otherwise it takes a random segment as above. Loudness: about −16 LUFS for the main video, −14 LUFS for Shorts, with a limiter.

**Cuts:** times refer to the **current** picture. After each change, later times move. Keep a per-shot index (`index.json`) so feedback like "the slide at 1:37" maps to a shot.

## 3. Shorts

### Making a Short, step by step

This is the default for every new Short (owner, 2026-12-28). Do it all without waiting to be told each part.

1. **Look at everything.** Contact sheet of all photos, plus one frame per second of each clip. Match them to the owner's story and list anything guessed.
2. **Storyboard first.** Write `scripts/video/jobs/<name>.json`, then run `build_repair_video.py <name> storyboard 1`. It draws every shot small, with its real crop and caption, in well under a minute.
3. **Review the storyboard yourself**, fix it and draw it again until nothing is left to fix:
   - the action (hands, needle, tool) is in the frame; with no action, the object is
   - the caption hides nothing important (move the crop first; `caption_y` only if that fails)
   - no blurry or shaky shot, no thumb in the way, nothing upside down or tilted
   - mess, cables, bags and clutter cropped away; no names, phone numbers, screens, faces or family photos
   - the story runs in order: the toy, what is wrong, each repair step, the finished toy
4. **Build it** with `shorts`. The music is a random track from `bgm/cafe` unless the owner names one.
5. **Check the result:** frames from every shot, length, size, sound level, private details. Say that nobody has listened to it.
6. **Hand over** the video, the `.srt`, thumbnail options A/B/C, and the title, description and tags (with the website link).

**Look and pace** (defaults, unless the owner asks for another theme):

- Calm and relaxed, no rush: about 5 to 6 seconds per shot, 0.6 s cross-fades (`"dissolve": 0.6`), over 2 minutes is fine, always under 3.
- Close-up crops of the damage and the work.
- Photos zoom slowly towards the centre, all in the same direction. The owner asked for it to be a bit more dramatic than before (2026-12-28): 8 to 9% over a slide, about 12% on the damage, 4 to 6% on wide or finished-toy shots (was 3 to 4%).
- Clips near normal speed. Focus blur (`soft`) and levelling (`level`) only where they help.

### Rules

**One summary Short by default** (owner, 2026-12-12): the whole repair in short steps from the broken toy to the finished one, ending on the finished toy with a CTA ("Subscribe for more toy repairs!", or the long video if there is one). No voiceover in Shorts, even when the main video has one. Make themed Shorts (one technique, one wow moment, a demo) only when the owner asks for them.

- **Frame:** 1080×1920 at 30 fps. Crop each landscape clip to the subject with a per-shot horizontal focus. Show whole landscape photos ("fit") over a blurred fill.
- **Few captions in assembly Shorts:** a title, "All done!" and the closing lines are enough. Don't describe each step when the picture already shows it (owner, 2026-12-29).
- **Captions:** the same black rounded box, larger text, centred at about y = 1400, which is clear of the Shorts interface.
- **Big words on the picture** (`big`) are only for something like countdown numbers. Greetings and messages stay normal captions, so the toy stays in view (owner, 2026-12-30, New Year Short: `jobs/times-tower-2027.json`).
- **Sound:** music starts at an interesting point in the track. The demo keeps its own sound.
- If the owner already posted a demo Short, don't make another plain demo.

- **Keep the work in the frame.** Landscape clips are cropped to a vertical slice, so set `focus` per shot to where the hands, tool and damage are, checked on frames across the clip, not just the middle. Centre on the part being worked on first, then the brush or tool tip, and the hand last (owner, 2026-12-17). A thumb filling the frame is the thing to avoid.
- **No landscape shots** (a landscape photo or clip shown whole, over a blurred, black or shaded fill). Crop it to cover the whole screen or drop it, even when the crop cuts off a rifle or a wing tip (owner, 2026-12-29, about a turntable spin).
- **No separate end slide.** End on the finished toy, with "Watch the full video for every step!" as that slide's caption when there is a long video (and set it as the Short's related video), or "Subscribe for more toy repairs!" when there isn't.

Check the Short with a contact sheet showing one frame per shot. Look for subjects cropped out of frame or shots that are too zoomed in.

## 4. Thumbnail

Follow [youtube-thumbnail-style-guide.md](youtube-thumbnail-style-guide.md) (Comic Split) and run `scripts/make-youtube-thumbnail.py`.

- Use real photos or sharp video frames.
- **No blurred fill** in thumbnails. If no photo fits, take a frame from the video.
- The before side shows the problem. The after side shows the toy working, with its face visible.
- Offer options A/B/C, and save the chosen one as `<name>-long-thumbnail.jpg` in `export/`.
- Shorts use one full-frame work photo with a title and no split. Leave the title at its default height.

## 5. Review and final

- Report: video length, what each Short is for, anything you guessed, and anything not checked. Frames and audio levels are checked, but nobody has watched the video at full speed.
- **For feedback on a preview,** send a phone copy under 30 MB as well: `-vf scale=-2:480 -crf 27` fits about 8 minutes. Say that it is low resolution. Bigger files only open in the desktop app on the Mac.
- After each round, say which shots moved, because shot numbers and times change.
- After approval, run `build_repair_video.py <name> main --final`. It takes about 6 minutes per minute of video: the 8-minute bear took 48 minutes, a two-minute Short about 10. Run it in the background, and make the thumbnails and YouTube text meanwhile.
- **Check every finished file** (the upload copy ends in `-main-final`, not the preview): size and length, a frame sheet, no black frames or silent gaps, loudness and peak, the `.srt` line count, and private details once more.
- `node scripts/compress-video-for-upload.mjs "<file>"` makes a smaller copy, about 5 Mbps at 1080p, if the upload needs one.

## 6. YouTube copy

Draft this in chat and save it in the repo (owner, 2026-12-29). The owner uploads.

- **With a repo project:** `projects/<id> - <name>/youtube.md`. One section per video, with the link, title, description and tags. See `projects/0147 - Vintage rubber Noddy crack repair and full repaint/youtube.md`.
- **No project yet:** `docs/youtube-text/<name>.md`. Move it into the project folder as `youtube.md` when the project is created.
- When the owner sends a link, add it, and compare the title with the live one: the owner often changes it when uploading. Match several Shorts by their titles, not by the order of the links.
- Only text that viewers can see goes in this file, because the repo is public: no customer details, folder paths or release plans.

What to write:

- **Title:** the toy, the problem and the repair, ending in `| Toy Doctor`. At most 100 characters. Use "Toy Doctor" in titles and tags, never "Shailer Park Toy Doctor".
- **Description:** a short story, then chapters (starting at `0:00`, each at least 10 seconds), then `https://sptoydoctor.com.au/`. Swap in the project page URL once it is live.
- **Hashtags** at the end of the description. YouTube shows the first three above the title.
- **Studio tags** with no `#`, at most 500 characters in total (a tag with spaces counts two extra). For a toy or Gunpla **from Japan**, add its real Japanese and Chinese names after the English tags, Traditional Chinese first (owner, 2026-12-28). Other toys stay English only.
- **Files to upload:** list the video, the thumbnail and the `.srt`.
- **A toy that plays a real song** may get a copyright claim, more likely with the whole song. YouTube gives no safe number of seconds. Tell the owner to look at the "Checks" step when uploading.
- **Related video:** a Short links to the full video when there is one.
- **Dates:** the owner sets them: long videos on Sundays at 4:00 am, Shorts on Mondays and Thursdays at 4:00 am, when YouTube's statistics show the most viewers (since 2026-12-29). Don't suggest dates or update the old schedule file.
- A toy whose name could be misread goes in quotation marks, such as “My Pal 2”.

When the owner sends the links, store `youtubeUrl`, `youtubeShortUrl` for the Short, and any other videos in `additionalYoutubeUrls`. The newest full video goes first on the page. A link may still be private when it arrives; say so.

**When a new video replaces an old one:** ask whether the old one stays up. If the owner deletes it, remove it from `youtube.md`, from `config.json` and `index.html` in the project folder, and from the saved Short description, then remind the owner to change the Short's description on YouTube too. Check that the page tells the repair in the same order as the new video.

## 7. Website project

Only when the owner asks. Follow the usual project flow: before, WIP and after photos (bench photos or sharp video frames), `config.json`, and status `WIP`. Publish only after `DONE` and `publish <id> to webpage`. Never commit raw video.

---

## Say in chat

| You say | Agent does |
|---------|------------|
| **Create the video for <repair>** | Steps 1 to 3: analysis, storyboard, main preview, thumbnail options. |
| **Create a Short from <folder>** | The step-by-step list in section 3: storyboard, self-review, build, checks, thumbnails, upload text. |
| **Use this BGM** | Swap the music into the main video and the Shorts. |
| **New music** | Delete the saved `bgm` pick and re-render: another random café track. |
| **Remove the slide at 1:37** | Map the time to a shot through the index, cut it, and re-render. |
| **Render final** | Main video at 1080p. |
| **Prepare them** | YouTube title, description, chapters and tags. |
| **Add this project** | Website folder with status WIP and the YouTube links. |
| **Compress for YouTube** | `node scripts/compress-video-for-upload.mjs "/path/to/video.mp4"` |
