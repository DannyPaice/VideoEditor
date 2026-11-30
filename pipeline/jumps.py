"""Find jumps already baked into the raw footage (splices from pausing or trimming while filming) and keep
them from glitching the edit.

A jump near the edge of a kept segment is trimmed off if that removes only silence. Otherwise the segment is
split at the jump, so the editor treats it as a cut (zooms snap to it, motion resets on it).
"""

from __future__ import annotations

import json
import re
import statistics
import subprocess
from pathlib import Path

from .edl import Segment
from .timeline import RawWord

MIN_CHANGE = 8.5  # mean frame-to-frame brightness difference (0-255) on a 180x320 copy
OVER_USUAL = 4.0  # times the typical change in the surrounding frames
OVER_NEIGHBOURS = 2.3  # times the biggest change right next to it: a splice is one frame, motion lasts longer
SOUND_TOLERANCE = 0.05  # seconds of sound that trimming past a jump may remove
MIN_PIECE = 0.12  # never create a segment shorter than this


def find_spikes(changes: dict[int, float]) -> list[int]:
    """Frames that start a new shot, from {frame: change from the previous frame}."""
    out = []
    for f, value in sorted(changes.items()):
        if value < MIN_CHANGE:
            continue
        around = [changes[k] for k in range(f - 6, f + 7) if k != f and k in changes]
        beside = [changes[k] for k in range(f - 2, f + 3) if k != f and k in changes]
        if len(around) >= 4 and value >= OVER_USUAL * statistics.median(around) and value >= OVER_NEIGHBOURS * max(beside):
            out.append(f)
    return out


def frame_changes(video: Path) -> dict[int, float]:
    log = subprocess.run(
        ["ffmpeg", "-hide_banner", "-v", "error", "-i", str(video), "-vf",
         "scale=180:320,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-",
         "-an", "-f", "null", "-"], capture_output=True, text=True, check=True).stdout
    changes: dict[int, float] = {}
    frame_time = None
    for line in log.splitlines():
        if m := re.search(r"pts_time:([\d.]+)", line):
            frame_time = float(m.group(1))
        if (m := re.search(r"YAVG=([\d.]+)", line)) and frame_time is not None:
            changes[round(frame_time * 30)] = float(m.group(1))  # the master is constant 30 fps
    return changes


def detect(master: Path) -> list[int]:
    """Jump frames in the 30 fps master, cached next to it until the master changes."""
    cache = master.with_name("jumps.json")
    key = master.stat().st_mtime_ns
    if cache.exists():
        data = json.loads(cache.read_text())
        if data.get("master_mtime_ns") == key:
            return data["frames"]
    frames = find_spikes(frame_changes(master))
    cache.write_text(json.dumps({"master_mtime_ns": key, "frames": frames}))
    return frames


def _sound_in(start: float, end: float, silences: list[tuple[float, float]]) -> float:
    quiet = sum(max(0.0, min(end, e) - max(start, s)) for s, e in silences)
    return max(0.0, (end - start) - quiet)


def apply(segments: list[Segment], jump_frames: list[int], silences: list[tuple[float, float]],
          words: list[RawWord], fps: int, edge_s: float = 0.5) -> tuple[list[Segment], list[str]]:
    """New segments with jumps trimmed off or turned into cuts, plus a line describing each change.

    Only words' midpoints decide whether they stay on the timeline, so a trim is refused if it would cut one:
    word indices never change.
    """
    out: list[Segment] = []
    notes: list[str] = []
    mids = [(w.start + w.end) / 2 for w in words]
    for original in segments:
        seg = original.model_copy()
        pieces: list[Segment] = []
        for frame in sorted(jump_frames):
            at = frame / fps
            if not seg.src_start + 1e-6 < at < seg.src_end - 1e-6:
                continue
            head, tail = at - seg.src_start, seg.src_end - at
            keeps = lambda a, b: not any(a <= m < b for m in mids)  # noqa: E731
            if head <= edge_s and _sound_in(seg.src_start, at, silences) <= SOUND_TOLERANCE and keeps(seg.src_start, at):
                seg.src_start = round(at, 4)
                notes.append(f"jump at {at:.2f}s: trimmed {head:.2f}s of silence from the start of a section")
                continue
            before = (frame - 1) / fps  # stop a frame early: the renderer may round a section up by one frame
            if tail <= edge_s and _sound_in(at, seg.src_end, silences) <= SOUND_TOLERANCE and keeps(before, seg.src_end):
                seg.src_end = round(before, 4)
                notes.append(f"jump at {at:.2f}s: trimmed {tail:.2f}s of silence from the end of a section")
                continue
            if head < MIN_PIECE or tail < MIN_PIECE:
                notes.append(f"! jump at {at:.2f}s sits on speech right at a cut; check it in the preview")
                continue
            pieces.append(seg.model_copy(update={"src_end": round(at, 4)}))
            seg = seg.model_copy(update={"src_start": round(at, 4)})
            close = "; it is close to another cut, check it in the preview" if min(head, tail) <= edge_s else ""
            notes.append(f"jump at {at:.2f}s: treated as a cut{close}")
        out += [*pieces, seg]
    return out, notes
