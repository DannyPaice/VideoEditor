"""Cut the speaker out of their background: a transparent video the renderer draws in front of b-roll.

Two ways, chosen by `config.yaml` `cutout.method`:
  vision    - Apple's person segmentation (any room, no green screen). Frame by frame at the master's size, then the
              edge is feathered and damped over time so it doesn't shimmer.
  chromakey - for footage shot against a real green screen: ffmpeg's chromakey plus despill.
The result is VP9 WebM with alpha, made once per master (cached on the master's mtime and the settings).
"""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import numpy as np

from . import config
from .ingest import probe, publish_to_render

METHODS = ("vision", "chromakey")


def cfg() -> dict:
    return config.load().get("cutout") or {}


# --- edge handling (pure; tested without Apple Vision) ---------------------------------------------------------


def fill_holes(mask: np.ndarray, threshold: float = 0.35, max_share: float = 0.08) -> np.ndarray:
    """Close gaps the person is wrapped around: a held prop is often left out of the person mask, which cuts a hole
    in the chest that flickers from frame to frame. Background regions that don't touch the frame edge and cover at
    most `max_share` of the frame are set to solid. Gaps that reach the edge (a hand on the hip, a gap under an arm)
    stay open, as does anything large."""
    import cv2

    background = (mask <= threshold).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(background, connectivity=4)
    h, w = mask.shape
    out = mask.copy()
    for i in range(1, count):
        x, y, bw, bh, area = stats[i]
        if x > 0 and y > 0 and x + bw < w and y + bh < h and area <= mask.size * max_share:
            out[labels == i] = 1.0
    return out


def refine(mask: np.ndarray, previous: np.ndarray | None, edge: dict) -> np.ndarray:
    """A float 0-1 alpha from a raw 0-1 mask: fill enclosed gaps, blur a few pixels so the cut edge is soft, tighten
    the middle of the ramp (so the soft edge doesn't read as a halo), then blend a little of the last frame in to
    damp flicker."""
    import cv2

    share = float(edge.get("fill_holes", 0.08))
    if share > 0:
        mask = fill_holes(mask, float(edge.get("fill_threshold", 0.35)), share)
    k = int(edge.get("feather_px", 3)) * 2 + 1
    m = cv2.GaussianBlur(mask, (k, k), 0) if k > 1 else mask
    lo = float(edge.get("contrast", 0.25))  # values below lo become 0, above 1 - lo become 1, smooth between
    t = np.clip((m - lo) / max(1e-6, 1 - 2 * lo), 0, 1)
    a = t * t * (3 - 2 * t)
    steady = float(edge.get("steady", 0.25))
    if previous is not None and steady > 0:
        a = (1 - steady) * a + steady * previous
    return a.astype(np.float32)


# --- Apple Vision ----------------------------------------------------------------------------------------------

_QUALITY = {"accurate": "VNGeneratePersonSegmentationRequestQualityLevelAccurate",
            "balanced": "VNGeneratePersonSegmentationRequestQualityLevelBalanced",
            "fast": "VNGeneratePersonSegmentationRequestQualityLevelFast"}


class Segmenter:
    """One person-segmentation request per frame. The mask comes back at a fixed 3:4 shape whatever the frame is
    (the model stretches its input), so resizing it straight to the frame size lines it up again."""

    def __init__(self, quality: str = "accurate"):
        try:
            import Quartz
            import Vision
        except ImportError as e:
            raise RuntimeError("Person cut-out needs macOS (Apple Vision); use cutout.method: chromakey with a "
                               "green screen elsewhere") from e
        self.Vision, self.Quartz = Vision, Quartz
        self.level = getattr(Vision, _QUALITY.get(quality, _QUALITY["accurate"]))

    def mask(self, bgr: np.ndarray) -> np.ndarray:
        """0-1 float mask at the frame's own size."""
        import cv2
        from Foundation import NSData

        ok, jpg = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 92])
        data = NSData.dataWithBytes_length_(jpg.tobytes(), len(jpg))
        handler = self.Vision.VNImageRequestHandler.alloc().initWithData_options_(data, None)
        # `init` and `new` are unavailable on this class; it must be created with a completion handler (None is fine).
        request = self.Vision.VNGeneratePersonSegmentationRequest.alloc().initWithCompletionHandler_(None)
        request.setQualityLevel_(self.level)
        request.setOutputPixelFormat_(self.Quartz.kCVPixelFormatType_OneComponent8)
        done, err = handler.performRequests_error_([request], None)
        if not done or not request.results():
            raise RuntimeError(f"person segmentation failed: {err}")
        pixels = request.results()[0].pixelBuffer()
        self.Quartz.CVPixelBufferLockBaseAddress(pixels, 1)
        try:
            w, h = self.Quartz.CVPixelBufferGetWidth(pixels), self.Quartz.CVPixelBufferGetHeight(pixels)
            stride = self.Quartz.CVPixelBufferGetBytesPerRow(pixels)
            base = self.Quartz.CVPixelBufferGetBaseAddress(pixels)
            raw = np.frombuffer(base.as_buffer(stride * h), np.uint8).reshape(h, stride)[:, :w].copy()
        finally:
            self.Quartz.CVPixelBufferUnlockBaseAddress(pixels, 1)
        return cv2.resize(raw, (bgr.shape[1], bgr.shape[0]), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255


def _encode_command(out: Path, size: tuple[int, int], fps: float) -> list[str]:
    return ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{size[0]}x{size[1]}",
            "-r", f"{fps}", "-i", "-", "-an", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "24",
            "-row-mt", "1", "-deadline", "good", "-cpu-used", "4", "-auto-alt-ref", "0", str(out)]


Ranges = list[tuple[float, float]]  # seconds of the master (source time)


def source_ranges(edl, pad: float = 0.15) -> Ranges:
    """The stretches of the master that "behind" clips actually show, with a little padding either side. Output time
    maps to source time through the kept segments; the cold open pushes the first segment later."""
    clips = [(b.start, b.end) for b in edl.broll if b.mode == "behind"]
    spans: Ranges = []
    t = edl.cold_open.duration if edl.cold_open else 0.0
    for seg in edl.segments:
        length = seg.src_end - seg.src_start
        for start, end in clips:
            lo, hi = max(start, t), min(end, t + length)
            if hi > lo:
                spans.append((max(0.0, seg.src_start + (lo - t) - pad), seg.src_start + (hi - t) + pad))
        t += length
    spans.sort()
    merged: Ranges = []
    for a, b in spans:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return [(round(a, 3), round(b, 3)) for a, b in merged]


def _cut_with_vision(master: Path, out: Path, c: dict, log=print, ranges: Ranges | None = None) -> None:
    """Cut out the speaker. With `ranges`, only those stretches are segmented (the slow part); every other frame is
    written fully transparent, because nothing will draw it."""
    info = next(s for s in probe(master)["streams"] if s["codec_type"] == "video")
    w, h = int(info["width"]), int(info["height"])
    num, den = (info.get("r_frame_rate") or "30/1").split("/")
    fps = float(num) / float(den or 1)
    total = int(float(probe(master)["format"]["duration"]) * fps)
    seg = Segmenter(c.get("quality", "accurate"))
    edge = c.get("edge", {})
    reader = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(master), "-an", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                              stdout=subprocess.PIPE)
    writer = subprocess.Popen(_encode_command(out, (w, h), fps), stdin=subprocess.PIPE)
    previous = None
    done = 0
    blank = bytes(w * h * 4)
    try:
        while True:
            buf = reader.stdout.read(w * h * 3)
            if len(buf) < w * h * 3:
                break
            t = done / fps
            if ranges is not None and not any(a <= t < b for a, b in ranges):
                writer.stdin.write(blank)
                previous = None
            else:
                frame = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
                alpha = refine(seg.mask(frame), previous, edge)
                previous = alpha
                writer.stdin.write(np.dstack([frame, (alpha * 255).astype(np.uint8)]).tobytes())
            done += 1
            if done % 150 == 0:
                log(f"  … {done}/{total} frames")
    finally:
        reader.stdout.close()
        reader.kill()
        reader.wait()
        writer.stdin.close()
        if writer.wait() != 0:
            out.unlink(missing_ok=True)
            raise RuntimeError("ffmpeg couldn't write the cut-out video")


def chroma_filter(c: dict) -> str:
    k = c.get("chroma", {})
    return (f"chromakey={k.get('color', '0x00ff00')}:{k.get('similarity', 0.14)}:{k.get('blend', 0.08)},"
            "format=gbrap,despill=type=green:mix=0.5:expand=0.2,format=yuva420p")


def _cut_with_chromakey(master: Path, out: Path, c: dict) -> None:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(master), "-an", "-vf", chroma_filter(c),
                    "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "24", "-auto-alt-ref", "0", str(out)],
                   check=True, capture_output=True)


# --- the cached result -----------------------------------------------------------------------------------------


def settings_key(master: Path, ranges: Ranges | None = None) -> str:
    c = cfg()
    parts = [str(master.resolve()), str(master.stat().st_mtime_ns), c.get("method", "vision"), c.get("quality", ""),
             repr(sorted((c.get("edge") or {}).items())), repr(sorted((c.get("chroma") or {}).items())),
             repr(ranges)]
    return hashlib.sha1("|".join(parts).encode()).hexdigest()


def make(video_id: str, master: Path | None = None, log=print, ranges: Ranges | None = None) -> str:
    """The cut-out for a video's master, made now if there isn't a current one. Returns its path under render/public/.

    `ranges` (source seconds, see `source_ranges`) limits the work to the stretches that will be shown; None = all.
    A different set of ranges is a different cut-out, so it is made again."""
    c = cfg()
    method = c.get("method", "vision")
    if method not in METHODS:
        raise ValueError(f"cutout.method must be one of {METHODS}, got {method!r}")
    wd = config.work_dir(video_id)
    master = master or wd / "master.mp4"
    out, stamp = wd / "cutout.webm", wd / ".cutout-stamp"
    key = settings_key(master, ranges)
    if not (out.exists() and stamp.exists() and stamp.read_text() == key):
        shown = f"{sum(b - a for a, b in ranges):.0f} s of it" if ranges is not None else "all of it"
        log(f"• cutting the speaker out ({method}, {shown}); about 4 s per second shown")
        tmp = out.with_suffix(".partial.webm")
        try:
            (_cut_with_vision(master, tmp, c, log, ranges) if method == "vision" else _cut_with_chromakey(master, tmp, c))
            tmp.replace(out)
        finally:
            tmp.unlink(missing_ok=True)
        stamp.write_text(key)
    return publish_to_render(out, f"media/{video_id}.cutout.webm")


def sample_times(duration: float, count: int, ranges: Ranges | None = None) -> list[float]:
    """`count` evenly spaced times across the video, or across just the `ranges` that have a cut-out in them."""
    if not ranges:
        return [duration * (k + 0.5) / count for k in range(count)]
    total = sum(b - a for a, b in ranges)
    times = []
    for k in range(count):
        left = total * (k + 0.5) / count
        for a, b in ranges:
            if left <= b - a:
                times.append(a + left)
                break
            left -= b - a
    return times


def contact_sheet(video_id: str, count: int = 6, out: Path | None = None, ranges: Ranges | None = None) -> Path:
    """The cut-out composited on bright green at `count` points, for checking the edges by eye."""
    import cv2

    wd = config.work_dir(video_id)
    cut = wd / "cutout.webm"
    duration = float(probe(cut)["format"]["duration"])
    tiles = []
    for t in sample_times(duration, count, ranges):
        # libvpx-vp9 decodes the alpha channel; ffmpeg's own VP9 decoder drops it.
        raw = subprocess.run(["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-ss", f"{t:.2f}", "-i", str(cut),
                              "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True).stdout
        img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_UNCHANGED)
        if img is None or img.shape[2] < 4:
            raise RuntimeError("the cut-out has no transparency (a decoder problem, not the footage)")
        a = img[..., 3:4].astype(np.float32) / 255
        green = np.full_like(img[..., :3], (60, 200, 60))
        tiles.append(cv2.resize((img[..., :3] * a + green * (1 - a)).astype(np.uint8), None, fx=0.3, fy=0.3))
    out = out or wd / "cutout-check.jpg"
    cv2.imwrite(str(out), np.hstack(tiles))
    return out
