"""Generate reel concepts for the channel niche and save them as briefs to film."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from . import briefs, claude, config, library, review


class Recording(BaseModel):
    """One screen clip to capture before filming."""

    name: str = Field(description="short kebab-case file name without the brief id or extension, e.g. 'result'")
    record: str = Field(description="exactly what to capture, as one doable action")
    shape: Literal["wide", "tall"] = Field(description="wide: shown above the speaker; tall: full screen")
    plays_on: str = Field(default="", description="the script line it goes with")
    cold_open: bool = Field(default=False, description="true for the one clip of the result shown before any speech")


class Beat(BaseModel):
    line: str = Field(description="the words in the script where this starts")
    on_screen: str = Field(description="what appears")


class Idea(BaseModel):
    slug: str
    hook: str
    talking_points: list[str]
    script: str
    broll_tags: list[str]
    shot_notes: str = Field(description="2-3 short bullets on delivery for this video, one per line")
    cta: str
    check_first: str = Field(default="", description="what must be true or confirmed before filming")
    before_filming: list[str] = Field(default_factory=list, description="short to-dos before the shoot")
    recordings: list[Recording] = Field(default_factory=list, description="3-6 screen recordings")
    hook_card: str = ""
    cover: str = ""
    beats: list[Beat] = Field(default_factory=list, description="what's on screen, in script order")
    statement: str = Field(default="", description="the one line for a full-screen statement, or empty")


class IdeaBatch(BaseModel):
    ideas: list[Idea]


SYSTEM = ("You are a short-form content strategist for a creator who builds with AI and shares the journey. "
          "Every video is educational and engaging: a specific, concrete hook the video pays off, never clickbait, "
          "and one useful takeaway the viewer can act on. Never invent the creator's results, numbers or "
          "experiences: where a fact is needed, write a [bracket] that says what goes there.")

# The same on every brief (and in briefs/_TEMPLATE.md), so filming is always set up the same way.
FILMING_RULES = [
    "**Frame:** top of your head about 40% down the screen and your chin above 60%. Cards go above your head; "
    "captions sit just under your chin.",
    "**Background:** check the whole frame, edges and shelves too, for anything you wouldn't publish.",
    "**Eyes:** look at the lens for a beat before you start and after you finish.",
    "**Slips:** pause, look back at the lens, then say the whole sentence again. Don't look at notes in the middle "
    "of a line.",
    "**Ending:** after your last word, hold a relaxed smile at the lens for 2 seconds (this can be your cover).",
]
RECORDING_RULES = [
    "**Set up once:** Do Not Disturb on. A clean window: no bookmarks bar, other tabs, account name, email or chat "
    "history. Zoom in until the text is easy to read on your phone.",
    "**Each clip:** 3 to 6 seconds. Hold still for 1 second, do one thing, then hold on the result for 1 second.",
    "**Shape:** *Wide* (about 1.8:1) shows above your head. *Tall* (about 9:16) fills the screen.",
    "**When done:** put the files in `library/broll/` and run `uv run reel index`.",
]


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
(~110-160 words), b-roll search tags and delivery notes. Before the first step, the script has a short line saying
what the steps are for. The ask is save + comment, with a question that takes seconds to answer.

The videos are edited to keep people watching, so each brief plans what's on screen:
- recordings: 3 to 6 short screen recordings that SHOW what the script says, each one simple action the creator can
  really capture on their own laptop or phone. Mark exactly one as cold_open: the result the hook promises, shown
  for about a second before they speak. Include real before/after clips wherever the script claims something works
  better; describe capturing the real output, whatever it turns out to be. No other people's private information.
- beats: something new on screen about every 3 seconds, tied to words in the script: a recording, one graphic that
  builds as they speak (label each step; prompt or code cards at most 7 lines of 32 characters), or a title pop-up.
  Whatever the CTA asks people to save stays fully visible during the ask.
- Keep it easy to film: one take to camera, no props or locations they'd have to arrange, no more than 6 clips.
If one line deserves the dimmed full-screen statement overlay (the single strongest line, max ~12 words), put it in
`statement` with *asterisks* around the accented words; otherwise leave it empty.
Prefer b-roll tags that already exist in the library where they fit: {', '.join(tags) or '(library empty)'}.
`slug` is short kebab-case, unique, no dates.

Already planned (don't repeat these angles):
{existing}""" + review.lessons_for_prompt("script", "filming")


def _cell(text: str) -> str:
    return text.replace("|", "/").replace("\n", " ").strip()


def render_body(idea: Idea, slug: str) -> str:
    """The brief in briefs/_TEMPLATE.md's order: what the creator needs first, editor notes last."""
    parts = []
    if idea.check_first:
        parts.append(f"> **Check first:** {_cell(idea.check_first)}")
    if idea.before_filming:
        parts.append("## Before you film\n\n" + "\n".join(f"- [ ] {item}" for item in idea.before_filming))
    parts.append("## Talking points\n\n" + _bullets(idea.talking_points))
    parts.append(f"## Script\n\n{idea.script.strip()}")
    notes = [line.strip().lstrip("-• ").strip() for line in idea.shot_notes.splitlines() if line.strip()]
    parts.append("## How to film\n\n" + _bullets([*FILMING_RULES, "**This video:** " + " ".join(notes)]))
    files = {r.name: f"{slug}-{r.name}.mov" for r in idea.recordings}
    if idea.recordings:
        rows = "\n".join(
            f"| ☐ | `{files[r.name]}` | {_cell(r.record)} | {r.shape.title()} | "
            f"{'Cold open' if r.cold_open else _cell(r.plays_on)} |" for r in idea.recordings)
        parts.append("## Screen recordings\n\n" + "  \n".join(RECORDING_RULES)
                     + "\n\n| ☐ | File | Record this | Shape | Plays on |\n| --- | --- | --- | --- | --- |\n" + rows)
    editor = ["---", "## For the editor (skip this on filming day)"]
    top = [f"Cold open: `{files[r.name]}`" for r in idea.recordings if r.cold_open][:1]
    if idea.hook_card:
        top.append(f'Hook card: "{idea.hook_card}"')
    if idea.statement:
        top.append(f'Statement: "{idea.statement}"')
    if top:
        editor.append(_bullets(top))
    if idea.beats:
        editor.append("| When you say | On screen |\n| --- | --- |\n"
                      + "\n".join(f"| {_cell(b.line)} | {_cell(b.on_screen)} |" for b in idea.beats))
    if len(editor) > 2:
        parts.append("\n\n".join(editor))
    return "\n\n".join(parts) + "\n"


def save_ideas(batch: IdeaBatch) -> list[briefs.Brief]:
    out = []
    for idea in batch.ideas:
        slug = re.sub(r"[^a-z0-9-]+", "-", idea.slug.lower()).strip("-")
        while briefs.find(slug).exists():
            slug += "-2"
        b = briefs.Brief(id=slug, hook=idea.hook, cta=idea.cta, broll_tags=idea.broll_tags,
                         body=render_body(idea, slug), cover=idea.cover)
        b.save()
        out.append(b)
    return out


def generate(count: int = 5, topic: str | None = None) -> list[briefs.Brief]:
    return save_ideas(claude.ask(build_prompt(count, topic), IdeaBatch, system=SYSTEM, effort="high"))
