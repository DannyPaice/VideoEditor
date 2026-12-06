"""Word-level transcription with mlx-whisper (runs on the Apple Silicon GPU)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import config
from .timeline import RawWord

MIN_RUN = 3  # this many zero-length words in a row is Whisper hallucinating, not speech
PILE_UP_S = 0.5  # words starting this soon after the run began are crammed into the same instant
PLAUSIBLE_S = (0.25, 1.0)  # a crammed word shorter than this, or longer, has no real timing (real ones are in between)


def drop_hallucinations(words: list[RawWord]) -> list[RawWord]:
    """Remove what Whisper invents over silence.

    On a take that ends in silence (a held smile, say) it can loop on a phrase ("after reading" 110 times) with the
    clock stuck: almost every word stamped at the same instant, a few given a sliver of time, and the last stretched
    across the rest of the clip. Real words always have a length, so a run of zero-length words marks it; the words
    piled up right after (starting within half a second, with a length no spoken word has) go with it. Speech that
    moves the clock on is never touched."""
    keep: list[RawWord] = []
    i = 0
    while i < len(words):
        j = i
        while j < len(words) and words[j].end - words[j].start < 0.011:
            j += 1
        if j - i >= MIN_RUN:
            while (j < len(words) and words[j].start - words[i].start < PILE_UP_S
                   and not PLAUSIBLE_S[0] <= words[j].end - words[j].start <= PLAUSIBLE_S[1]):
                j += 1
            i = j
            continue
        keep.append(words[i])
        i += 1
    return keep


def apply_fixes(words: list[RawWord], fixes: dict[str, str]) -> list[RawWord]:
    """Respell words Whisper gets wrong every time ("GrofBot" for "Grok Bot"). Matching ignores case and the
    punctuation around a word, and the punctuation is kept."""
    table = {k.lower(): v for k, v in fixes.items()}
    out = []
    for w in words:
        m = re.fullmatch(r"(\W*)(.*?)(\W*)", w.text)
        lead, core, trail = m.groups() if m else ("", w.text, "")
        if core.lower() in table:
            w = RawWord(text=f"{lead}{table[core.lower()]}{trail}", start=w.start, end=w.end)
        out.append(w)
    return out


def clean(words: list[RawWord]) -> list[RawWord]:
    return apply_fixes(drop_hallucinations(words), (config.load().get("transcription") or {}).get("fixes") or {})


def transcribe(wav: Path) -> list[RawWord]:
    """Words with timings. The cache keeps Whisper's raw output; the clean-up runs every time, so a new fix or rule
    also applies to a transcript made earlier."""
    cache = wav.with_name("transcript.json")
    if cache.exists() and cache.stat().st_mtime >= wav.stat().st_mtime:
        return clean([RawWord(**w) for w in json.loads(cache.read_text())])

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
    return clean(words)
