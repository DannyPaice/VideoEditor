"""Bring the finished mix to the platform's loudness without clipping."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

PEAK_LIMIT = 0.80  # linear amplitude the limiter holds peaks under (about -1.9 dBFS)
TOLERANCE_LU = 0.3
PASSES = 4


def measure(path: Path, filters: str | None = None) -> tuple[float, float]:
    """(integrated LUFS, true peak dBFS) of a file's audio, optionally after `filters`."""
    chain = f"{filters},ebur128=peak=true" if filters else "ebur128=peak=true"
    log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", chain,
                          "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    summary = log[log.rindex("Summary:"):]
    return (float(re.search(r"I:\s+(-?[\d.]+|-inf)", summary).group(1)),
            float(re.search(r"Peak:\s+(-?[\d.]+|-inf)", summary).group(1)))


def chain(gain_db: float) -> str:
    # The limiter runs oversampled so it also catches peaks between samples.
    return (f"volume={gain_db:.2f}dB,aresample=192000,"
            f"alimiter=limit={PEAK_LIMIT}:attack=3:release=60:level=false,aresample=48000")


def normalise(source: Path, out: Path, target_lufs: float) -> float:
    """Copy the video and raise or lower its audio to `target_lufs`. Returns the gain used (dB).

    Speech recorded quietly needs far more gain than its peaks allow, which makes ffmpeg's loudnorm stop short
    of the target. Plain gain into a limiter gets there; limiting costs a little loudness, so measure and correct.
    """
    loudness, _ = measure(source)
    gain = 0.0 if loudness == float("-inf") else target_lufs - loudness
    for _ in range(PASSES):
        got, _ = measure(source, chain(gain))
        if got == float("-inf") or abs(target_lufs - got) <= TOLERANCE_LU:
            break
        gain += target_lufs - got
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(source), "-c:v", "copy", "-af", chain(gain),
                    "-ar", "48000", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(out)], check=True)
    return gain
