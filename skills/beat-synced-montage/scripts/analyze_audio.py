#!/usr/bin/env python3
"""Analyse an audio track for tempo, beat grid and section-level energy changes.

Writes JSON with:
  duration, sample_rate, tempo, beat_period, beats, beat_energy,
  energy_drops, energy_rises

Energy is measured on a median-smoothed RMS envelope so that individual kick
and snare decays inside a groove are not reported as drops. Only sustained
changes in arrangement survive the smoothing and ratio checks.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import find_peaks


def window_levels(env: np.ndarray, width: int) -> tuple[np.ndarray, np.ndarray]:
    """Mean level over the preceding and following `width` frames.

    Computed with a prefix sum, so this is O(n) even for long tracks.
    """
    n = len(env)
    cum = np.concatenate(([0.0], np.cumsum(env)))
    idx = np.arange(n)
    lo = np.maximum(0, idx - width)
    hi = np.minimum(n, idx + width)
    before = (cum[idx] - cum[lo]) / np.maximum(1, idx - lo)
    after = (cum[hi] - cum[idx]) / np.maximum(1, hi - idx)
    return before, after


def clean_events(
    events: list[dict], *, rising: bool, min_gap: float
) -> list[dict]:
    """Collapse events that are closer than min_gap, keeping the strongest."""
    out: list[dict] = []
    for event in events:
        if out and event["time"] - out[-1]["time"] < min_gap:
            stronger = (
                event["ratio"] > out[-1]["ratio"]
                if rising
                else event["ratio"] < out[-1]["ratio"]
            )
            if stronger:
                out[-1] = event
        else:
            out.append(event)
    return out


def detect_events(
    change: np.ndarray,
    times: np.ndarray,
    before: np.ndarray,
    after: np.ndarray,
    *,
    rising: bool,
    threshold: float,
    distance: int,
) -> list[dict]:
    signal = change if rising else -change
    peaks, _ = find_peaks(signal, height=threshold, distance=distance)
    events = []
    for i in peaks:
        level_before = float(before[i])
        level_after = float(after[i])
        if min(level_before, level_after) < 0.05:
            continue
        ratio = level_after / max(level_before, 1e-9)
        if rising and not (ratio > 1.25 and level_after - level_before > 0.05):
            continue
        if not rising and not (ratio < 0.75 and level_before - level_after > 0.05):
            continue
        events.append(
            {
                "time": round(float(times[i]), 3),
                "from": round(level_before, 3),
                "to": round(level_after, 3),
                "ratio": round(ratio, 3),
            }
        )
    return events


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Detect tempo, beats and sustained energy changes in audio."
    )
    parser.add_argument("audio", help="audio file (mp3, wav, m4a, flac, ...)")
    parser.add_argument("--out", default="analysis.json", help="output JSON")
    parser.add_argument("--sr", type=int, default=22050, help="analysis sample rate")
    parser.add_argument("--hop", type=int, default=512, help="STFT hop length")
    parser.add_argument(
        "--smooth",
        type=float,
        default=0.5,
        help="median smoothing window in seconds (default 0.5)",
    )
    parser.add_argument(
        "--min-gap",
        type=float,
        default=0.75,
        help="minimum seconds between reported events",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.045,
        help="minimum relative energy change for a drop/rise",
    )
    args = parser.parse_args()

    try:
        import librosa
    except ImportError:
        sys.exit(
            "error: librosa is not installed. Create the venv and install "
            "scripts/requirements.txt first."
        )

    try:
        y, sr = librosa.load(args.audio, sr=args.sr, mono=True)
    except Exception as exc:  # noqa: BLE001 - report a useful message, not a traceback
        sys.exit(f"error: could not decode {args.audio}: {exc}")

    duration = float(librosa.get_duration(y=y, sr=sr))
    if duration <= 0:
        sys.exit(f"error: {args.audio} has no audio content")

    # --- beat grid -----------------------------------------------------------
    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=args.hop)
    tempo_raw, beat_frames = librosa.beat.beat_track(
        onset_envelope=onset_env, sr=sr, hop_length=args.hop, trim=False
    )
    tempo = float(np.atleast_1d(tempo_raw)[0]) if len(np.atleast_1d(tempo_raw)) else 120.0
    if not np.isfinite(tempo) or tempo <= 0:
        tempo = 120.0
    period = 60.0 / tempo

    beat_times = librosa.frames_to_time(
        beat_frames, sr=sr, hop_length=args.hop
    )
    if len(beat_times) == 0:
        # Beatless or very sparse material: fall back to a regular grid so the
        # montage can still be cut rhythmically.
        beat_times = np.arange(0.0, duration, period)
    elif beat_times[0] > period * 0.25:
        # Extend the grid backwards to the start of the track.
        lead = np.arange(beat_times[0] - period, 0.0, -period)[::-1]
        beat_times = np.concatenate([lead, beat_times])

    beat_times = np.asarray(beat_times, dtype=float)
    beat_times = beat_times[(beat_times >= 0) & (beat_times < duration - 0.05)]
    if len(beat_times) == 0:
        beat_times = np.arange(0.0, duration - 0.05, period)

    # --- energy envelope -----------------------------------------------------
    rms = librosa.feature.rms(y=y, frame_length=4096, hop_length=args.hop)[0]
    rms_times = librosa.frames_to_time(
        np.arange(len(rms)), sr=sr, hop_length=args.hop
    )
    peak = float(np.max(rms)) if len(rms) else 0.0
    if peak <= 0:
        env = np.zeros_like(rms)
    else:
        env = rms / peak

    size = max(3, int(round(args.smooth * sr / args.hop)))
    if size % 2 == 0:
        size += 1
    if len(env) >= size:
        env_smooth = median_filter(env, size=size)
    else:
        env_smooth = env

    width = max(1, int(round(0.30 * sr / args.hop)))
    before, after = window_levels(env_smooth, width)
    change = after - before
    distance = max(1, int(round(args.min_gap * sr / args.hop)))

    drops = [
        e
        for e in detect_events(
            change,
            rms_times,
            before,
            after,
            rising=False,
            threshold=args.threshold,
            distance=distance,
        )
    ]
    rises = [
        e
        for e in detect_events(
            change,
            rms_times,
            before,
            after,
            rising=True,
            threshold=args.threshold,
            distance=distance,
        )
    ]
    drops = clean_events(drops, rising=False, min_gap=0.9)
    rises = clean_events(rises, rising=True, min_gap=0.9)

    # Peak relative energy around each beat, useful for matching shot energy.
    beat_energy = []
    for beat in beat_times:
        idx = int(round(beat * sr / args.hop))
        lo, hi = max(0, idx - 2), min(len(env), idx + 6)
        beat_energy.append(round(float(np.max(env[lo:hi])), 4))

    data = {
        "duration": round(duration, 4),
        "sample_rate": sr,
        "tempo": round(tempo, 3),
        "beat_period": round(period, 4),
        "beats": [round(float(b), 4) for b in beat_times],
        "beat_energy": beat_energy,
        "energy_drops": drops,
        "energy_rises": rises,
    }
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)

    print(f"file     : {args.audio}")
    print(f"duration : {duration:.3f} s")
    print(f"tempo    : {tempo:.2f} BPM  (beat = {period * 1000:.1f} ms)")
    print(f"beats    : {len(beat_times)}")
    shown = ", ".join(f"{b:.2f}" for b in beat_times[:40])
    if len(beat_times) > 40:
        shown += ", ..."
    print(f"times    : {shown}")
    print(f"drops    : {len(drops)}")
    for drop in drops:
        print(
            f"  t={drop['time']:6.2f}s  "
            f"{drop['from']:.3f} -> {drop['to']:.3f}  (x{drop['ratio']})"
        )
    print(f"rises    : {len(rises)}")
    for rise in rises:
        print(
            f"  t={rise['time']:6.2f}s  "
            f"{rise['from']:.3f} -> {rise['to']:.3f}  (x{rise['ratio']})"
        )
    print(f"wrote    : {args.out}")


if __name__ == "__main__":
    main()
