"""Reel briefs: briefs/<id>.brief.md with YAML frontmatter. Footage named inbox/<id>.mp4 pairs automatically."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import config

STATUSES = ("idea", "filmed", "planned", "rendered")


@dataclass
class Brief:
    id: str
    hook: str = ""
    cta: str = ""
    status: str = "idea"
    broll_tags: list[str] = field(default_factory=list)
    urls: list[str] = field(default_factory=list)  # pages the pipeline may screenshot
    body: str = ""
    cover: str = ""  # optional: the exact cover headline, overriding the planner's
    film: bool = False  # the creator plans to film this one (`reel film`); gets automatic brief reviews
    orientation: str = "portrait"  # portrait (9:16 Reel) | landscape (16:9, config.yaml output.landscape)

    @property
    def path(self) -> Path:
        return find(self.id)

    def save(self) -> Path:
        meta = {"id": self.id, "hook": self.hook, "cta": self.cta, "status": self.status,
                "broll_tags": self.broll_tags, "urls": self.urls}
        if self.cover:
            meta["cover"] = self.cover
        if self.film:
            meta["film"] = True
        if self.orientation != "portrait":
            meta["orientation"] = self.orientation
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(f"---\n{yaml.safe_dump(meta, sort_keys=False)}---\n\n{self.body.strip()}\n")
        return self.path

    @property
    def landscape(self) -> bool:
        return self.orientation == "landscape"

    def as_prompt(self) -> str:
        cover = f"Cover title (use verbatim): {self.cover}\n" if self.cover else ""
        return f"{cover}Hook: {self.hook}\nCTA: {self.cta}\nSuggested b-roll tags: {', '.join(self.broll_tags)}\n\n{self.body}"


def find(video_id: str) -> Path:
    """Where a brief lives: briefs/ or one subfolder down (e.g. briefs/ugc/). New briefs go in briefs/."""
    name = f"{video_id}.brief.md"
    top = config.BRIEFS / name
    if top.exists():
        return top
    return next((p for p in sorted(config.BRIEFS.glob("*/*.brief.md")) if p.name == name), top)


def load(video_id: str) -> Brief | None:
    p = find(video_id)
    if not p.exists():
        return None
    text = p.read_text()
    meta, body = {}, text
    if text.startswith("---"):
        _, fm, body = text.split("---", 2)
        meta = yaml.safe_load(fm) or {}
    return Brief(id=video_id, hook=meta.get("hook", ""), cta=meta.get("cta", ""),
                 status=meta.get("status", "idea"), broll_tags=meta.get("broll_tags", []),
                 urls=meta.get("urls", []) or [], body=body.strip(), cover=meta.get("cover", "") or "",
                 film=bool(meta.get("film", False)), orientation=meta.get("orientation", "portrait") or "portrait")


def set_status(video_id: str, status: str) -> None:
    b = load(video_id)
    # Only move forward, so re-planning a rendered reel doesn't regress its status.
    if b and STATUSES.index(status) > STATUSES.index(b.status):
        b.status = status
        b.save()


def set_film(video_id: str, on: bool = True) -> Brief:
    """Mark or unmark a brief as planned to film, editing only that frontmatter line (nothing else is rewritten)."""
    path = find(video_id)
    if not path.exists():
        raise FileNotFoundError(f"No brief called '{video_id}'")
    text = path.read_text()
    if not text.startswith("---"):
        raise ValueError(f"{path.name} has no frontmatter")
    _, fm, body = text.split("---", 2)
    lines = [line for line in fm.rstrip("\n").split("\n") if not line.startswith("film:")]
    if on:
        lines.append("film: true")
    path.write_text("---" + "\n".join(lines) + "\n---" + body)
    return load(video_id)


def all_briefs() -> list[Brief]:
    paths = [*config.BRIEFS.glob("*.brief.md"), *config.BRIEFS.glob("*/*.brief.md")]
    ids = sorted({p.name.removesuffix(".brief.md") for p in paths})
    return [b for i in ids if (b := load(i))]
