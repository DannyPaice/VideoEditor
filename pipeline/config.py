"""Project paths and config.yaml loading."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
INBOX = ROOT / "inbox"
WORK = ROOT / "work"
OUT = ROOT / "out"
BRIEFS = ROOT / "briefs"
REVIEWS = ROOT / "reviews"  # review log, real post results, lessons
LIBRARY = ROOT / "library"
RENDER = ROOT / "render"
CONFIG_FILE = ROOT / "config.yaml"

load_dotenv(ROOT / ".env")


@lru_cache
def load() -> dict[str, Any]:
    with open(CONFIG_FILE) as f:
        return yaml.safe_load(f)


def work_dir(video_id: str) -> Path:
    d = WORK / video_id
    d.mkdir(parents=True, exist_ok=True)
    return d
