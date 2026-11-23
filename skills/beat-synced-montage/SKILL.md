---
name: beat-synced-montage
description: >-
  Build a beat-synced video montage from a folder of clips and a music track:
  analyse tempo, beats and energy drops with librosa, extract preview frames,
  plan shots, then cut and stitch with ffmpeg. Use this skill whenever the user
  asks for a music video, beat-matched edit, montage cut to a song, auto-edit of
  clips to music, or wants beat timestamps or energy-drop detection for video
  editing. Trigger it even when the user does not say "beat-synced" but supplies
  footage plus a track and wants an edit.
compatibility: Requires ffmpeg and ffprobe on PATH plus Python 3.10+ with librosa, soundfile and Pillow.
---

# Beat-synced montage

Turn one audio track and a folder of video clips into a short montage whose cuts
land on the beat. The edit is driven by the music, not by fixed clip lengths.

Four things are non-negotiable, and each exists for a reason:

1. **Analyse the actual audio** — never guess the BPM. Cuts that are 30 ms off
   read as sloppy even when the shot selection is good.
2. **Look at frames from every clip before planning** — filenames say nothing
   about content, focus or framing. Text-only planning produces black frames,
   empty shots and badly cropped subjects.
3. **Snap every cut to the detected beat grid** — the bundled renderer does this
   from absolute frame numbers, so error cannot accumulate over a long edit.
4. **Watch the rendered result before calling it done** — extract one frame per
   shot and inspect it. Encoding can expose crops and dark shots that looked
   fine in the plan.

## Environment

Work in the project directory that holds the footage and track. Create a venv
there if one is not already active, and install the bundled requirements.

Set `SKILL_DIR` to the folder containing this SKILL.md.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r "$SKILL_DIR/scripts/requirements.txt"
```

On Windows use `.venv\Scripts\python` instead of `.venv/bin/python`; in
PowerShell set `$env:SKILL_DIR`. Confirm `ffmpeg -version` and
`ffprobe -version` work before starting.

## Step 1 — Inventory the inputs

- Find the audio file and all video clips. If there is more than one plausible
  track, ask which one; the music defines the edit.
- Check clip durations and orientations with `ffprobe`. Choose the canvas from
  the orientation most clips share (vertical 1080x1920, landscape 1920x1080).
  State the choice briefly; ask only if the footage is evenly split or the user
  gave a delivery target.
- Default to 30 fps unless the user asks for 24/25/60. Mixed frame rates are
  normal and the renderer normalises them.

## Step 2 — Analyse the track

```bash
.venv/bin/python "$SKILL_DIR/scripts/analyze_audio.py" song.mp3 --out analysis.json
```

The script writes tempo, beat grid, per-beat relative energy, and sustained
energy drops/rises. It smooths RMS over roughly half a second first: raw RMS
dips on every kick decay, and treating those as "drops" leads to a cut on every
drum hit. A real drop is a change in arrangement that lasts.

Read `analysis.json` and tell the user the BPM, beat count and drop times. Use
`energy_drops` for big visual changes and `beat_energy` to decide where the edit
should breathe.

## Step 3 — Preview every clip

```bash
.venv/bin/python "$SKILL_DIR/scripts/extract_previews.py" clips/ --out previews
```

This writes one labelled contact sheet per clip plus `previews/manifest.json`
with durations, dimensions and sampled timestamps. **Open every sheet with the
image tool and actually look at it.** Then build a short shot inventory:

- what each clip shows and whether it is a wide, medium or close shot;
- orientation and where the subject sits horizontally (for crop focus);
- two or three usable in-points per clip, chosen for motion and focus;
- which shots are dark, static, empty or visually weak.

See `references/edit-planning.md` for the inventory template and selection
guidance.

## Step 4 — Plan the edit as an EDL

Write `edl.json` in the project directory. Paths inside it are resolved relative
to the EDL file, which keeps the project portable. The example below is
abbreviated — include one segment per shot, not just three.

```json
{
  "audio": "song.mp3",
  "analysis": "analysis.json",
  "width": 1080,
  "height": 1920,
  "fps": 30,
  "fit": "crop",
  "grade": "eq=contrast=1.04:saturation=1.10",
  "fade_in": 0.25,
  "fade_out": 0.7,
  "segments": [
    {"source": "clips/opening.mp4", "in": 0.2, "beats": 1, "focus": 0.5},
    {"source": "clips/detail.mp4", "in": 3.4, "beats": 2, "focus": 0.45},
    {"source": "clips/finale.mp4", "in": 6.0, "beats": 1, "focus": 0.55}
  ]
}
```

How the timeline works:

- The grid starts at 0 s (a beat within the opening 0.12 s is treated as the
  start), then uses each detected beat time. Each segment consumes `beats` beat
  intervals; the final segment always runs to the end of the track, so it
  carries the outro and fade.
- `beats` is an integer. One beat per shot in loud sections, two to four in a
  breakdown. Do not invent sub-beat divisions.
- `in` is the source in-point in seconds. The segment length comes from the
  beat grid, so validate `in + length` against the clip duration; the renderer
  refuses segments that overrun.
- `focus` is the horizontal crop centre (0 = left, 0.5 = centre, 1 = right).
  It only matters when the clip is wider than the canvas.
- `fit` can be `"crop"` (fill the frame, punchier) or `"pad"` (blurred
  background, preserves wide establishing shots). It can also be set per
  segment.
- `grade` is any ffmpeg video filter chain. Keep it subtle; it exists to make
  mixed day/night or camera footage feel like one piece.

Planning rules that reliably produce a good cut:

- Open on the strongest image, not a title card or a slow fade-in.
- On an energy drop, change visual idea: at the drop itself, cut to a calmer
  subject or a wider shot and hold it for two beats.
- When energy returns, resume one-beat cuts and put the biggest motion shot on
  the first beat after the rise.
- Vary shot scale — wide, medium, close — and never use the same source twice
  in a row unless it is a deliberate match cut.
- Choose in-points where motion is already happening; do not start on a static
  first frame.

## Step 5 — Render and verify

Dry-run first. It prints the cut table and the exact ffmpeg command without
encoding anything.

```bash
.venv/bin/python "$SKILL_DIR/scripts/render_montage.py" --edl edl.json --out montage.mp4 --dry-run
.venv/bin/python "$SKILL_DIR/scripts/render_montage.py" --edl edl.json --out montage.mp4
```

The renderer normalises every source to the canvas, cuts exact frame counts,
concatenates the shots, applies the grade and fades, and muxes the original
track. It prints one row per cut with start, end, length and source in-point.

Verify before reporting success:

```bash
ffprobe -v error -show_entries format=duration,size \
  -show_entries stream=codec_name,width,height,r_frame_rate \
  -of default=nw=1 montage.mp4
ffmpeg -v error -i montage.mp4 -f null -
```

Then extract the midpoint of every shot into a sheet and view it:

```bash
.venv/bin/python "$SKILL_DIR/scripts/verify_output.py" \
  --edl edl.json --video montage.mp4 --out previews/output_sheet.jpg
```

Look for black or near-black frames, subjects cut off by the crop, repeated
shots, and a final shot that ends before the music. Fix `in`, `focus` or `fit`
and re-render; do not hand-patch timestamps.

## Bundled scripts

| Script | Purpose |
| --- | --- |
| `scripts/analyze_audio.py` | Tempo, beat grid, per-beat energy, sustained energy drops/rises |
| `scripts/extract_previews.py` | Contact sheet per clip plus `manifest.json` |
| `scripts/render_montage.py` | Beat-snapped cut/stitch, grade, fades, audio mux |
| `scripts/verify_output.py` | Contact sheet of every rendered shot for QA |

All scripts accept `--help`. They are deliberately deterministic: the creative
choices belong in the EDL, not in the code.

## Practical limits

The renderer opens one decoder per segment. That is fast and simple for the
short-form edits this skill targets (roughly 10–60 s, up to about 80 cuts). For
a multi-minute track, render it in sections with separate EDLs and concatenate
the results, or reduce the cut count.

## Common failure modes

- **Every kick treated as a drop** — use the smoothed `energy_drops`, not raw
  RMS minima.
- **Black or empty shots** — caused by planning from filenames. Always view the
  preview sheets and choose in-points from what you saw.
- **Subject cropped out** — inspect landscape clips at the chosen in-point and
  set `focus`, or use `fit: "pad"`.
- **Cuts drift off the beat** — do not calculate timestamps by hand; let the
  renderer derive them from `analysis.json`.
- **Video shorter than audio** — the final shot must exist in the EDL; it is
  automatically extended to the track end.

Read `references/edit-planning.md` before planning a longer or more narrative
edit.
