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


MAX_PAUSE = 1.5  # seconds; a longer beat reads as dead air again
WORD_CLEARANCE = 0.05  # never restore up to the very start of the next (possibly filler) word


def _segment_at(t: float, segments: list[Segment]) -> int | None:
    """Index of the segment that output time `t` falls in."""
    offset = 0.0
    for i, s in enumerate(segments):
        length = s.src_end - s.src_start
        if offset <= t <= offset + length + 1e-6:
            return i
        offset += length
    return None


def add_pauses(segments: list[Segment], raw_words: list[RawWord], words, pauses, duration: float,
               silences: list[tuple[float, float]] | None = None,
               jumps: list[float] = ()) -> list[tuple[int, float]]:
    """Restore cut silence after given output words by extending the segment that ends just after them.

    `words` are the output-timeline words the pause indices refer to; `pauses` have `after_word` and `seconds`.
    Only works where a cut follows the word. The extension never reaches the next spoken word (fillers
    included), so the set of output words, and every word index, is unchanged. With `silences`, it also only adds
    real silence: speech removed from the transcript has no word left to stop at. It stops short of any `jumps`
    (source seconds where the footage itself jumps). Mutates `segments`;
    returns (after_word, seconds actually added) for each pause applied.
    """
    applied = []
    # Latest first: extending a segment shifts the output time of everything after it, never before it,
    # so `words` stays accurate for the pauses still to apply.
    for p in sorted(pauses, key=lambda p: p.after_word, reverse=True):
        i = p.after_word
        if not (0 <= i < len(words) - 1) or p.seconds <= 0:
            continue
        k = _segment_at(words[i].end, segments)
        if k is None or k != _segment_at(words[i].start, segments) or _segment_at(words[i + 1].start, segments) == k:
            continue  # no cut between this word and the next: nothing to restore
        seg = segments[k]
        limit = segments[k + 1].src_start if k + 1 < len(segments) else duration
        nxt = min((w.start for w in raw_words if w.start >= seg.src_end - 1e-6), default=duration)
        room = min(limit, nxt - WORD_CLEARANCE) - seg.src_end
        jump = min((j for j in jumps if j >= seg.src_end - 1e-6), default=None)
        if jump is not None:
            room = min(room, jump - WORD_CLEARANCE - seg.src_end)
        if silences is not None:
            quiet_until = next((e for s, e in silences if s <= seg.src_end + WORD_CLEARANCE and e > seg.src_end),
                               seg.src_end)
            room = min(room, quiet_until - WORD_CLEARANCE - seg.src_end)
        add = round(min(p.seconds, MAX_PAUSE, room), 3)
        if add <= 0.01:
            continue
        seg.src_end = round(seg.src_end + add, 3)
        applied.append((i, add))
    return sorted(applied)
