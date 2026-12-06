"""Index library/ (b-roll, sfx, music, overlays) into library/index.json with searchable tags."""

from __future__ import annotations

import base64
import json
import re
import subprocess
from pathlib import Path

from pydantic import BaseModel, Field

from . import claude, config, moments
from .ingest import display_size, probe, publish_to_render
from .moments import Moment

KINDS = {
    "broll": {".mp4", ".mov", ".m4v", ".webm", ".png", ".jpg", ".jpeg", ".webp"},
    "sfx": {".wav", ".mp3", ".m4a", ".aac", ".ogg"},
    "music": {".wav", ".mp3", ".m4a", ".aac", ".ogg"},
    "overlays": {".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".webm"},
}
INDEX = config.LIBRARY / "index.json"
# Where approved fetched assets came from: {path: {source, licence, origin}}. Written by sources.candidates.
PROVENANCE = config.LIBRARY / "provenance.json"


class Asset(BaseModel):
    path: str  # relative to library/, e.g. "broll/laptop-typing.mp4"
    kind: str
    tags: list[str]
    description: str = ""
    duration: float = 0.0
    mtime_ns: int = 0
    source: str = "user"  # user | simple-icons | screenshot | imagen
    licence: str = ""
    origin: str = ""  # URL or generation prompt
    width: int = 0  # as displayed; 0 for audio
    height: int = 0
    # Long clips only: what happens when. Kept in library/moments.json, not in the tracked index (it holds screen text).
    moments: list[Moment] = Field(default_factory=list, exclude=True)

    @property
    def shape(self) -> str:
        if not (self.width and self.height):
            return ""
        return "landscape" if self.width > self.height else "portrait" if self.height > self.width else "square"


class _VisionTags(BaseModel):
    description: str
    tags: list[str]


def filename_tags(path: Path) -> list[str]:
    return [t for t in re.split(r"[^a-z0-9]+", path.stem.lower()) if len(t) > 1 and not t.isdigit()]


def _frame_jpeg(path: Path, at: float) -> bytes:
    return subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{at:.2f}", "-i", str(path), "-frames:v", "1",
         "-vf", "scale=512:-2", "-f", "image2", "-c:v", "mjpeg", "-"],
        check=True, capture_output=True,
    ).stdout


def _vision_tags(path: Path, duration: float) -> _VisionTags | None:
    try:
        img = base64.standard_b64encode(_frame_jpeg(path, duration / 2)).decode()
        return claude.ask(
            [
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": img}},
                {"type": "text", "text": "Describe this image/video frame in one sentence and give 5-10 lowercase "
                                         "search tags (objects, setting, mood, action, any brand or product shown)."},
            ],
            _VisionTags, system="You tag stock footage for a video editor's search index.", effort="low",
        )
    except (claude.ClaudeUnavailable, subprocess.CalledProcessError):
        return None


def load_index() -> list[Asset]:
    if not INDEX.exists():
        return []
    assets = [Asset(**a) for a in json.loads(INDEX.read_text())]
    moments.attach(assets)
    return assets


def build_index(use_vision: bool = True) -> list[Asset]:
    """Incremental: unchanged files keep their existing tags, so vision tagging runs once per asset."""
    old = {a.path: a for a in load_index()}
    prov = json.loads(PROVENANCE.read_text()) if PROVENANCE.exists() else {}
    assets: list[Asset] = []
    for kind, exts in KINDS.items():
        for f in sorted((config.LIBRARY / kind).rglob("*")):
            if f.suffix.lower() not in exts:
                continue
            rel = f.relative_to(config.LIBRARY).as_posix()
            mtime = f.stat().st_mtime_ns
            if rel in old and old[rel].mtime_ns == mtime:
                assets.append(old[rel])
            else:
                fmt = probe(f)["format"]
                duration = float(fmt.get("duration", 0) or 0)
                tags, desc = filename_tags(f), ""
                if use_vision and kind in ("broll", "overlays"):
                    vt = _vision_tags(f, duration)
                    if vt:
                        desc, tags = vt.description, sorted({*tags, *(t.lower() for t in vt.tags)})
                p = prov.get(rel, {})
                if p:  # fetched asset: what it is comes from where it came from, not just vision
                    tags = sorted({*tags, *filename_tags(Path(p.get("origin", "").split("://")[-1]))})
                    desc = desc or p.get("purpose", "")
                assets.append(Asset(path=rel, kind=kind, tags=tags, description=desc, duration=round(duration, 2),
                                    mtime_ns=mtime, source=p.get("source", "user"), licence=p.get("licence", ""),
                                    origin=p.get("origin", "")))
            if kind in ("broll", "overlays") and not assets[-1].width:  # also fills in older entries
                size = display_size(f)
                if size:
                    assets[-1].width, assets[-1].height = size
            if kind == "broll" and moments.eligible(f, assets[-1].duration):
                assets[-1].moments = moments.for_asset(rel, f, assets[-1].mtime_ns, assets[-1].duration, use_vision)
            publish_to_render(f, f"library/{rel}")
    INDEX.write_text(json.dumps([a.model_dump() for a in assets], indent=1))
    return assets


def compact_for_prompt(assets: list[Asset]) -> str:
    """One line per asset, the cheapest form for Claude to read."""
    lines = []
    for a in assets:
        dur = f" {a.duration:.1f}s" if a.duration else ""
        desc = f" - {a.description}" if a.description else ""
        origin = f" (of: {a.origin})" if a.origin else ""
        shape = f" {a.shape}" if a.shape else ""
        lines.append(f"[{a.kind}] {a.path}{dur}{shape}{origin} tags: {', '.join(a.tags)}{desc}")
        for n, m in enumerate(a.moments):  # long recordings: the planner picks a moment by its number
            on_screen = f' | on screen: "{m.text}"' if m.text else ""
            lines.append(f"    #{n} {moments.fmt_time(m.start)}-{moments.fmt_time(m.end)} {m.description}{on_screen}")
    return "\n".join(lines) or "(library is empty)"
