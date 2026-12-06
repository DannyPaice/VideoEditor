"""A virtual camera for screen recordings: it follows the cursor, typing, and what is being said.

Python decides, Remotion draws. This module turns one stretch of a recording into `Camera` keys (`BRoll.camera`):
  1. track   - where the macOS cursor is (template matching against the system's own cursor images) and where the
               screen is changing (typing, new content), 10 times a second, for just the part of the recording used;
  2. targets - words the speaker says that appear on screen (Apple Vision text boxes), plus anything the planner
               names, so the camera is on "Deadlines" when "deadlines" is said;
  3. plan    - a smoothed pan and zoom through those, kept inside the recording.
Everything but the first two steps is pure and tested without any video. The geometry mirrors `motion.ts`.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from . import config, moments
from .edl import Camera, CameraKey
from .ingest import display_size

DEFAULTS = {
    "enabled": True,
    "track_fps": 10,
    "track_width": 1440,  # recordings are analysed at about this width
    "max_zoom": 2.2,
    "focus_width": 0.5,  # when focusing, show about this fraction of the recording's width
    "settle_s": 0.6,  # a cursor this still for this long counts as "looking at something": zoom in
    "response_s": 0.8,  # how lazily the camera follows (bigger = slower, smoother)
    "dead_zone": 0.18,  # the cursor can wander this fraction of the view before the camera moves
    "min_cursor_share": 0.15,  # share of frames with a cursor for a clip to count as a screen recording
    "cursor_threshold": 0.02,  # worst template-match score (0 = identical) still accepted as the cursor
    "split_aspect": 1.75,  # width / height of the split card above the speaker
    "ocr_fps": 2,  # frames per second read for text matching
    "max_targets": 3,
}
STOP = set("""this that with from have your what when then them they into there about here just like really also
very much some more will would could should which their been were than only over make made going gonna thing
things want need know""".split())


def cfg() -> dict:
    return {**DEFAULTS, **(config.load().get("edit", {}).get("camera") or {})}


# --- geometry (the same maths as motion.ts) --------------------------------------------------------------------


def window_size(S: float, B: float, zoom: float) -> tuple[float, float]:
    """The visible window as a fraction of the recording's (width, height). S = recording aspect, B = box aspect."""
    return (B / (S * zoom), 1 / zoom) if S > B else (1 / zoom, S / (B * zoom))


def clamp_view(x: float, y: float, zoom: float, S: float, B: float) -> tuple[float, float]:
    """Move a view's centre so the window stays inside the recording."""
    w, h = window_size(S, B, zoom)

    def lim(c: float, size: float) -> float:
        return 0.5 if size >= 1 else min(1 - size / 2, max(size / 2, c))

    return lim(x, w), lim(y, h)


# --- 1. tracking -----------------------------------------------------------------------------------------------


@dataclass
class Sample:
    t: float  # seconds from the start of the tracked stretch
    cx: float | None = None  # cursor, as a fraction of the recording (None: not found)
    cy: float | None = None
    ax: float | None = None  # where the screen changed (typing, new content) ...
    ay: float | None = None
    area: float = 0.0  # ... and how much of the screen changed (0-1)


@dataclass
class _Template:
    name: str
    gray: np.ndarray  # float32 0-1
    mask: np.ndarray  # float32 0/1: where the cursor is opaque
    hot: tuple[float, float]  # the pixel that is "the pointer"


_templates: list[_Template] | None = None
# Sizes tried for the cursor, relative to the system image. Anything much below 1 is a few pixels that would match
# almost any background; the screen is analysed at about its own resolution, so a real cursor is 0.9-1.6.
SCALES = [round(0.9 + 0.05 * i, 2) for i in range(15)]


def cursor_templates() -> list[_Template]:
    """The system's arrow, text and hand cursors, at point size. Empty where AppKit isn't available."""
    global _templates
    if _templates is not None:
        return _templates
    _templates = []
    try:
        import AppKit
        import cv2
    except ImportError:
        return _templates
    # Without an application object, NSCursor.arrowCursor() and IBeamCursor() return None (the hand doesn't).
    AppKit.NSApplication.sharedApplication()
    for name, make in (("arrow", AppKit.NSCursor.arrowCursor), ("ibeam", AppKit.NSCursor.IBeamCursor),
                       ("hand", AppKit.NSCursor.pointingHandCursor)):
        try:
            cursor = make()
            image = cursor.image()
            rep = AppKit.NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation())
            png = rep.representationUsingType_properties_(AppKit.NSPNGFileType, {})
            rgba = cv2.imdecode(np.frombuffer(bytes(png), np.uint8), cv2.IMREAD_UNCHANGED)
            size, hot = image.size(), cursor.hotSpot()
            w, h = max(1, round(size.width)), max(1, round(size.height))
            rgba = cv2.resize(rgba, (w, h), interpolation=cv2.INTER_AREA)
            gray = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
            mask = (rgba[:, :, 3] > 160).astype(np.float32)
            if mask.sum() >= 12:
                _templates.append(_Template(name, gray, mask, (float(hot.x), float(hot.y))))
        except Exception:  # noqa: BLE001 - a missing cursor shape just means one fewer template
            continue
    return _templates


@dataclass
class Found:
    x: float  # pixels, in the analysed frame
    y: float
    score: float
    scale: float


def find_cursor(gray: np.ndarray, templates: list[_Template], scales: list[float], threshold: float) -> Found | None:
    """Best template match in a uint8 grey frame, or None when nothing is good enough.

    Score is the mean squared grey-level difference over the cursor's opaque pixels (0 = identical)."""
    import cv2

    img = gray.astype(np.float32) / 255
    best: Found | None = None
    for tpl in templates:
        for s in scales:
            g = cv2.resize(tpl.gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s != 1 else tpl.gray
            m = cv2.resize(tpl.mask, None, fx=s, fy=s, interpolation=cv2.INTER_NEAREST) if s != 1 else tpl.mask
            if g.shape[0] >= img.shape[0] or g.shape[1] >= img.shape[1] or m.sum() < 8:
                continue
            res = cv2.matchTemplate(img, g, cv2.TM_SQDIFF, mask=m) / m.sum()
            y, x = np.unravel_index(int(np.argmin(res)), res.shape)
            score = float(res[y, x])
            if best is None or score < best.score:
                best = Found(x + tpl.hot[0] * s, y + tpl.hot[1] * s, score, s)
    return best if best and best.score <= threshold else None


def screen_change(prev: np.ndarray, cur: np.ndarray, ignore: list[tuple[float, float]]) -> tuple[float, float, float] | None:
    """Where the picture changed between two grey frames, as (x, y, area), x and y being fractions of the frame.

    The cursor's old and new positions are ignored (a moving pointer is not typing). The centre is that of the
    largest changed region; `area` is the share of the frame that changed, so a page turn reads as large."""
    import cv2

    h, w = cur.shape
    diff = cv2.GaussianBlur(cv2.absdiff(prev, cur), (5, 5), 0)
    changed = (diff > 24).astype(np.uint8)
    r = max(12, w // 60)
    for px, py in ignore:
        changed[max(0, int(py) - r):int(py) + r * 2, max(0, int(px) - r):int(px) + r * 2] = 0
    area = float(changed.mean())
    if area < 0.0003:
        return None
    blobs, _ = cv2.findContours(cv2.dilate(changed, np.ones((9, 25), np.uint8)), cv2.RETR_EXTERNAL,
                                cv2.CHAIN_APPROX_SIMPLE)
    x, y, bw, bh = cv2.boundingRect(max(blobs, key=cv2.contourArea))
    return (x + bw / 2) / w, (y + bh / 2) / h, area


def _frames(path: Path, start: float, length: float, fps: int, width: int, color: bool = False):
    """Frames at `fps` from `start`, scaled to about `width` pixels wide: yields (frame index, uint8 array), grey by
    default or BGR."""
    size = display_size(path)
    if not size:
        return
    aw = min(width, size[0]) // 2 * 2
    ah = round(size[1] * aw / size[0]) // 2 * 2
    n = 3 if color else 1
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", str(path),
           "-vf", f"fps={fps},scale={aw}:{ah},format={'bgr24' if color else 'gray'}", "-f", "rawvideo", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    try:
        i = 0
        while True:
            buf = proc.stdout.read(aw * ah * n)
            if len(buf) < aw * ah * n:
                break
            yield i, np.frombuffer(buf, np.uint8).reshape((ah, aw, 3) if color else (ah, aw))
            i += 1
    finally:
        proc.stdout.close()
        proc.kill()
        proc.wait()


def _cache_dir() -> Path:
    d = config.WORK / ".camera-cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _key(path: Path, *parts) -> str:
    return hashlib.sha1("|".join([str(path.resolve()), str(path.stat().st_mtime_ns), *map(str, parts)]).encode()).hexdigest()


def track(path: Path, start: float, length: float, settings: dict | None = None) -> list[Sample]:
    """Cursor and screen changes for `length` seconds of a recording from `start`. Cached per file version."""
    c = settings or cfg()
    cache = _cache_dir() / f"track-{_key(path, round(start, 2), round(length, 2), c['track_fps'], c['track_width'], c['cursor_threshold'])}.json"
    if cache.exists():
        return [Sample(**s) for s in json.loads(cache.read_text())]
    templates = cursor_templates()
    grid = SCALES
    scales = grid
    samples: list[Sample] = []
    prev = None
    last: tuple[float, float] | None = None
    fps = int(c["track_fps"])
    for i, gray in _frames(path, start, length, fps, int(c["track_width"])):
        h, w = gray.shape
        s = Sample(t=round(i / fps, 3))
        found = find_cursor(gray, templates, scales, c["cursor_threshold"]) if templates else None
        if found:
            scales = [x for x in grid if abs(x - found.scale) <= 0.1]  # its size doesn't change within a recording
            s.cx, s.cy = found.x / w, found.y / h
        if prev is not None:
            ignore = [p for p in ((found.x, found.y) if found else None, last) if p]
            change = screen_change(prev, gray, ignore)
            if change:
                s.ax, s.ay, s.area = change
        last = (found.x, found.y) if found else None
        prev = gray
        samples.append(s)
    samples = drop_isolated_cursors(samples)
    cache.write_text(json.dumps([asdict(s) for s in samples]))
    return samples


def drop_isolated_cursors(samples: list[Sample], max_jump: float = 0.12) -> list[Sample]:
    """A real cursor is still there a tenth of a second later, close by; a lone hit is background that looked like
    one. Detections with no neighbour in the frames either side (within `max_jump` of the screen) are dropped."""
    keep = []
    for i, s in enumerate(samples):
        near = [samples[j] for j in (i - 1, i + 1) if 0 <= j < len(samples) and samples[j].cx is not None]
        keep.append(s.cx is not None and any(abs(n.cx - s.cx) + abs(n.cy - s.cy) <= max_jump for n in near))
    return [s if k else Sample(t=s.t, ax=s.ax, ay=s.ay, area=s.area) for s, k in zip(samples, keep)]


def cursor_share(samples: list[Sample]) -> float:
    return sum(s.cx is not None for s in samples) / len(samples) if samples else 0.0


# --- 2. what's said, and where it is on screen -----------------------------------------------------------------


@dataclass
class Target:
    t: float  # seconds from the start of the clip
    x: float
    y: float
    hold: float = 1.3  # how long the camera stays on it


Box = tuple[str, float, float, float, float]  # text, x, y, w, h (fractions, from the top-left)


def _stem(word: str) -> str:
    """A crude stem so "deadline" and "deadlines", "summary" and "summaries" compare equal."""
    w = re.sub(r"[^a-z0-9]", "", word.lower())
    if w.endswith("ies") and len(w) > 5:
        return w[:-3] + "y"
    for suffix in ("ing", "ed", "es", "s"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 4:
            w = w[: -len(suffix)]
            break
    return w[:-1] if w.endswith("e") and len(w) >= 5 else w


def _tokens(text: str) -> set[str]:
    return {_stem(t) for t in re.split(r"[^A-Za-z0-9]+", text) if len(t) >= 4 and t.lower() not in STOP}


def find_text(boxes: list[Box], wanted: str) -> Box | None:
    """The box whose text contains the wanted phrase (case-insensitive), else the one sharing the most words."""
    norm = " ".join(re.findall(r"[a-z0-9]+", wanted.lower()))
    if not norm:
        return None
    exact = [b for b in boxes if norm in " ".join(re.findall(r"[a-z0-9]+", b[0].lower()))]
    if exact:
        return min(exact, key=lambda b: len(b[0]))  # the tightest: a heading beats a paragraph that contains it
    want = _tokens(wanted)
    scored = [(len(want & _tokens(b[0])), b) for b in boxes]
    scored = [(n, b) for n, b in scored if n]
    return max(scored, key=lambda nb: (nb[0], nb[1][4]))[1] if scored else None


def match_words(words: list[tuple[str, float]], frames: list[tuple[float, list[Box]]], max_targets: int) -> list[Target]:
    """Spoken words (text, seconds into the clip) that name something on screen, as camera targets.

    A word matches a box when it is one of the box's words. Of several matches the tallest text wins (headings
    over body text); at most `max_targets` are kept, strongest first, at least a second apart."""
    if not frames:
        return []
    candidates: list[tuple[float, Target]] = []
    for text, t in words:
        stem = _stem(text)
        if len(stem) < 4 or text.lower().strip(".,!?;:") in STOP:
            continue
        _, boxes = min(frames, key=lambda f: abs(f[0] - t))
        hits = [b for b in boxes if stem in _tokens(b[0])]
        if hits:
            b = max(hits, key=lambda b: b[4])
            candidates.append((b[4], Target(t=t, x=b[1] + b[3] / 2, y=b[2] + b[4] / 2)))
    chosen: list[Target] = []
    for _, tg in sorted(candidates, key=lambda c: -c[0]):
        if len(chosen) < max_targets and all(abs(tg.t - o.t) >= 1.0 for o in chosen):
            chosen.append(tg)
    return sorted(chosen, key=lambda tg: tg.t)


def ocr_frames(path: Path, start: float, length: float, settings: dict | None = None) -> list[tuple[float, list[Box]]]:
    """Text boxes on a few frames across the stretch: [(seconds into the clip, boxes)]. Cached per file version."""
    c = settings or cfg()
    cache = _cache_dir() / f"ocr-{_key(path, round(start, 2), round(length, 2), c['ocr_fps'])}.json"
    if cache.exists():
        return [(t, [tuple(b) for b in boxes]) for t, boxes in json.loads(cache.read_text())]
    out: list[tuple[float, list[Box]]] = []
    count = max(1, round(length * c["ocr_fps"]))
    with tempfile.TemporaryDirectory() as tmp:
        for k in range(count):
            t = min(length, (k + 0.5) * length / count)
            png = Path(tmp) / f"{k}.png"
            try:
                moments._frame(path, start + t, png, width=2400)
            except subprocess.CalledProcessError:
                continue
            out.append((round(t, 2), moments.read_boxes(png)))
    cache.write_text(json.dumps(out))
    return out


# --- 3. planning -----------------------------------------------------------------------------------------------


def _spring(pos: float, vel: float, target: float, omega: float, h: float) -> tuple[float, float]:
    """One step of a critically damped spring: reaches the target without overshooting."""
    vel += (-2 * omega * vel - omega * omega * (pos - target)) * h
    return pos + vel * h, vel


def plan(samples: list[Sample], S: float, B: float, targets: list[Target] | None = None,
         settings: dict | None = None) -> list[CameraKey]:
    """Smooth camera keys (one per sample) for a recording of aspect S shown in a box of aspect B.

    Each moment the camera looks at, in order: a spoken target, typing or new content, the cursor, wherever it
    last looked. It zooms in when it has something to look at and settles, out for a page turn. Motion is a
    pair of critically damped springs in series, so it eases in and out and never jitters; a dead zone keeps small cursor wiggles
    from moving the shot. The view always stays inside the recording."""
    c = settings or cfg()
    targets = targets or []
    fps = int(c["track_fps"])
    ww0 = window_size(S, B, 1.0)[0]
    z_focus = min(c["max_zoom"], max(1.0, ww0 / c["focus_width"]))
    z_mid = 1.0 + (z_focus - 1.0) * 0.4
    omega = 5.0 / c["response_s"]  # two springs in series, so each is quicker than a single one would be
    settle = max(1, round(c["settle_s"] * fps))

    first = next(((s.cx, s.cy) for s in samples if s.cx is not None), None) or next(
        ((s.ax, s.ay) for s in samples if s.ax is not None), None) or (0.5, 0.5)
    x, y, z = *clamp_view(first[0], first[1], z_mid, S, B), z_mid
    vx = vy = vz = 0.0
    px, py, pz = x, y, z  # the first spring's output: a smoothed target that the camera itself then follows
    pvx = pvy = pvz = 0.0
    focus = (x, y)
    keys: list[CameraKey] = []
    recent: list[tuple[float, float]] = []
    dt = 1.0 / fps
    for i, s in enumerate(samples):
        t = i * dt
        target_zoom = z_mid
        active = [tg for tg in targets if tg.t - 0.25 <= t <= tg.t + tg.hold]
        if active:
            tg = max(active, key=lambda a: a.t)
            focus, target_zoom = (tg.x, tg.y), z_focus
        elif s.area > 0.35:  # a page turn or a big scroll: show it all
            target_zoom = 1.0
        elif s.ax is not None and s.area < 0.12:  # typing or something appearing
            focus, target_zoom = (s.ax, s.ay), z_focus
        elif s.cx is not None:
            recent = [*recent, (s.cx, s.cy)][-settle:]
            still = len(recent) >= settle and max(abs(a - s.cx) + abs(b - s.cy) for a, b in recent) < 0.04
            moved = abs(s.cx - focus[0]) / window_size(S, B, z)[0] > c["dead_zone"] or \
                abs(s.cy - focus[1]) / window_size(S, B, z)[1] > c["dead_zone"]
            if moved:
                focus = (s.cx, s.cy)
            target_zoom = z_focus if still else z_mid
        fx, fy = clamp_view(focus[0], focus[1], target_zoom, S, B)
        for _ in range(4):  # a few small steps per sample keep the springs stable
            h = dt / 4
            px, pvx = _spring(px, pvx, fx, omega, h)
            py, pvy = _spring(py, pvy, fy, omega, h)
            pz, pvz = _spring(pz, pvz, target_zoom, omega, h)
            x, vx = _spring(x, vx, px, omega, h)  # a spring following a spring: eases in as well as out
            y, vy = _spring(y, vy, py, omega, h)
            z, vz = _spring(z, vz, pz, omega, h)
        z = min(c["max_zoom"], max(1.0, z))
        kx, ky = clamp_view(x, y, z, S, B)
        keys.append(CameraKey(t=round(t, 3), x=round(kx, 4), y=round(ky, 4), zoom=round(z, 3)))
    return keys


# --- putting it together ---------------------------------------------------------------------------------------


def camera_for(path: Path, width: int, height: int, src_start: float, length: float, box_aspect: float,
               words: list[tuple[str, float]] | None = None, hints: list[tuple[float, str]] | None = None,
               settings: dict | None = None, log=print) -> Camera | None:
    """A Camera for `length` seconds of a recording from `src_start`, or None if it isn't a screen recording.

    `words`: (word, seconds into the clip) as spoken over it. `hints`: (seconds into the clip, on-screen text) the
    planner wants the camera on."""
    c = settings or cfg()
    if not c["enabled"] or not path.exists() or length <= 0.5 or not width or not height:
        return None
    samples = track(path, src_start, length, c)
    frames: list[tuple[float, list[Box]]] = []
    if cursor_share(samples) < c["min_cursor_share"]:
        # No pointer (typing hides it): still a screen recording if there's a page of text on it.
        frames = ocr_frames(path, src_start, length, c)
        if sum(len(b[0]) for _, boxes in frames for b in boxes) < 60 * max(1, len(frames)) / 2:
            return None
    frames = frames or ocr_frames(path, src_start, length, c)
    targets: list[Target] = []
    for t, wanted in hints or []:
        _, boxes = min(frames, key=lambda f: abs(f[0] - t)) if frames else (0, [])
        hit = find_text(boxes, wanted)
        if hit:
            targets.append(Target(t=t, x=hit[1] + hit[3] / 2, y=hit[2] + hit[4] / 2))
    spoken = [w for w in (words or []) if all(abs(w[1] - tg.t) > 1.0 for tg in targets)]
    targets += match_words(spoken, frames, max(0, int(c["max_targets"]) - len(targets)))
    keys = plan(samples, width / height, box_aspect, sorted(targets, key=lambda tg: tg.t), c)
    return Camera(width=width, height=height, aspect=round(box_aspect, 4), keys=keys) if keys else None


# --- looking at the result ---------------------------------------------------------------------------------------


def view_at(cam: Camera, t: float) -> tuple[float, float, float]:
    """(x, y, zoom) `t` seconds into the clip: linear between keys, held at both ends (as in motion.ts cameraAt)."""
    keys = cam.keys
    if t <= keys[0].t:
        k = keys[0]
        v = (k.x, k.y, k.zoom)
    elif t >= keys[-1].t:
        k = keys[-1]
        v = (k.x, k.y, k.zoom)
    else:
        i = next(i for i, k in enumerate(keys) if k.t > t)
        a, b = keys[i - 1], keys[i]
        p = (t - a.t) / (b.t - a.t)
        v = (a.x + (b.x - a.x) * p, a.y + (b.y - a.y) * p, a.zoom + (b.zoom - a.zoom) * p)
    x, y = clamp_view(v[0], v[1], v[2], cam.width / cam.height, cam.aspect)
    return x, y, v[2]


def preview(path: Path, src_start: float, length: float, cam: Camera, out: Path, samples: list[Sample] | None = None,
            height: int = 540) -> Path:
    """An MP4 for tuning: the whole recording with the camera's window drawn on it (and the cursor, if tracked),
    next to what the camera actually shows."""
    import cv2

    fps = int(cfg()["track_fps"])
    S, B = cam.width / cam.height, cam.aspect
    out.parent.mkdir(parents=True, exist_ok=True)
    left_w = int(height * S) // 2 * 2
    right_w = int(height * B) // 2 * 2
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{left_w + right_w}x{height}",
         "-r", str(fps), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", str(out)],
        stdin=subprocess.PIPE)
    try:
        for i, frame in _frames(path, src_start, length, fps, 1920, color=True):
            x, y, z = view_at(cam, i / fps)
            ww, wh = window_size(S, B, z)
            fh, fw = frame.shape[:2]
            x0, y0 = int((x - ww / 2) * fw), int((y - wh / 2) * fh)
            x1, y1 = int((x + ww / 2) * fw), int((y + wh / 2) * fh)
            seen = cv2.resize(frame[max(0, y0):y1, max(0, x0):x1], (right_w, height), interpolation=cv2.INTER_AREA)
            whole = cv2.resize(frame, (left_w, height), interpolation=cv2.INTER_AREA)
            sx, sy = left_w / fw, height / fh
            cv2.rectangle(whole, (int(x0 * sx), int(y0 * sy)), (int(x1 * sx), int(y1 * sy)), (0, 255, 255), 3)
            smp = samples[i] if samples and i < len(samples) else None
            if smp and smp.cx is not None:
                cv2.circle(whole, (int(smp.cx * left_w), int(smp.cy * height)), 14, (0, 0, 255), 3)
            enc.stdin.write(np.hstack([whole, seen]).tobytes())
    finally:
        enc.stdin.close()
        enc.wait()
    return out
