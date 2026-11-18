"""Mapping between source-video time and output (post-cut) time."""

from __future__ import annotations

from dataclasses import dataclass

from .edl import Segment, Word


@dataclass
class RawWord:
    text: str
    start: float
    end: float


def src_to_out(t: float, segments: list[Segment]) -> float | None:
    """Output time for source time `t`, or None if `t` falls inside a cut."""
    offset = 0.0
    for s in segments:
        if s.src_start <= t <= s.src_end:
            return offset + (t - s.src_start)
        offset += s.src_end - s.src_start
    return None


def output_duration(segments: list[Segment]) -> float:
    return sum(s.src_end - s.src_start for s in segments)


def remap_words(words: list[RawWord], segments: list[Segment]) -> list[Word]:
    """Move kept words onto the output timeline; words whose midpoint was cut are dropped."""
    out: list[Word] = []
    for w in words:
        mid = src_to_out((w.start + w.end) / 2, segments)
        if mid is None:
            continue
        start = src_to_out(w.start, segments)
        end = src_to_out(w.end, segments)
        # A word straddling a cut boundary gets clamped around its midpoint.
        start = mid - 0.05 if start is None else start
        end = mid + 0.05 if end is None else end
        out.append(Word(text=w.text, start=round(start, 3), end=round(max(end, start + 0.05), 3)))
    return out
