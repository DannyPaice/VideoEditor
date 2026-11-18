"""Word-level transcription with mlx-whisper (runs on the Apple Silicon GPU)."""

from __future__ import annotations

import json
from pathlib import Path

from . import config
from .timeline import RawWord


def transcribe(wav: Path) -> list[RawWord]:
    cache = wav.with_name("transcript.json")
    if cache.exists() and cache.stat().st_mtime >= wav.stat().st_mtime:
        return [RawWord(**w) for w in json.loads(cache.read_text())]

    import mlx_whisper  # heavy import, only when actually transcribing

    cfg = config.load()["transcription"]
    result = mlx_whisper.transcribe(
        str(wav), path_or_hf_repo=cfg["model"], language=cfg["language"], word_timestamps=True,
        # Whisper normally "cleans up" disfluencies; this prompt nudges it to keep them so we can cut them.
        initial_prompt="Um, uh, so, like, I mean... yeah.",
    )
    words = [
        RawWord(text=w["word"].strip(), start=float(w["start"]), end=float(w["end"]))
        for seg in result["segments"] for w in seg.get("words", []) if w["word"].strip()
    ]
    cache.write_text(json.dumps([w.__dict__ for w in words], indent=1))
    return words
