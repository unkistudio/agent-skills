# Edit planning for beat-synced montages

Read this when choosing shots or writing a non-trivial EDL. The scripts handle
timing and encoding; this document is about the decisions that make the cut feel
intentional.

## 1. Build a shot inventory first

For every clip, record:

| Field | What to note |
| --- | --- |
| Content | Subject, action, setting |
| Scale | Wide / medium / close / detail |
| Orientation | Portrait, landscape, square |
| Subject position | Left / centre / right, useful for `focus` |
| Candidate in-points | 2–3 timestamps where motion and focus are good |
| Energy | Calm, steady, fast, chaotic |
| Quality notes | Dark, shaky, soft focus, empty frame |

Use the contact sheets and `previews/manifest.json`. If a candidate in-point is
unclear, extract extra frames around it before committing. A shot that is
beautiful at 10% of the clip may be black at the in-point you chose.

## 2. Map the music to a visual rhythm

At 120 BPM one beat is 0.5 s; at 90 BPM it is 0.67 s; at 150 BPM it is 0.4 s.
One-beat cuts therefore tend to fall in the 0.4–0.7 s range, which is why they
feel fast but readable.

| Section | Typical cut length | Visual treatment |
| --- | --- | --- |
| Intro / first impact | 1 beat | Strongest image, immediate motion |
| Main groove | 1 beat, occasional 2 | Alternate wide, medium, close |
| Build | 1 beat, shortening | Increase motion and shot scale changes |
| Breakdown / drop-out | 2–4 beats | Hold a face, detail or wide shot; let it breathe |
| Energy return | 1 beat | Biggest motion shot lands on the first beat back |
| Outro / fade | 1 shot to the end | Resolve the story; fade with the track |

Do not cut on every beat for the entire track. Constant one-beat cutting
flattens the arrangement; the holds are what make the fast sections feel fast.

## 3. Shape a short narrative

Even a 15-second montage benefits from a shape:

- **Cold open** — start on the most striking frame, not a fade or a logo.
- **Establish** — one or two wides tell the viewer where they are.
- **Turn** — the breakdown is a change of subject scale or mood, not just a
  slower cut.
- **Payoff** — the energy return gets the biggest action, reaction or reveal.
- **Close** — hold the final shot through the fade; avoid ending on a random
  mid-action frame.

Bookending (opening and closing on the same subject or location) is a cheap,
effective way to make a short edit feel complete. Reusing a source is fine when
the repetition is deliberate; avoid accidental back-to-back repeats.

## 4. Choose in-points that cut well

- Start slightly before the peak of the action so the shot has momentum.
- Avoid the first and last 0.2 s of a clip: focus hunting, camera handling and
  fades live there.
- Prefer shots where the subject is already moving in a consistent direction;
  matching direction across cuts reads smoothly.
- On a fast beat, a close-up with strong motion is more effective than a wide
  shot with tiny movement.
- On a held beat, a wide or a still face gives the eye time to land.
- Check that the chosen in-point plus the beat-derived length stays inside the
  clip; the renderer rejects overruns.

## 5. Framing and mixed orientations

Choose the canvas from the dominant orientation of the footage. Vertical
social edits are usually 1080x1920; landscape is 1920x1080.

- `fit: "crop"` fills the canvas. It is punchy and keeps the frame clean, but a
  landscape clip loses its left and right thirds. Check where the subject sits
  at the chosen in-point and set `focus` accordingly (0 left, 0.5 centre,
  1 right).
- `fit: "pad"` keeps the whole frame over a blurred, filled background. Use it
  for wide establishing shots where cropping would destroy the composition.
- Mixing fits is allowed per segment; keep it consistent within a section so
  the change does not read as an accident.
- If day and night footage are mixed, a subtle grade (`eq=contrast=1.04:
  saturation=1.10`) helps unify them. Do not over-grade; crushed blacks hide
  the detail you selected.
- HDR or 10-bit sources can look washed out in the default SDR output. Convert
  them first or add an explicit tonemap in `grade`, then check the first render
  before cutting the whole edit.

## 6. Timing details

The renderer converts each beat boundary to an absolute frame number and cuts
exact frame counts. It does not accumulate durations, so a 60-second edit cannot
drift even though each cut is rounded to the nearest frame. Keep the following
in mind:

- Never hand-calculate cut timestamps; edit `beats` in the EDL instead.
- A frame at 30 fps is 33 ms. One frame of rounding is inaudible; hand-fixing
  is unnecessary and usually makes it worse.
- The final segment always runs to the end of the track, so it carries the
  outro. Give it a shot worth holding.
- The audio is muxed from the original file, not regenerated from beats.
- Fades are applied to the concatenated picture, not per shot.

## 7. Quality check

Render, then verify:

1. `ffprobe` reports the expected duration, canvas, frame rate and audio codec.
2. A full decode (`ffmpeg -v error -i out.mp4 -f null -`) returns no errors.
3. Run `scripts/verify_output.py` and look at the sheet it produces:
   - no black or near-black frames;
   - no subject cut off by the crop;
   - no accidental repeat of the same source in adjacent shots;
   - the final shot still has picture during the fade.
4. Watch or scrub the first and last two seconds specifically; openings and
   endings are where timing mistakes are most visible.

Fix the EDL and re-render rather than patching the output.

## 8. Scaling up

The single-pass renderer opens one decoder per shot, which is ideal for
short-form work (roughly 10–60 s and up to about 80 cuts). For longer tracks:

- render each section as its own EDL and concatenate the section files, or
- use longer `beats` values so the cut count stays manageable.

Keep the section joins on a beat so the final assembly still feels continuous.
