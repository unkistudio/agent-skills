#!/usr/bin/env python3
"""Build a contact sheet from the midpoint of every shot in a rendered montage.

The sheet is the fastest way to catch bad crops, near-black frames, accidental
repeats and a closing shot that ends before the music. It uses the same EDL and
beat grid as the renderer, so the sampled moments match the actual cuts.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

# The scripts live together; import the shared timeline logic and font loader.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_previews import load_font  # noqa: E402
from render_montage import beat_boundaries, build_timeline, resolve  # noqa: E402


def fail(message: str) -> None:
    sys.exit(f"error: {message}")


def probe_video(path: Path) -> dict:
    command = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration,size",
        "-show_entries", "stream=codec_name,width,height,r_frame_rate",
        "-select_streams", "v:0",
        "-of", "json", str(path),
    ]
    try:
        raw = subprocess.check_output(command, text=True)
    except FileNotFoundError:
        fail("ffprobe is not installed or not on PATH")
    except subprocess.CalledProcessError as exc:
        fail(f"could not probe {path}: {exc}")
    data = json.loads(raw)
    stream = (data.get("streams") or [{}])[0]
    fmt = data.get("format") or {}
    return {
        "duration": float(fmt.get("duration") or 0.0),
        "size": int(fmt.get("size") or 0),
        "width": int(stream.get("width") or 0),
        "height": int(stream.get("height") or 0),
        "fps": stream.get("r_frame_rate") or "?",
        "codec": stream.get("codec_name") or "?",
    }


def extract(source: Path, timestamp: float, height: int, out: Path) -> bool:
    command = [
        "ffmpeg", "-v", "error", "-y",
        "-ss", f"{timestamp:.3f}", "-i", str(source),
        "-frames:v", "1", "-vf", f"scale=-2:{height}:flags=lanczos",
        "-q:v", "2", str(out),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    return result.returncode == 0 and out.exists()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Contact sheet from the midpoint of every rendered shot."
    )
    parser.add_argument("--edl", required=True, help="the EDL used for the render")
    parser.add_argument("--video", required=True, help="rendered montage")
    parser.add_argument(
        "--out", default="previews/output_sheet.jpg", help="sheet destination"
    )
    parser.add_argument("--cols", type=int, default=6, help="grid columns")
    parser.add_argument(
        "--thumb-height", type=int, default=360, help="thumbnail height"
    )
    args = parser.parse_args()

    try:
        from PIL import Image, ImageDraw
    except ImportError:
        fail("Pillow is not installed; install scripts/requirements.txt first")

    edl_path = Path(args.edl).expanduser().resolve()
    video_path = Path(args.video).expanduser().resolve()
    if not edl_path.exists():
        fail(f"EDL not found: {edl_path}")
    if not video_path.exists():
        fail(f"video not found: {video_path}")
    base = edl_path.parent

    with open(edl_path, encoding="utf-8") as fh:
        edl = json.load(fh)
    analysis_path = resolve(edl.get("analysis", "analysis.json"), base)
    if not analysis_path.exists():
        fail(f"analysis not found: {analysis_path}")
    with open(analysis_path, encoding="utf-8") as fh:
        analysis = json.load(fh)

    if "duration" not in analysis:
        fail(f"{analysis_path} is missing 'duration'; re-run analyze_audio.py")
    duration = float(analysis["duration"])
    boundaries = beat_boundaries(analysis, duration)
    if len(boundaries) < 2:
        fail("the analysis has no usable beat grid")
    fps = float(edl.get("fps", 30))
    if fps <= 0:
        fail("EDL fps must be positive")
    if args.thumb_height < 80:
        fail("--thumb-height must be at least 80")
    segments = edl.get("segments")
    if not isinstance(segments, list) or not segments:
        fail("EDL segments must be a non-empty list")
    for index, segment in enumerate(segments):
        if not isinstance(segment, dict) or "source" not in segment:
            fail(f"segment {index + 1} needs a 'source'")
    times = build_timeline(segments, boundaries, duration, fps)

    info = probe_video(video_path)
    print(
        f"video : {video_path.name}  {info['duration']:.3f}s  "
        f"{info['width']}x{info['height']} @ {info['fps']}  "
        f"{info['codec']}  {info['size'] / (1024 * 1024):.1f} MB"
    )
    print(f"track : {duration:.3f}s | {len(segments)} cuts")
    if abs(info["duration"] - duration) > 0.15:
        print(
            f"warning: video is {info['duration'] - duration:+.3f}s "
            "relative to the track"
        )
    if args.cols < 1:
        fail("--cols must be at least 1")

    cols = args.cols
    rows = math.ceil(len(times) / cols)
    thumb_h = args.thumb_height
    padding = 8
    label_h = 40
    title_h = 30
    frames = []
    warnings = []

    out_path = Path(args.out).expanduser()
    out_dir = out_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(dir=out_dir) as tmp:
        for index, (start, end) in enumerate(times):
            midpoint = (start + end) / 2
            frame_path = Path(tmp) / f"{index:03d}.jpg"
            if not extract(video_path, midpoint, thumb_h, frame_path):
                frames.append(None)
                warnings.append(f"shot {index + 1}: frame extraction failed")
                continue
            with Image.open(frame_path) as raw:
                image = raw.convert("RGB")
            gray = image.convert("L")
            histogram = gray.histogram()
            total = sum(histogram) or 1
            dark_ratio = sum(histogram[:10]) / total
            if dark_ratio > 0.985:
                warnings.append(
                    f"shot {index + 1} ({start:.2f}s) is almost entirely black"
                )
            frames.append((image, start, end, dark_ratio))

        cell_w = max((item[0].width for item in frames if item), default=thumb_h)
        sheet = Image.new(
            "RGB",
            (
                cols * (cell_w + padding) + padding,
                title_h + rows * (thumb_h + label_h + padding) + padding,
            ),
            (15, 15, 15),
        )
        draw = ImageDraw.Draw(sheet)
        title_font = load_font(18)
        label_font = load_font(14)
        draw.text(
            (padding, 6),
            f"{video_path.name}   {info['duration']:.2f}s   "
            f"{len(segments)} cuts   {info['width']}x{info['height']}",
            font=title_font,
            fill=(255, 255, 255),
        )

        for index, item in enumerate(frames):
            x = padding + (index % cols) * (cell_w + padding)
            y = title_h + (index // cols) * (thumb_h + label_h + padding)
            if item is None:
                draw.rectangle(
                    (x, y, x + cell_w, y + thumb_h), fill=(35, 20, 20)
                )
                draw.text(
                    (x + 6, y + thumb_h // 2),
                    "no frame",
                    font=label_font,
                    fill=(220, 150, 150),
                )
                continue
            image, start, end, _ = item
            sheet.paste(image, (x + (cell_w - image.width) // 2, y))
            draw.text(
                (x + 3, y + thumb_h + 3),
                f"#{index + 1}  {start:.2f}-{end:.2f}s",
                font=label_font,
                fill=(235, 235, 235),
            )
            source_name = Path(segments[index]["source"]).name
            if len(source_name) > 30:
                source_name = source_name[:27] + "..."
            draw.text(
                (x + 3, y + thumb_h + 19),
                source_name,
                font=label_font,
                fill=(150, 150, 150),
            )

        sheet.save(out_path, quality=90)

    print(f"sheet : {out_path}")
    if warnings:
        print("warnings:")
        for warning in warnings:
            print(f"  - {warning}")
    else:
        print("no near-black frames detected; inspect the sheet for framing.")


if __name__ == "__main__":
    main()
