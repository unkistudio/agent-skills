#!/usr/bin/env python3
"""Cut and stitch a beat-synced montage from an EDL using ffmpeg.

The EDL supplies a source and in-point for each shot plus a number of beats.
Cut times are taken from the detected beat grid, converted to absolute frame
numbers, and encoded in one pass. Because every boundary is computed from the
track timeline rather than accumulated segment lengths, cuts cannot drift.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path


def fail(message: str) -> None:
    sys.exit(f"error: {message}")


def resolve(path: str, base: Path) -> Path:
    candidate = Path(path).expanduser()
    return candidate if candidate.is_absolute() else base / candidate


def probe_duration(path: Path) -> float:
    command = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1", str(path),
    ]
    try:
        raw = subprocess.check_output(command, text=True).strip()
    except FileNotFoundError:
        fail("ffprobe is not installed or not on PATH")
    except subprocess.CalledProcessError as exc:
        fail(f"could not probe {path}: {exc}")
    try:
        return float(raw)
    except ValueError:
        fail(f"no duration found for {path}")


def beat_boundaries(analysis: dict, duration: float) -> list[float]:
    """Timeline boundaries: zero, then every detected beat after the opening."""
    beats = [float(value) for value in analysis.get("beats", [])]
    return [0.0] + [beat for beat in beats if 0.12 < beat < duration - 0.02]


def build_timeline(
    segments: list[dict],
    boundaries: list[float],
    duration: float,
    fps: float,
) -> list[tuple[float, float]]:
    """Assign each segment a start/end from the beat grid.

    Middle segments consume `beats` intervals. The final segment always runs to
    the end of the track so the outro is never cut short.
    """
    times: list[tuple[float, float]] = []
    start = 0.0
    cursor = 0
    for index, segment in enumerate(segments):
        if index == len(segments) - 1:
            end = duration
        else:
            try:
                step = int(round(float(segment.get("beats", 1))))
            except (AttributeError, TypeError, ValueError):
                fail(f"segment {index + 1}: 'beats' must be a number")
            if step < 1:
                fail(f"segment {index + 1}: 'beats' must be at least 1")
            cursor += step
            if cursor >= len(boundaries):
                fail(
                    f"segment {index + 1} runs past the beat grid "
                    f"({len(boundaries) - 1} beat intervals available). "
                    "Use fewer or longer segments."
                )
            end = boundaries[cursor]

        if end - start < 1.0 / fps:
            fail(f"segment {index + 1} is shorter than one frame")
        times.append((start, end))
        start = end
    return times


def segment_filter(
    index: int,
    frames: int,
    focus: float,
    fit: str,
    grade: str,
    width: int,
    height: int,
    fps: float,
) -> str:
    common = (
        f"setsar=1,fps={fps:g},setpts=PTS-STARTPTS,"
        f"trim=end_frame={frames},setpts=PTS-STARTPTS"
    )
    if grade:
        common += f",{grade}"

    if fit == "pad":
        return (
            f"[{index}:v]split=2[bg{index}][fg{index}];"
            f"[bg{index}]scale={width}:{height}:"
            f"force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={width}:{height},boxblur=20:2[bgb{index}];"
            f"[fg{index}]scale={width}:{height}:"
            f"force_original_aspect_ratio=decrease:flags=lanczos[fgs{index}];"
            f"[bgb{index}][fgs{index}]overlay=(W-w)/2:(H-h)/2,"
            f"{common}[v{index}]"
        )

    return (
        f"[{index}:v]scale={width}:{height}:"
        f"force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={width}:{height}:(iw-{width})*{focus}:(ih-{height})*0.5,"
        f"{common}[v{index}]"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render a beat-synced montage from an EDL JSON file."
    )
    parser.add_argument("--edl", required=True, help="path to edl.json")
    parser.add_argument("--out", default="montage.mp4", help="output video")
    parser.add_argument("--width", type=int, help="override canvas width")
    parser.add_argument("--height", type=int, help="override canvas height")
    parser.add_argument("--fps", type=float, help="override frame rate")
    parser.add_argument("--crf", type=int, default=19, help="x264 quality (default 19)")
    parser.add_argument(
        "--preset", default="medium", help="x264 preset (default medium)"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="print the plan and ffmpeg command"
    )
    args = parser.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            fail(f"{tool} is not installed or not on PATH")

    edl_path = Path(args.edl).expanduser().resolve()
    if not edl_path.exists():
        fail(f"EDL not found: {edl_path}")
    base = edl_path.parent
    try:
        with open(edl_path, encoding="utf-8") as fh:
            edl = json.load(fh)
    except json.JSONDecodeError as exc:
        fail(f"invalid JSON in {edl_path}: {exc}")

    for key in ("audio", "segments"):
        if key not in edl:
            fail(f"EDL is missing required key: {key}")

    audio_path = resolve(edl["audio"], base)
    analysis_path = resolve(edl.get("analysis", "analysis.json"), base)
    if not audio_path.exists():
        fail(f"audio not found: {audio_path}")
    if not analysis_path.exists():
        fail(
            f"analysis not found: {analysis_path} "
            "(run scripts/analyze_audio.py first)"
        )
    with open(analysis_path, encoding="utf-8") as fh:
        analysis = json.load(fh)

    if "duration" not in analysis:
        fail(f"{analysis_path} is missing 'duration'; re-run analyze_audio.py")
    duration = float(analysis["duration"])
    boundaries = beat_boundaries(analysis, duration)
    if len(boundaries) < 2:
        fail("the analysis has no usable beat grid; re-run analyze_audio.py")

    width = args.width or int(edl.get("width", 1080))
    height = args.height or int(edl.get("height", 1920))
    fps = args.fps or float(edl.get("fps", 30))
    if width % 2 or height % 2:
        width -= width % 2
        height -= height % 2
        print(f"note: canvas adjusted to even dimensions {width}x{height}")
    if width <= 0 or height <= 0 or fps <= 0:
        fail("canvas and fps must be positive")

    global_fit = str(edl.get("fit", "crop")).lower()
    if global_fit not in {"crop", "pad"}:
        fail("fit must be 'crop' or 'pad'")
    grade = str(edl.get("grade") or "")

    segments = edl["segments"]
    if not isinstance(segments, list) or not segments:
        fail("segments must be a non-empty list")
    for index, segment in enumerate(segments):
        if not isinstance(segment, dict) or "source" not in segment:
            fail(f"segment {index + 1} needs a 'source'")

    # --- beat-snapped timeline ----------------------------------------------
    times = build_timeline(segments, boundaries, duration, fps)

    last_frame = int(round(duration * fps)) + 1
    frame_starts = [int(round(item[0] * fps)) for item in times]
    frame_ends = [int(round(item[1] * fps)) for item in times[:-1]] + [last_frame]
    frame_counts = [end - begin for begin, end in zip(frame_starts, frame_ends)]
    if any(count < 1 for count in frame_counts):
        fail("a segment rounds to zero frames; lower fps or use longer segments")

    # --- validate sources and build inputs ----------------------------------
    duration_cache: dict[Path, float] = {}
    inputs: list[str] = []
    filters: list[str] = []
    table: list[tuple] = []

    for index, (segment, (segment_start, segment_end), frames) in enumerate(
        zip(segments, times, frame_counts)
    ):
        source = resolve(segment["source"], base)
        if not source.exists():
            fail(f"segment {index + 1}: source not found: {source}")
        try:
            in_point = float(segment["in"])
        except (KeyError, TypeError, ValueError):
            fail(f"segment {index + 1} needs a numeric 'in'")
        if in_point < 0:
            fail(f"segment {index + 1}: negative in-point")
        length = frames / fps
        if source not in duration_cache:
            duration_cache[source] = probe_duration(source)
        if in_point + length > duration_cache[source] + 0.05:
            fail(
                f"segment {index + 1}: {source.name} is "
                f"{duration_cache[source]:.2f}s but needs "
                f"{in_point + length:.2f}s (in {in_point:.2f} + {length:.2f})"
            )

        fit = str(segment.get("fit", global_fit)).lower()
        if fit not in {"crop", "pad"}:
            fail(f"segment {index + 1}: fit must be 'crop' or 'pad'")
        try:
            focus = min(1.0, max(0.0, float(segment.get("focus", 0.5))))
        except (TypeError, ValueError):
            fail(f"segment {index + 1}: 'focus' must be a number from 0 to 1")

        inputs += [
            "-ss", f"{in_point:.4f}",
            # Decode a little extra; trim=end_frame makes the cut exact.
            "-t", f"{length + 0.10:.4f}",
            "-i", str(source),
        ]
        filters.append(
            segment_filter(
                index, frames, focus, fit, grade, width, height, fps
            )
        )
        table.append(
            (
                index + 1,
                segment_start,
                segment_end,
                length,
                frames,
                fit,
                source.name,
                in_point,
                focus,
            )
        )

    inputs += ["-i", str(audio_path)]

    try:
        fade_in = max(0.0, float(edl.get("fade_in", 0.0)))
        fade_out = max(0.0, float(edl.get("fade_out", 0.0)))
    except (TypeError, ValueError):
        fail("fade_in and fade_out must be numbers")
    if fade_in + fade_out >= duration:
        fail("fade_in + fade_out must be shorter than the track")

    post = []
    if fade_in > 0:
        post.append(f"fade=t=in:st=0:d={fade_in:g}")
    if fade_out > 0:
        post.append(
            f"fade=t=out:st={max(0.0, duration - fade_out):.3f}:d={fade_out:g}"
        )
    post_filter = ("," + ",".join(post)) if post else ""

    concat_inputs = "".join(f"[v{index}]" for index in range(len(segments)))
    filters.append(
        f"{concat_inputs}concat=n={len(segments)}:v=1:a=0"
        f"{post_filter}[vout]"
    )

    out_path = Path(args.out).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    command = ["ffmpeg", "-v", "warning", "-stats", "-y"]
    command += inputs
    command += [
        "-filter_complex", ";".join(filters),
        "-map", "[vout]", "-map", f"{len(segments)}:a:0",
        "-c:v", "libx264", "-preset", args.preset, "-crf", str(args.crf),
        "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", f"{fps:g}",
        "-colorspace", "bt709", "-color_primaries", "bt709",
        "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart", str(out_path),
    ]

    # --- report -------------------------------------------------------------
    print(
        f"{len(segments)} cuts | {width}x{height} @ {fps:g} fps | "
        f"track {duration:.3f}s | beat grid {len(boundaries) - 1} intervals"
    )
    print(
        f"{'#':>2}  {'start':>7} {'end':>7} {'len':>6} {'frames':>6} "
        f"{'fit':>4}  source @ in (focus)"
    )
    for row in table:
        index, seg_start, seg_end, length, frames, fit, name, in_point, focus = row
        print(
            f"{index:>2}  {seg_start:>7.2f} {seg_end:>7.2f} {length:>6.2f} "
            f"{frames:>6} {fit:>4}  {name} @ {in_point:.2f} ({focus:.2f})"
        )
    print(f"output: {out_path}")

    if args.dry_run:
        print("\n" + shlex.join(command))
        return

    try:
        subprocess.run(command, check=True)
    except subprocess.CalledProcessError as exc:
        fail(f"ffmpeg failed with exit code {exc.returncode}")
    size_mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"\nwrote {out_path} ({size_mb:.1f} MB)")


if __name__ == "__main__":
    main()
