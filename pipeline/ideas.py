"""Generate reel concepts for the channel niche and save them as briefs to film."""

from __future__ import annotations

import re

from pydantic import BaseModel

from . import briefs, claude, config, library


class Idea(BaseModel):
    slug: str
    hook: str
    talking_points: list[str]
    script: str
    broll_tags: list[str]
    shot_notes: str
    cta: str


class IdeaBatch(BaseModel):
    ideas: list[Idea]


SYSTEM = ("You are a short-form content strategist for a creator who builds with AI and shares the journey. "
          "Every video is educational and engaging: a specific, concrete hook the video pays off, never clickbait, "
          "and one useful takeaway the viewer can act on.")


def _bullets(items: list[str] | None) -> str:
    return "\n".join(f"- {i}" for i in items or [])


def channel_brief(ch: dict) -> str:
    """The channel's brand, as prompt text. Optional fields are skipped so older configs still work."""
    lines = [f"Persona: {ch['persona']}" if ch.get("persona") else "",
             f"Channel niche: {ch['niche']}",
             f"Audience: {ch['audience']}",
             f"Tone: {ch['tone']}"]
    if ch.get("principles"):
        lines.append(f"Principles:\n{_bullets(ch['principles'])}")
    if ch.get("pillars"):
        lines.append(f"Content pillars (spread ideas across them, roughly by these shares):\n{_bullets(ch['pillars'])}")
    if ch.get("avoid"):
        lines.append(f"Avoid: {ch['avoid']}")
    lines.append(f"Default CTA: {ch['default_cta']}")
    return "\n".join(line for line in lines if line)


def build_prompt(count: int = 5, topic: str | None = None) -> str:
    ch = config.load()["channel"]
    existing = "\n".join(f"- {b.hook}" for b in briefs.all_briefs()) or "(none)"
    assets = library.load_index()
    tags = sorted({t for a in assets if a.kind == "broll" for t in a.tags})
    return f"""{channel_brief(ch)}
{f'Focus topic: {topic}' if topic else ''}

Generate {count} short-form vertical video concepts (30-60s talking-head monologues, one take each).
Each needs a scroll-stopping hook as the first spoken line, 3-5 talking points, a natural spoken script
(~110-160 words), b-roll search tags, and shot notes (setting, energy, any props or screen recordings).
If one line deserves the dimmed full-screen statement overlay (the single strongest line, max ~12 words), say so
explicitly in the shot notes as `Statement: "<exact line>"`, with the words to accent; the editor only uses a
statement where a brief names it.
Prefer b-roll tags that already exist in the library where they fit: {', '.join(tags) or '(library empty)'}.
`slug` is short kebab-case, unique, no dates.

Already planned (don't repeat these angles):
{existing}"""


def save_ideas(batch: IdeaBatch) -> list[briefs.Brief]:
    out = []
    for idea in batch.ideas:
        slug = re.sub(r"[^a-z0-9-]+", "-", idea.slug.lower()).strip("-")
        while (config.BRIEFS / f"{slug}.brief.md").exists():
            slug += "-2"
        body = (
            "## Talking points\n" + "\n".join(f"- {p}" for p in idea.talking_points)
            + f"\n\n## Script\n{idea.script}\n\n## Shot notes\n{idea.shot_notes}\n"
        )
        b = briefs.Brief(id=slug, hook=idea.hook, cta=idea.cta, broll_tags=idea.broll_tags, body=body)
        b.save()
        out.append(b)
    return out


def generate(count: int = 5, topic: str | None = None) -> list[briefs.Brief]:
    return save_ideas(claude.ask(build_prompt(count, topic), IdeaBatch, system=SYSTEM, effort="high"))
