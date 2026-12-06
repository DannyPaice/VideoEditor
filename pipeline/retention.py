"""Edits that keep people watching: zooms that belong to cuts, no long static stretches, and the cold open."""

from __future__ import annotations

from .edl import EDL, ColdOpen, Zoom

MIN_ZOOM, MAX_ZOOM = 1.0, 4.5  # seconds a zoom may last once its edges move onto cuts
MIN_AFTER_CHANGE = 1.2  # an added zoom never lands right after another change
MIN_BEFORE_CHANGE = 0.8


def cut_edge(cut: float, fps: int) -> float:
    """Half a frame before the cut's frame (frames as the renderer rounds them), so a change lands exactly on it."""
    return max((int(cut * fps + 0.5) - 0.5) / fps, 0.0)


def cut_points(segments) -> list[float]:
    cuts, total = [], 0.0
    for seg in segments[:-1]:
        total += seg.src_end - seg.src_start  # unrounded running total, as Speaker.segmentFrames does
        cuts.append(total)
    return cuts


def snap_zoom(start: float, end: float, cuts: list[float], duration: float, window: float,
              fps: int) -> tuple[float, float]:
    """Move a zoom onto nearby cuts. A zoom that changes scale just after a cut reads as a second, out-of-sync cut.

    A start within `window` of a cut moves onto it; such a zoom then ends on a later cut (or the video's end)
    too, if one is close enough. An edge with no cut nearby stays where it is.
    """
    if not cuts or window <= 0:
        return start, end
    near = lambda t: min((c for c in cuts if abs(c - t) <= window), key=lambda c: abs(c - t), default=None)  # noqa: E731
    first = near(start)
    if first is not None:
        later = [c for c in [*cuts, duration] if c >= max(end - window, first + MIN_ZOOM)]
        if later and later[0] - first <= MAX_ZOOM:
            return cut_edge(first, fps), duration if later[0] == duration else cut_edge(later[0], fps)
        start = cut_edge(first, fps)
    last = near(end)
    if last is not None and cut_edge(last, fps) - start >= MIN_ZOOM:
        end = cut_edge(last, fps)
    return start, end


def fill_static(edl: EDL, change_times, max_static: float, scale: float) -> list[Zoom]:
    """Add punch-ins on cuts inside stretches longer than `max_static` with nothing new on screen.

    `change_times(edl)` lists the moments something changes. Only whole cut-to-cut punch-ins are added, never over
    full-screen b-roll or another zoom, so a stretch with no usable cut is left to the format's slow push-in.
    """
    if max_static <= 0:
        return []
    cuts = cut_points(edl.segments)
    hidden = [(b.start, b.end) for b in edl.broll if b.mode in ("full", "behind")]  # clips that hide the speaker (behind: only a cut-out stays)
    added: list[Zoom] = []
    while True:
        points = sorted({0.0, edl.duration, *change_times(edl)})
        choice = None
        for a, b in zip(points, points[1:]):
            if b - a <= max_static:
                continue
            options = []
            for cut in cuts:
                if not a + MIN_AFTER_CHANGE <= cut <= b - MIN_BEFORE_CHANGE:
                    continue
                end = next((c for c in [*cuts, edl.duration] if c - cut >= MIN_ZOOM), None)
                if end is None or end - cut > MAX_ZOOM:
                    continue
                s = cut_edge(cut, edl.fps)
                e = edl.duration if end == edl.duration else cut_edge(end, edl.fps)
                if any(s < ze - 1e-6 and e > zs + 1e-6 for zs, ze in [*((z.start, z.end) for z in edl.zooms), *hidden]):
                    continue
                options.append((abs(cut - (a + max_static)), s, e))
            if options:
                choice = min(options)
                break
        if not choice:
            return added
        zoom = Zoom(start=choice[1], end=choice[2], scale=scale)
        added.append(zoom)
        edl.zooms = sorted([*edl.zooms, zoom], key=lambda z: z.start)


def add_cold_open(edl: EDL, cold: ColdOpen) -> EDL:
    """Put `cold` before the first word: every time on the output timeline moves later by its length."""
    by = cold.duration
    data = edl.model_dump(mode="json")
    data["cold_open"] = cold.model_dump(mode="json")
    data["duration"] = round(edl.duration + by, 3)
    for key in ("words", "broll", "popups", "graphics", "zooms"):
        for item in data[key]:
            item["start"] = round(item["start"] + by, 4)
            item["end"] = round(item["end"] + by, 4)
    for sfx in data["sfx"]:
        sfx["start"] = round(sfx["start"] + by, 4)
    for graphic in data["graphics"]:
        spec = graphic["spec"]
        for op in spec.get("ops", []):
            op["at"] = round(op["at"] + by, 4)
        if "beats" in spec:
            spec["beats"] = [round(t + by, 4) for t in spec["beats"]]
    if data.get("cover"):
        data["cover"]["time"] = round(data["cover"]["time"] + by, 4)
    return EDL.model_validate(data)
