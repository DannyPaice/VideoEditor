"""Decide which ranges of a monologue to keep: drop long silences, filler words and stutters."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .edl import Segment
from .timeline import RawWord


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9']", "", text.lower())


def detect_silences(wav: Path, noise_db: int = -35, min_dur: float = 0.2) -> list[tuple[float, float]]:
    """Acoustic silences from ffmpeg silencedetect, as (start, end) pairs."""
    log = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(wav), "-af", f"silencedetect=n={noise_db}dB:d={min_dur}", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    ).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    return list(zip(starts, ends + [float("inf")] * (len(starts) - len(ends))))


def clamp_to_silences(words: list[RawWord], silences: list[tuple[float, float]]) -> list[RawWord]:
    """Whisper often stretches a word's timing into the pause next to it; trim words back to where sound is."""
    out = []
    for w in words:
        start, end = w.start, w.end
        for s, e in silences:
            if start < s < end:  # word runs on into a silence
                end = s
            if s < start < e < end:  # word was stamped as starting inside a silence
                start = e
        out.append(RawWord(w.text, start, end) if end - start >= 0.05 else w)
    return out


def speech_words(words: list[RawWord], fillers: list[str], drop_repeats: bool) -> list[RawWord]:
    """Words worth keeping: fillers removed, immediate repeats ("the the") collapsed to the last one."""
    fillers_set = {f.lower() for f in fillers}
    kept: list[RawWord] = []
    for w in words:
        n = _norm(w.text)
        if not n or n in fillers_set:
            continue
        if drop_repeats and kept and _norm(kept[-1].text) == n and w.start - kept[-1].end < 0.6:
            kept[-1] = w  # keep the second take, it's usually the clean one
            continue
        kept.append(w)
    return kept


def keep_ranges(
    words: list[RawWord],
    duration: float,
    *,
    min_gap_ms: int = 350,
    pad_ms: int = 120,
    filler_words: list[str] = (),
    drop_repeated_words: bool = True,
    **_: object,
) -> list[Segment]:
    """Source ranges to keep. Gaps between kept words longer than `min_gap_ms` are cut, leaving `pad_ms` either side."""
    kept = speech_words(words, list(filler_words), drop_repeated_words)
    if not kept:
        return [Segment(src_start=0.0, src_end=duration)]

    pad, gap = pad_ms / 1000, min_gap_ms / 1000
    ranges: list[list[float]] = []
    for w in kept:
        if ranges and w.start - ranges[-1][1] <= gap:
            ranges[-1][1] = w.end
        else:
            ranges.append([w.start, w.end])

    segs: list[Segment] = []
    for start, end in ranges:
        s, e = max(0.0, start - pad), min(duration, end + pad)
        if segs and s <= segs[-1].src_end:  # padding made neighbours touch
            segs[-1].src_end = e
        else:
            segs.append(Segment(src_start=round(s, 3), src_end=round(e, 3)))
    return segs
