"""Cut the speaker out of their background: a transparent video the renderer draws in front of b-roll.

The colours come from Remotion itself. It draws the speaker from the master with its own colour handling (phone
footage is HLG HDR, which it tone-maps), and a cut-out made any other way comes out a different colour: pale, in the
measured case. So the speaker alone is rendered through Remotion for just the stretches that need it, and the matte
is applied to *those* frames. Whatever Remotion does to colours, the cut-out gets the same, for any footage.

Two ways to find the speaker, chosen by `config.yaml` `cutout.method`:
  vision    - Apple's person segmentation (any room, no green screen), then the edge is cleaned up.
  chromakey - for footage shot against a real green screen.
The result is VP9 WebM with alpha on the *output* timeline (frame n of the file is frame n of the video; it is
transparent wherever no "behind" clip is showing), made once per plan and cached.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from . import config
from .edl import EDL
from .ingest import probe, publish_to_render

METHODS = ("vision", "chromakey")
# Bump when the way the file is made changes, so cut-outs made the old way are made again, not reused.
# 3: colours come from Remotion's own render of the speaker, and the file is on the output timeline.
VERSION = 3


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


# --- a real green screen ---------------------------------------------------------------------------------------


def key_green(bgr: np.ndarray, similarity: float = 0.25, blend: float = 0.1, color: str = "0x00ff00",
              despill: float = 0.8) -> tuple[np.ndarray, np.ndarray]:
    """(frame with the green spill removed, alpha 0-1) for footage shot in front of a green screen.

    Distance from the key colour is measured in the colour plane only (Cr, Cb), so shadows and creases in the screen
    don't leak through: at most `similarity` is fully transparent, then alpha rises over `blend` to fully solid.
    Spill is the green a pixel has beyond the average of its red and blue; `despill` removes that share of it."""
    import cv2

    key = int(color, 16)
    key_bgr = np.uint8([[[key & 255, (key >> 8) & 255, (key >> 16) & 255]]])
    ycrcb = cv2.cvtColor(bgr, cv2.COLOR_BGR2YCrCb).astype(np.float32)
    k = cv2.cvtColor(key_bgr, cv2.COLOR_BGR2YCrCb)[0, 0].astype(np.float32)
    distance = np.hypot(ycrcb[..., 1] - k[1], ycrcb[..., 2] - k[2]) / 255.0
    alpha = np.clip((distance - similarity) / max(blend, 1e-6), 0, 1).astype(np.float32)
    out = bgr.astype(np.float32)
    spill = np.maximum(out[..., 1] - (out[..., 0] + out[..., 2]) / 2, 0)
    out[..., 1] -= spill * despill
    return np.clip(out, 0, 255).astype(np.uint8), alpha


# --- which frames, and where the colours come from -------------------------------------------------------------


Frames = list[tuple[int, int]]  # [start, end) output frames


def behind_ranges(edl: EDL, merge_gap_s: float = 1.5) -> Frames:
    """Output frame ranges where a "behind" clip is showing. Ranges closer than `merge_gap_s` are joined, so one
    Remotion render covers them."""
    spans = sorted((round(b.start * edl.fps), round(b.end * edl.fps)) for b in edl.broll if b.mode == "behind")
    merged: Frames = []
    gap = round(merge_gap_s * edl.fps)
    for a, b in spans:
        if merged and a - merged[-1][1] <= gap:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


def plain_edl(edl: EDL) -> EDL:
    """The same timeline with only the speaker on it: no b-roll, graphics, pop-ups, captions or sound, and a format
    with no push-in, so the speaker is drawn at full size exactly as Remotion draws it. The cold open stays (it
    shifts when the speech starts) and is harmless, as no "behind" clip overlaps it."""
    plain = edl.model_copy(deep=True)
    plain.format = "notebook-v1"
    plain.broll, plain.popups, plain.graphics, plain.zooms, plain.sfx = [], [], [], [], []
    plain.words, plain.cutout, plain.hook, plain.music, plain.cover = [], None, "", None, None
    for seg in plain.segments:
        seg.zoom = 1.0
    return plain


def render_speaker(edl: EDL, frames: tuple[int, int], out_dir: Path, props: Path, log=print) -> list[Path]:
    """Remotion's own frames of the speaker alone for output frames [a, b), as PNGs in `out_dir`, in order."""
    a, b = frames
    subprocess.run(["npx", "remotion", "render", "src/index.ts", "Reel", str(out_dir), f"--props={props}", "--sequence",
                    "--image-format=png", f"--frames={a}-{b - 1}", "--log=error"], cwd=config.RENDER, check=True)
    files = sorted(out_dir.glob("*.png"))
    if len(files) != b - a:
        raise RuntimeError(f"Remotion drew {len(files)} frames of the speaker, expected {b - a}")
    return files


def _encoder(out: Path, size: tuple[int, int], fps: float) -> list[str]:
    """Raw BGRA in, VP9 with alpha out, as ordinary SDR (BT.709) video. It must *not* carry HDR tags: Remotion
    tone-maps tagged HDR and then drops the alpha."""
    return ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{size[0]}x{size[1]}",
            "-r", f"{fps}", "-i", "-", "-an", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuva420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
            "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "24", "-row-mt", "1", "-deadline", "good", "-cpu-used", "4",
            "-auto-alt-ref", "0", str(out)]


def _cut(edl: EDL, out: Path, c: dict, log=print) -> None:
    import cv2

    method = c.get("method", "vision")
    w, h, fps = edl.width, edl.height, edl.fps
    total = round(edl.duration * fps)
    ranges = behind_ranges(edl)
    segmenter = Segmenter(c.get("quality", "accurate")) if method == "vision" else None
    edge, chroma = c.get("edge", {}), c.get("chroma", {})
    blank = bytes(w * h * 4)
    writer = subprocess.Popen(_encoder(out, (w, h), fps), stdin=subprocess.PIPE)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            props = Path(tmp) / "props.json"
            props.write_text(json.dumps({"edl": plain_edl(edl).model_dump(mode="json")}))
            at = 0
            for k, (a, b) in enumerate(ranges):
                for _ in range(at, a):
                    writer.stdin.write(blank)
                log(f"  • drawing the speaker through Remotion (frames {a}-{b - 1})")
                files = render_speaker(edl, (a, b), Path(tmp) / f"r{k}", props, log)
                previous = None
                for n, path in enumerate(files):
                    frame = cv2.imread(str(path), cv2.IMREAD_COLOR)
                    if frame.shape[:2] != (h, w):
                        raise RuntimeError(f"Remotion's frame is {frame.shape[1]}x{frame.shape[0]}, expected {w}x{h}")
                    if method == "vision":
                        alpha = refine(segmenter.mask(frame), previous, edge)
                        previous = alpha
                    else:
                        frame, alpha = key_green(frame, **{key: chroma[key] for key in ("similarity", "blend", "color",
                                                                                          "despill") if key in chroma})
                    writer.stdin.write(np.dstack([frame, (alpha * 255).astype(np.uint8)]).tobytes())
                    if (n + 1) % 60 == 0:
                        log(f"  … {n + 1}/{len(files)} frames")
                at = b
            for _ in range(at, total):
                writer.stdin.write(blank)
    finally:
        writer.stdin.close()
        if writer.wait() != 0:
            out.unlink(missing_ok=True)
            raise RuntimeError("ffmpeg couldn't write the cut-out video")


# --- the cached result -----------------------------------------------------------------------------------------


def settings_key(edl: EDL, master: Path) -> str:
    """What the file depends on: the footage, the settings, the version, and which frames are cut out. Hand-editing
    a "behind" clip's timing, or anything that moves the speech, changes this."""
    c = cfg()
    parts = [str(master.resolve()), str(master.stat().st_mtime_ns), c.get("method", "vision"), c.get("quality", ""),
             repr(sorted((c.get("edge") or {}).items())), repr(sorted((c.get("chroma") or {}).items())),
             repr(behind_ranges(edl)), repr([(s.src_start, s.src_end) for s in edl.segments]),
             repr(edl.cold_open.duration if edl.cold_open else 0), f"{edl.width}x{edl.height}@{edl.fps}", f"v{VERSION}"]
    return hashlib.sha1("|".join(parts).encode()).hexdigest()


def make(video_id: str, edl: EDL, log=print) -> str:
    """The cut-out for a plan, made now if there isn't a current one. Returns its path under render/public/."""
    c = cfg()
    method = c.get("method", "vision")
    if method not in METHODS:
        raise ValueError(f"cutout.method must be one of {METHODS}, got {method!r}")
    wd = config.work_dir(video_id)
    out, stamp = wd / "cutout.webm", wd / ".cutout-stamp"
    key = settings_key(edl, wd / "master.mp4")
    if not (out.exists() and stamp.exists() and stamp.read_text() == key):
        frames = sum(b - a for a, b in behind_ranges(edl))
        log(f"• cutting the speaker out ({method}, {frames / edl.fps:.0f} s of video); about 8 s per second shown")
        tmp = out.with_suffix(".partial.webm")
        try:
            _cut(edl, tmp, c, log)
            tmp.replace(out)
        finally:
            tmp.unlink(missing_ok=True)
        stamp.write_text(key)
    return publish_to_render(out, f"media/{video_id}.cutout.webm")


def sample_times(frames: Frames, fps: float, count: int) -> list[float]:
    """`count` evenly spaced times (seconds) across the frames that have a cut-out in them."""
    total = sum(b - a for a, b in frames)
    times = []
    for k in range(count):
        left = total * (k + 0.5) / count
        for a, b in frames:
            if left < b - a:
                times.append((a + left) / fps)
                break
            left -= b - a
    return times


def contact_sheet(video_id: str, edl: EDL, count: int = 6, out: Path | None = None) -> Path:
    """The cut-out composited on bright green at `count` points, for checking the edges by eye."""
    import cv2

    wd = config.work_dir(video_id)
    cut = wd / "cutout.webm"
    tiles = []
    for t in sample_times(behind_ranges(edl), edl.fps, count):
        # libvpx-vp9 decodes the alpha channel; ffmpeg's own VP9 decoder drops it.
        raw = subprocess.run(["ffmpeg", "-v", "error", "-c:v", "libvpx-vp9", "-ss", f"{t:.3f}", "-i", str(cut),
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
