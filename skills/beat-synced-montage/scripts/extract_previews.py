#!/usr/bin/env python3
"""Extract review frames from every video clip and build one contact sheet each.

The agent must look at these sheets before planning an edit: they reveal shot
content, framing, motion and which in-points are usable.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".mpg", ".mpeg"}
FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
)


def fail(message: str) -> None:
    sys.exit(f"error: {message}")


def load_font(size: int):
    from PIL import ImageFont

    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow older than 10.1
        return ImageFont.load_default()


def probe(path: Path) -> tuple[float, int, int]:
    command = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height:stream_tags=rotate",
        "-show_entries", "format=duration",
        "-of", "json", str(path),
    ]
    try:
        raw = subprocess.check_output(command, text=True)
    except FileNotFoundError:
        fail("ffprobe is not installed or not on PATH")
    except subprocess.CalledProcessError as exc:
        fail(f"could not probe {path}: {exc}")
    data = json.loads(raw)
    streams = data.get("streams") or [{}]
    width = int(streams[0].get("width") or 0)
    height = int(streams[0].get("height") or 0)
    rotation = streams[0].get("tags", {}).get("rotate", 0)
    try:
        rotation = int(float(rotation))
    except (TypeError, ValueError):
        rotation = 0
    if abs(rotation) % 180 == 90:
        width, height = height, width
    try:
        duration = float(data.get("format", {}).get("duration") or 0.0)
    except (TypeError, ValueError):
        duration = 0.0
    if duration <= 0:
        fail(f"could not determine duration of {path}")
    return duration, width, height


def extract_frame(source: Path, timestamp: float, height: int, out: Path) -> bool:
    command = [
        "ffmpeg", "-v", "error", "-y",
        "-ss", f"{timestamp:.3f}", "-i", str(source),
        "-frames:v", "1",
        "-vf", f"scale=-2:{height}:flags=lanczos",
        "-q:v", "2", str(out),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0 or not out.exists():
        print(f"  warning: frame at {timestamp:.2f}s failed for {source.name}")
        return False
    return True


def unique_sheet_name(stem: str, used: set[str]) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._") or "clip"
    safe = safe[:80]
    name = safe
    counter = 2
    while name in used:
        name = f"{safe}_{counter}"
        counter += 1
    used.add(name)
    return name


def build_sheet(
    source: Path,
    duration: float,
    width: int,
    height: int,
    times: list[float],
    frame_paths: list[Path],
    sheet_path: Path,
) -> None:
    from PIL import Image, ImageDraw

    title_font = load_font(18)
    small_font = load_font(15)
    images = []
    for path in frame_paths:
        with Image.open(path) as raw:
            images.append(raw.convert("RGB"))
    if not images:
        return
    cell_width = max(image.width for image in images)
    padding = 8
    label_height = 26
    footer_height = 24
    sheet = Image.new(
        "RGB",
        (
            cell_width * len(images) + padding * (len(images) + 1),
            max(image.height for image in images)
            + padding * 2
            + label_height
            + footer_height,
        ),
        (18, 18, 18),
    )
    draw = ImageDraw.Draw(sheet)
    draw.text(
        (padding, 5),
        f"{source.name}   {duration:.2f}s   {width}x{height}",
        font=title_font,
        fill=(255, 255, 255),
    )
    top = 5 + label_height
    for index, (image, timestamp) in enumerate(zip(images, times)):
        x = padding + index * (cell_width + padding)
        sheet.paste(image, (x, top))
        draw.text(
            (x + 4, top + image.height + 4),
            f"{timestamp:.2f}s",
            font=small_font,
            fill=(230, 230, 230),
        )
    sheet.save(sheet_path, quality=88)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract review frames from every clip and build contact sheets."
    )
    parser.add_argument("clips", help="clip file or folder")
    parser.add_argument("--out", default="previews", help="output folder")
    parser.add_argument(
        "--at",
        default="0.10,0.35,0.60,0.85",
        help="comma-separated sample positions as fractions of duration",
    )
    parser.add_argument(
        "--thumb-height", type=int, default=320, help="thumbnail height in pixels"
    )
    parser.add_argument(
        "--recursive", action="store_true", help="search subfolders for clips"
    )
    args = parser.parse_args()

    try:
        from PIL import Image  # noqa: F401 - fail early with a clear message
    except ImportError:
        fail("Pillow is not installed; install scripts/requirements.txt first")

    root = Path(args.clips).expanduser()
    if root.is_dir():
        pattern = root.rglob("*") if args.recursive else root.glob("*")
        clips = sorted(
            path for path in pattern
            if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS
        )
    elif root.is_file():
        clips = [root]
    else:
        fail(f"no such file or folder: {root}")
    if not clips:
        fail(f"no video clips found in {root}")

    try:
        fractions = [float(value) for value in args.at.split(",") if value.strip()]
    except ValueError:
        fail("--at must be a comma-separated list of numbers, e.g. 0.1,0.5,0.9")
    fractions = [min(0.98, max(0.0, value)) for value in fractions]
    if not fractions:
        fail("--at needs at least one value")

    if args.thumb_height < 80:
        fail("--thumb-height must be at least 80")

    out_dir = Path(args.out).expanduser()
    sheets_dir = out_dir / "sheets"
    out_dir.mkdir(parents=True, exist_ok=True)
    sheets_dir.mkdir(parents=True, exist_ok=True)

    manifest = {"clips": []}
    used_names: set[str] = set()
    portrait = landscape = square = 0

    for clip in clips:
        duration, width, height = probe(clip)
        times = []
        frame_paths = []
        with tempfile.TemporaryDirectory(dir=out_dir) as tmp:
            for index, fraction in enumerate(fractions):
                timestamp = min(duration * fraction, max(0.0, duration - 0.05))
                path = Path(tmp) / f"{index:02d}.jpg"
                if extract_frame(clip, timestamp, args.thumb_height, path):
                    times.append(timestamp)
                    frame_paths.append(path)
            # Build the sheet while the temporary frames still exist.
            name = unique_sheet_name(clip.stem, used_names)
            sheet_path = sheets_dir / f"{name}.jpg"
            if frame_paths:
                build_sheet(
                    clip, duration, width, height, times, frame_paths, sheet_path
                )

        if width > height:
            landscape += 1
        elif height > width:
            portrait += 1
        else:
            square += 1

        entry = {
            "path": str(clip),
            "duration": round(duration, 3),
            "width": width,
            "height": height,
            "sheet": str(sheet_path) if frame_paths else None,
            "frames": [round(t, 3) for t in times],
        }
        manifest["clips"].append(entry)
        print(f"{clip}  {duration:.2f}s  {width}x{height}")
        if frame_paths:
            print(f"  sheet: {sheet_path}")

    manifest_path = out_dir / "manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)

    print(
        f"\n{len(manifest['clips'])} clips: "
        f"{portrait} portrait, {landscape} landscape, {square} square"
    )
    print(f"manifest: {manifest_path}")
    print("Open every sheet before choosing shots.")


if __name__ == "__main__":
    main()
