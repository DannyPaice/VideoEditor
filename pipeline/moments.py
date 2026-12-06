"""Break long clips (screen recordings above all) into labelled moments the planner can pick from by number.

Each moment gets the text Apple Vision reads off the screen and one sentence from Claude about what is happening,
so "the Notion notes appearing" can be found in a 22-minute recording without anyone scrubbing it.

Results live in library/moments.json, not in the tracked library/index.json: text read off a screen can be
personal (bills, email addresses). Entries are keyed by path and file mtime, so each clip is analysed once.
"""

from __future__ import annotations

import base64
import json
import math
import re
import subprocess
import tempfile
from pathlib import Path

from pydantic import BaseModel

from . import claude, config

_warned = False  # say once if Apple Vision fails, instead of silently indexing with no screen text
MOMENTS = config.LIBRARY / "moments.json"
VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".webm"}
DEFAULTS = {
    "enabled": True,
    "min_seconds": 12.0,  # shorter clips are used whole, no moments
    "min_moment_s": 2.0,  # a scene change this close to the previous one doesn't start a new moment
    "max_moments": 40,  # about; long still stretches are split so a static screen still has several
    "scene_threshold": 0.1,  # ffmpeg scene score (0-1) that counts as the screen changing
    "batch": 8,  # frames described per Claude call
    "text_chars": 220,  # screen text kept per moment
}


class Moment(BaseModel):
    start: float  # seconds into the clip
    end: float
    description: str = ""  # one sentence from Claude; empty when vision was off or unavailable
    text: str = ""  # what's written on the screen, from Apple Vision (empty when it isn't available)


class _Described(BaseModel):
    descriptions: list[str]


def cfg() -> dict:
    return {**DEFAULTS, **(config.load().get("moments") or {})}


def eligible(path: Path, duration: float) -> bool:
    c = cfg()
    return bool(c["enabled"]) and path.suffix.lower() in VIDEO_EXTS and duration >= c["min_seconds"]


def fmt_time(t: float) -> str:
    t = int(round(t))
    return f"{t // 60}:{t % 60:02d}"


# --- where the moments are -------------------------------------------------------------------------------------


def scene_changes(path: Path, threshold: float) -> list[float]:
    """Times (seconds) where the picture changes a lot. Scanned at 2 fps and low resolution, so it's quick."""
    vf = f"fps=2,scale=320:-2,select=gt(scene\\,{threshold}),showinfo"
    out = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-vf", vf, "-an", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    return [float(m) for m in re.findall(r"pts_time:([0-9.]+)", out)]


def split(duration: float, changes: list[float], min_len: float = 2.0, max_moments: int = 40,
          ) -> list[tuple[float, float]]:
    """Contiguous (start, end) spans covering 0..duration.

    A change starts a new span only if it leaves at least `min_len` either side; spans are merged (shortest first)
    down to `max_moments`, then any span much longer than average is cut into equal parts so a screen that never
    changes still has several moments to pick from."""
    bounds = [0.0]
    for c in sorted(changes):
        if c - bounds[-1] >= min_len and duration - c >= min_len:
            bounds.append(c)
    bounds.append(duration)
    spans = list(zip(bounds, bounds[1:]))
    def length(k: int) -> float:
        return spans[k][1] - spans[k][0]

    while len(spans) > max_moments:
        i = min(range(len(spans)), key=length)  # the shortest span joins whichever neighbour is shorter
        if i == 0:
            j = 0
        elif i == len(spans) - 1:
            j = i - 1
        else:
            j = i - 1 if length(i - 1) < length(i + 1) else i
        spans[j:j + 2] = [(spans[j][0], spans[j + 1][1])]
    longest = max(15.0, duration / max_moments * 2)
    out: list[tuple[float, float]] = []
    for a, b in spans:
        n = max(1, math.ceil((b - a) / longest))
        out += [(a + (b - a) * k / n, a + (b - a) * (k + 1) / n) for k in range(n)]
    return [(round(a, 2), round(b, 2)) for a, b in out]


# --- what's in them --------------------------------------------------------------------------------------------


def _frame(path: Path, t: float, out: Path, width: int | None = None) -> None:
    vf = ["-vf", f"scale='min({width},iw)':-2"] if width else []
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(path), "-frames:v", "1", *vf, str(out)],
                   check=True, capture_output=True)


def read_boxes(image: Path) -> list[tuple[str, float, float, float, float]]:
    """Text Apple Vision finds in an image, with where it is: (text, x, y, w, h) as fractions of the image, measured
    from the top-left. Empty where Vision isn't available (not macOS) or fails."""
    global _warned
    try:
        import Vision
        from Foundation import NSURL
    except ImportError:
        return []
    try:
        # Options must be None: an empty dict raises "NSInvalidArgumentException - key does not exist".
        handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(NSURL.fileURLWithPath_(str(image)), None)
        request = Vision.VNRecognizeTextRequest.alloc().init()
        request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
        request.setUsesLanguageCorrection_(True)
        ok, err = handler.performRequests_error_([request], None)
        if not ok:
            raise RuntimeError(err)
        found = []
        for obs in request.results() or []:
            top = obs.topCandidates_(1)
            if top:
                box = obs.boundingBox()  # normalised, origin at the bottom-left
                x, y, w, h = (float(v) for v in (box.origin.x, box.origin.y, box.size.width, box.size.height))
                found.append((str(top[0].string()), x, 1 - y - h, w, h))
        return found
    except Exception as e:  # noqa: BLE001 - OCR is a bonus; never stop indexing over it, but say it isn't working
        if not _warned:
            _warned = True
            print(f"  ! couldn't read text on screen (Apple Vision): {e}")
        return []


def read_text(image: Path) -> list[str]:
    """Lines of text Apple Vision finds in an image (see read_boxes)."""
    return [text for text, *_ in read_boxes(image)]


def clean_text(lines: list[str], limit: int) -> str:
    """Distinct, readable lines joined with ' | ', cut to `limit` characters."""
    seen: set[str] = set()
    keep = []
    for line in lines:
        s = " ".join(line.split())
        if len(s) < 3 or not re.search(r"[A-Za-z0-9]{2}", s) or s.lower() in seen:
            continue
        seen.add(s.lower())
        keep.append(s)
    text = " | ".join(keep)
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


DESCRIBE_SYSTEM = (
    "You label moments of a screen recording or video for a video editor's search index. For each frame, in order, "
    "write ONE short sentence saying what is on screen and what is happening (the app or page, and the key content). "
    "Don't copy personal details such as email addresses, full names or money amounts. Return exactly one "
    "description per frame.")


def describe(frames: list[bytes]) -> list[str]:
    """One sentence per frame (JPEG bytes). Raises ClaudeUnavailable if the API can't be used."""
    out: list[str] = []
    size = int(cfg()["batch"])
    for i in range(0, len(frames), size):
        chunk = frames[i:i + size]
        content: list[dict] = []
        for k, jpeg in enumerate(chunk, 1):
            content.append({"type": "text", "text": f"Frame {k}:"})
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                         "data": base64.standard_b64encode(jpeg).decode()}})
        content.append({"type": "text", "text": f"Describe these {len(chunk)} frames."})
        got = claude.ask(content, _Described, system=DESCRIBE_SYSTEM, effort="low").descriptions
        out += [d.strip() for d in got[:len(chunk)]] + [""] * (len(chunk) - len(got))
    return out


def _jpeg(path: Path, t: float) -> bytes:
    return subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(path), "-frames:v", "1", "-vf", "scale=896:-2",
         "-f", "image2", "-c:v", "mjpeg", "-"], check=True, capture_output=True).stdout


def analyse(path: Path, duration: float, use_vision: bool = True, log=print) -> tuple[list[Moment], bool]:
    """Moments for one clip, and whether they're complete (False when descriptions were wanted but unavailable)."""
    c = cfg()
    spans = split(duration, scene_changes(path, c["scene_threshold"]), c["min_moment_s"], c["max_moments"])
    texts: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        for a, b in spans:  # read the screen once it has settled, a little before the moment ends
            png = Path(tmp) / "f.png"
            _frame(path, a + (b - a) * 0.7, png, width=2400)
            texts.append(clean_text(read_text(png), int(c["text_chars"])))
    descriptions = [""] * len(spans)
    complete = True
    if use_vision:
        try:
            descriptions = describe([_jpeg(path, (a + b) / 2) for a, b in spans])
        except (claude.ClaudeUnavailable, subprocess.CalledProcessError) as e:
            log(f"  ! couldn't describe {path.name}: {e}")
            complete = False
    return [Moment(start=a, end=b, description=d, text=t) for (a, b), d, t in zip(spans, descriptions, texts)], complete


# --- the cache -------------------------------------------------------------------------------------------------


def load_all() -> dict[str, dict]:
    """{library path: {"mtime_ns": int, "moments": [...]}}"""
    return json.loads(MOMENTS.read_text()) if MOMENTS.exists() else {}


def save_all(data: dict[str, dict]) -> None:
    MOMENTS.write_text(json.dumps(data, indent=1))


def for_asset(rel: str, path: Path, mtime_ns: int, duration: float, use_vision: bool = True, log=print) -> list[Moment]:
    """Cached moments for a library clip, analysing it first if the cache is missing or the file changed."""
    data = load_all()
    hit = data.get(rel)
    if hit and hit.get("mtime_ns") == mtime_ns and (hit.get("vision") or not use_vision):
        return [Moment(**m) for m in hit["moments"]]
    log(f"• finding moments in {rel} ({duration:.0f}s)")
    moments, complete = analyse(path, duration, use_vision, log)
    if complete:  # an incomplete result isn't kept, so the next `reel index` tries the descriptions again
        data[rel] = {"mtime_ns": mtime_ns, "vision": use_vision, "moments": [m.model_dump() for m in moments]}
        save_all(data)
    return moments


def attach(assets: list) -> None:
    """Give each asset the moments cached for its current file (anything stale is ignored)."""
    data = load_all()
    for a in assets:
        hit = data.get(a.path)
        if hit and hit.get("mtime_ns") == a.mtime_ns:
            a.moments = [Moment(**m) for m in hit["moments"]]
