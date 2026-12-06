"""Normalise raw footage to a constant-frame-rate 9:16 master and extract analysis audio."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import config


@dataclass
class Ingested:
    video_id: str
    master: Path  # CFR 1080x1920 H.264, what Remotion renders from
    wav: Path  # 16 kHz mono, what Whisper listens to
    duration: float


def video_id_for(path: Path) -> str:
    return re.sub(r"[^a-z0-9-]+", "-", path.stem.lower()).strip("-")


def probe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout
    return json.loads(out)


def display_size(path: Path) -> tuple[int, int] | None:
    """Width and height as shown: phone clips are often stored sideways with a rotation flag."""
    try:
        stream = next(s for s in probe(path)["streams"] if s.get("codec_type") == "video")
        w, h = stream["width"], stream["height"]
        rotation = next((abs(int(d["rotation"])) for d in stream.get("side_data_list", []) if "rotation" in d), 0)
        return (h, w) if rotation % 180 == 90 else (w, h)
    except (subprocess.CalledProcessError, StopIteration, KeyError, ValueError, FileNotFoundError):
        return None


def _run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, capture_output=True)


def ingest(raw: Path, size: tuple[int, int] | None = None) -> Ingested:
    """`size` (width, height) overrides config.yaml output, e.g. 16:9 for a landscape brief."""
    cfg = config.load()["output"]
    vid = video_id_for(raw)
    wd = config.work_dir(vid)
    master, wav = wd / "master.mp4", wd / "audio.wav"

    # Cache on source mtime so re-planning never re-encodes.
    stamp = wd / ".ingest-stamp"
    w, h = size or (cfg["width"], cfg["height"])
    key = f"{raw.resolve()}:{raw.stat().st_mtime_ns}:{w}x{h}"
    if not (master.exists() and wav.exists() and stamp.exists() and stamp.read_text() == key):
        fps = cfg["fps"]
        # Scale-to-cover then centre-crop to the output shape (9:16 by default, 16:9 for landscape briefs).
        vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},setsar=1"
        _run(["ffmpeg", "-y", "-i", str(raw), "-vf", vf, "-c:v", "libx264", "-preset", "fast", "-crf", "16",
              "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(master)])
        _run(["ffmpeg", "-y", "-i", str(raw), "-vn", "-ac", "1", "-ar", "16000", str(wav)])
        stamp.write_text(key)

    publish_to_render(master, f"media/{vid}.mp4")
    duration = float(probe(master)["format"]["duration"])
    return Ingested(vid, master, wav, duration)


def publish_to_render(src: Path, rel: str) -> str:
    """Make a file visible to Remotion's staticFile() under render/public/. Returns the relative path."""
    dst = config.RENDER / "public" / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return rel
    dst.unlink(missing_ok=True)
    try:
        dst.hardlink_to(src)  # free on the same volume
    except OSError:
        shutil.copy2(src, dst)
    return rel
