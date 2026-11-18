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

    @property
    def path(self) -> Path:
        return config.BRIEFS / f"{self.id}.brief.md"

    def save(self) -> Path:
        meta = {"id": self.id, "hook": self.hook, "cta": self.cta, "status": self.status,
                "broll_tags": self.broll_tags, "urls": self.urls}
        config.BRIEFS.mkdir(exist_ok=True)
        self.path.write_text(f"---\n{yaml.safe_dump(meta, sort_keys=False)}---\n\n{self.body.strip()}\n")
        return self.path

    def as_prompt(self) -> str:
        return f"Hook: {self.hook}\nCTA: {self.cta}\nSuggested b-roll tags: {', '.join(self.broll_tags)}\n\n{self.body}"


def load(video_id: str) -> Brief | None:
    p = config.BRIEFS / f"{video_id}.brief.md"
    if not p.exists():
        return None
    text = p.read_text()
    meta, body = {}, text
    if text.startswith("---"):
        _, fm, body = text.split("---", 2)
        meta = yaml.safe_load(fm) or {}
    return Brief(id=video_id, hook=meta.get("hook", ""), cta=meta.get("cta", ""),
                 status=meta.get("status", "idea"), broll_tags=meta.get("broll_tags", []),
                 urls=meta.get("urls", []) or [], body=body.strip())


def set_status(video_id: str, status: str) -> None:
    b = load(video_id)
    # Only move forward, so re-planning a rendered reel doesn't regress its status.
    if b and STATUSES.index(status) > STATUSES.index(b.status):
        b.status = status
        b.save()


def all_briefs() -> list[Brief]:
    return [b for p in sorted(config.BRIEFS.glob("*.brief.md")) if (b := load(p.name.removesuffix(".brief.md")))]
