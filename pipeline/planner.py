"""Turn a cut transcript + asset library (+ optional brief) into an EDL.

Claude decides *what* goes *where* by referencing word indices; this module converts those
indices to exact output-timeline seconds and enforces library/format constraints. If Claude is
unavailable, `rule_decisions` produces a simpler keyword-matched plan.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from . import briefs, claude, config, library
from .edl import (EDL, BRoll, FlowEdge, FlowNode, Graphic, GraphicSpec, Music, PopUp, PopUpPosition, Segment,
                  SoundEffect, Word, Zoom)
from .sources import logos


class BRollPick(BaseModel):
    asset: str
    from_word: int
    to_word: int
    mode: Literal["full", "split"]


class PopUpPick(BaseModel):
    kind: Literal["text", "emoji", "image", "video", "title", "statement", "logo", "phone"]
    content: str
    from_word: int
    to_word: int
    position: PopUpPosition


class SfxPick(BaseModel):
    asset: str
    at_word: int


class GraphicOpPick(BaseModel):
    """One animation step, fired on the word that says it. Fill only the fields the template uses."""

    op: str
    at_word: int
    value: int | None = Field(description="bst: the value inserted/searched/highlighted/removed")
    i: int | None = Field(description="array: position; stack: slot from bottom (blocked/highlight) or input token "
                          "(cursor); chips: row number; toggles: item index")
    j: int | None = Field(description="array: second position (compare/swap) or range end (mark)")
    label: str = Field(description="array pointer name, e.g. lo/mid/hi; stack push: the item's text; else empty")
    lines: list[int] = Field(description="code: 1-based line numbers; else empty")
    ids: list[str] = Field(description="flow: node ids (path order for traverse); else empty")


class ItemPick(BaseModel):
    """chips: one pill/logo (grouped into rows by `row`); toggles: one panel row."""

    label: str = Field(default="", description="short text; empty for a logo chip")
    icon: str = Field(default="", description="Lucide icon name (kebab-case, e.g. terminal, image, user, "
                      "message-square, trophy, layout-grid, check, rocket) or si:<brand slug> (e.g. si:github)")
    style: Literal["dark", "accent", "light", "logo"] = Field(
        default="dark", description="chips: dark pill, accent (coloured) pill, light pill, or logo (icon-only app tile)")
    row: int = Field(default=0, description="chips: row number, top to bottom (items sharing a row sit side by side)")
    highlight: bool = Field(default=False, description="toggles: the row to single out (accent icon)")


class GraphicPick(BaseModel):
    template: Literal["bst", "array", "code", "flow", "stack", "chips", "toggles", "custom"]
    title: str = Field(description="2-4 word card title")
    from_word: int
    to_word: int
    values: list[int] = Field(description="array: initial values; else empty")
    style: Literal["bars", "boxes", "cars"] = Field(
        description="array: bars for sorting, boxes for searching; stack: boxes, or cars for a driveway")
    tokens: list[str] = Field(default_factory=list, description="stack: optional input row, e.g. brackets; else empty")
    language: str = Field(description="code: prism language id; else empty")
    code: str = Field(description="code: the snippet, max ~10 short lines; else empty")
    nodes: list[FlowNode] = Field(description="flow: nodes; else empty")
    edges: list[FlowEdge] = Field(description="flow: edges; else empty")
    direction: Literal["lr", "tb"] = Field(default="lr", description="flow: lr (left-to-right) or tb (top-down); else lr")
    items: list[ItemPick] = Field(default_factory=list, description="chips/toggles: the items; else empty")
    joiner: str = Field(default="", description="chips: word between items sharing a row, e.g. 'or', '+'; else empty")
    ops: list[GraphicOpPick]
    description: str = Field(description="custom only: precisely what to draw and how it animates per beat")


class ZoomPick(BaseModel):
    from_word: int
    to_word: int
    scale: float = Field(description="Punch-in scale, 1.08-1.15 for a slight zoom")


class PausePick(BaseModel):
    after_word: int
    seconds: float = Field(description="Extra beat of silence to restore after this word, 0.3-1.0")


class Decisions(BaseModel):
    hook: str = Field(description="On-screen title for the first ~3s, max 8 words")
    emphasis: list[int] = Field(description="Indices of words to highlight in captions")
    graphics: list[GraphicPick]
    broll: list[BRollPick]
    popups: list[PopUpPick]
    sfx: list[SfxPick]
    music: str = Field(description="music/ asset path, or empty string for none")
    zooms: list[ZoomPick] = Field(default_factory=list, description="Instant punch-ins on key lines; may be empty")
    pauses: list[PausePick] = Field(default_factory=list, description="Beats restored after words; may be empty")


SYSTEM = """You are the editor for a short-form channel about building with AI, side projects and startups. You receive a word-indexed transcript of a \
talking-head reel (already trimmed of silences) and an asset library. Decide the edit by referencing word indices.

Editing rules:
- Keep the speaker's face visible for the first 3 seconds and the final CTA; b-roll goes on concrete nouns/actions.
- Each b-roll spans 1.5-4s of speech. Use "split" when the speaker is demonstrating or reacting, "full" otherwise. \
Screenshots (broll/fetched/screenshot/) are always split and need ~3-4s to be read.
- Pop-ups reinforce a key number, term or punchline in 1-4 words; emoji pop-ups sparingly. image/video pop-ups \
use overlays/ assets (logos, screenshots, short reaction or demo clips) as `content`. Never two overlays at once \
(logo stickers excepted). More pop-up kinds:
  - title: a short headline card (2-6 words); wrap the key word in *asterisks* to highlight it, e.g. "Start with a *pain point*".
  - statement: a big multi-line statement over dimmed footage (max ~12 words, one per reel at most); put line \
breaks as \\n and *asterisks* around the accented words. Use it ONLY where the creator's brief explicitly asks for \
a statement on a specific line (e.g. "Statement: ..."), on exactly that line; never on your own initiative.
  - logo: a brand logo sticker when a tool/brand is named; `content` "si:<brand>" (e.g. si:github, si:notion, si:claude), \
position top-left/top-right (or bottom-left/bottom-right). Stickers may overlap other overlays; 1-2s each.
  - phone: a library screenshot or screen recording (broll/ or overlays/) shown inside a tilted phone frame, \
position top-right or top-left; for app demos.
- Emphasise ~1 word per sentence: numbers, the key term, or the payoff word.
- SFX (whoosh/pop/click etc.) only on b-roll or pop-up entrances or on a graphic op's word (a push, pop, swap, \
bump), and only if a suitable sfx asset exists.
- Only use asset paths that appear in the library list verbatim. Fewer, well-placed edits beat many.
- Zooms: an instant slight punch-in (scale 1.08-1.15) on the speaker for a key line, e.g. a tip's headline or \
the payoff, held for that phrase (1-4s). Only where the speaker is visible (not under full b-roll); a few per reel.
- Pauses: if a cut lands too fast before a new section (e.g. right before "Tip two"), restore a beat (0.3-1.0s) \
after the last word of the previous section. Only works where a silence was cut; use sparingly.

Explainer graphics (animated diagram in a card at the top; the speaker stays visible below). Use one only while \
the speaker is explaining a concept that a diagram makes clearer, spanning that whole explanation (typically 4-12s). \
Every op's at_word is the word where the speaker says that step ("insert EIGHT", "then we SWAP them"):
- bst: ops insert/search/highlight/remove with `value`. Build the tree with inserts first, then search.
- array: `values` + `style`; ops compare(i,j) / swap(i,j) / mark(i[,j] range, e.g. sorted) / pointer(i,label; \
i=-1 removes) / split(i: gap after i). Positions refer to the array as it is at that moment.
- code: `language`, `code` (short, readable at phone size); ops type(lines) to reveal, highlight(lines).
- flow: `nodes` (id,label,kind client|server|db|queue|plain; first node is the entry point), `edges` (source,target,label); \
`direction` lr for pipelines/request flows, tb (top-down, max 3 layers, short labels) for hierarchies or one node \
fanning out to several; ops reveal(ids) / pulse(ids) / traverse(ids = path in order; may go back up an edge).
- stack: LIFO lane, bottom on the left. `style` boxes, or cars (a top-down driveway: cars drive in and out, \
the first car in is stuck); optional `tokens` input row (e.g. brackets) with a cursor. Ops push(label) / pop / \
blocked(i: slot from bottom, it bumps into the car behind it) / highlight(i; -1 clears) / cursor(i: token; -1 hides).
- chips: a few short pills linked top-down by hand-drawn arrows, drawn straight on the footage. `items` (label, \
icon, style dark|accent|light|logo, row); items sharing a `row` sit side by side joined by `joiner` (e.g. "or"); \
max 4 rows, labels max ~20 characters, the final/most important row style accent. Ops reveal(i=row) / pulse(i=row). \
Good for a process, a recipe or "X + Y -> Z".
- toggles: a settings-style panel of 3-6 items (label, icon, optional highlight) with switches; `title` is a small \
header like "Features". Ops on(i) / off(i) / highlight(i). Good for a list of features, rules or options.
- custom: only if none of the above can show it; give a precise `description`, and ops with op="beat" marking \
the words where the animation should advance. Custom graphics are expensive; prefer a template.
Graphics take priority over b-roll and pop-ups; nothing else may overlap them. Never start a graphic in \
the first 3 seconds (the hook title is on screen)."""


NOTEBOOK_HINT = """ (playful, hand-drawn look). Prefer chips and toggles over the card templates where they fit, \
use title pop-ups for section headlines and logo stickers when a tool is named, and write the hook with one \
*highlighted* word."""


def _word_line(words: list[Word]) -> str:
    return " ".join(f"[{i}]{w.text}" for i, w in enumerate(words))


def build_prompt(words: list[Word], assets: list[library.Asset], brief: briefs.Brief | None,
                 notes: str | None, fmt: str | None = None) -> str:
    """The planning request. Shared by API mode and handoff mode so both decide from identical input."""
    cfg = config.load()
    fmt = fmt or cfg["format"]
    prompt = f"""Transcript ({len(words)} words, {words[-1].end:.1f}s):
{_word_line(words)}

Library:
{library.compact_for_prompt(assets)}

Limits: at most {cfg['claude']['max_graphics']} graphics, {cfg['claude']['max_broll']} b-roll and {cfg['claude']['max_popups']} pop-ups.
Channel tone: {cfg['channel']['tone']}
Visual format: {fmt}{NOTEBOOK_HINT if fmt.startswith("notebook") else ""}"""
    if brief:
        prompt += f"\n\nCreator's brief (guidance only; the transcript is what was actually said):\n{brief.as_prompt()}"
    if notes:
        prompt += f"\n\nRevision notes from the creator (follow these): {notes}"
    return prompt


def claude_decisions(words: list[Word], assets: list[library.Asset], brief: briefs.Brief | None,
                     notes: str | None, fmt: str | None = None) -> Decisions:
    return claude.ask(build_prompt(words, assets, brief, notes, fmt), Decisions, system=SYSTEM, effort="high")


def rule_decisions(words: list[Word], assets: list[library.Asset], brief: briefs.Brief | None) -> Decisions:
    """No-API fallback: b-roll where a spoken word matches an asset tag, numbers become pop-ups."""
    broll_assets = [a for a in assets if a.kind == "broll"]
    whoosh = next((a.path for a in assets if a.kind == "sfx" and {"whoosh", "swoosh", "transition"} & set(a.tags)), None)
    picks, popups, sfx, emphasis = [], [], [], []
    opening = 3.0  # face and hook title own the first seconds
    last_end = -1e9
    for i, w in enumerate(words):
        token = re.sub(r"[^a-z0-9]", "", w.text.lower())
        if token.isdigit() or len(token) >= 9:
            emphasis.append(i)
        if token.isdigit() and len(popups) < config.load()["claude"]["max_popups"] and w.start >= opening:
            popups.append(PopUpPick(kind="text", content=token, from_word=i, to_word=min(i + 3, len(words) - 1),
                                    position="top"))
        if w.start < opening or w.start < last_end + 2 or len(picks) >= config.load()["claude"]["max_broll"]:
            continue
        match = next((a for a in broll_assets if token and token in a.tags), None)
        if match:
            j = i
            while j + 1 < len(words) and words[j + 1].end - w.start < 2.5:
                j += 1
            picks.append(BRollPick(asset=match.path, from_word=i, to_word=j, mode="full"))
            if whoosh:
                sfx.append(SfxPick(asset=whoosh, at_word=i))
            last_end = words[j].end
    hook = brief.hook if brief and brief.hook else " ".join(w.text for w in words[:8])
    return Decisions(hook=hook, emphasis=emphasis, graphics=[], broll=picks, popups=popups, sfx=sfx, music="")


def _span(words: list[Word], a: int, b: int) -> tuple[float, float] | None:
    if not (0 <= a < len(words) and 0 <= b < len(words)):
        return None
    a, b = min(a, b), max(a, b)
    return words[a].start, max(words[b].end, words[a].start + 0.8)


_SPEC = TypeAdapter(GraphicSpec)
HOLD_AFTER_LAST_OP = 1.5  # keep the card up long enough to read the final state
HOOK_SECONDS = 3.0  # matches theme.hook.seconds in the renderer


def _icon(name: str) -> str:
    """Normalise "si:<brand>" to a real Simple Icons slug ("" if unknown); Lucide names pass through."""
    if not name.startswith("si:"):
        return name.strip().lower()
    icon = logos.resolve(name[3:])
    return f"si:{icon['slug']}" if icon else ""


def graphic_from_pick(p: GraphicPick, words: list[Word], duration: float,
                      component: str | None = None) -> Graphic | None:
    """Pick (word indices) -> typed Graphic (seconds). None if the pick is unusable."""
    span = _span(words, p.from_word, p.to_word)
    if not span:
        return None
    ops = sorted((o for o in p.ops if 0 <= o.at_word < len(words)), key=lambda o: o.at_word)
    at = lambda o: max(span[0], words[o.at_word].start)  # noqa: E731
    start = span[0]
    end = min(duration, max(span[1], (at(ops[-1]) if ops else start) + HOLD_AFTER_LAST_OP))
    common = {"template": p.template, "title": p.title}
    if p.template == "bst":
        spec = {**common, "ops": [{"op": o.op, "value": o.value, "at": at(o)} for o in ops]}
    elif p.template == "array":
        spec = {**common, "values": p.values, "style": p.style,
                "ops": [{"op": o.op, "i": o.i, "j": o.j, "label": o.label, "at": at(o)} for o in ops]}
    elif p.template == "code":
        spec = {**common, "language": p.language or "python", "code": p.code,
                "ops": [{"op": o.op, "lines": o.lines, "at": at(o)} for o in ops]}
    elif p.template == "flow":
        spec = {**common, "direction": p.direction, "nodes": [n.model_dump() for n in p.nodes],
                "edges": [e.model_dump() for e in p.edges],
                "ops": [{"op": o.op, "ids": o.ids, "at": at(o)} for o in ops]}
    elif p.template == "stack":
        spec = {**common, "style": p.style if p.style in ("boxes", "cars") else "boxes", "input": p.tokens,
                "ops": [{"op": o.op, "label": o.label, "i": o.i, "at": at(o)} for o in ops]}
    elif p.template == "chips":
        row_ids = sorted({it.row for it in p.items})  # rows may be numbered loosely; renumber 0..n-1
        rows = [{"items": [{"label": it.label, "icon": _icon(it.icon), "style": it.style}
                           for it in p.items if it.row == r], "joiner": p.joiner} for r in row_ids]
        renum = {r: k for k, r in enumerate(row_ids)}
        spec = {**common, "rows": rows,
                "ops": [{"op": o.op, "i": renum.get(o.i, -1), "at": at(o)} for o in ops if o.i in renum]}
    elif p.template == "toggles":
        spec = {**common, "items": [{"label": it.label, "icon": _icon(it.icon), "highlight": it.highlight}
                                    for it in p.items],
                "ops": [{"op": o.op, "i": o.i, "at": at(o)} for o in ops
                        if o.i is not None and 0 <= o.i < len(p.items)]}
    else:  # custom: only usable once the graphics agent has produced a component
        if not component:
            return None
        spec = {**common, "component": component, "beats": [at(o) for o in ops]}
    try:
        return Graphic(start=start, end=end, spec=_SPEC.validate_python(spec))
    except ValidationError:
        return None


def to_edl(video_id: str, source_rel: str, segments: list[Segment], words: list[Word], d: Decisions,
           custom_components: dict[int, str] | None = None, fmt: str | None = None) -> EDL:
    """`custom_components` maps the index of a custom pick in `d.graphics` to its generated component.
    `fmt` overrides config.yaml `format`."""
    cfg = config.load()
    duration = round(sum(s.src_end - s.src_start for s in segments), 3)
    known = {a.path: a.kind for a in library.load_index()}

    for i in d.emphasis:
        if 0 <= i < len(words):
            words[i].emphasis = True

    # Overlays must not overlap. Graphics claim time first, then b-roll, then pop-ups.
    taken: list[tuple[float, float]] = []

    def free(s: float, e: float) -> bool:
        return all(e <= ts or s >= te for ts, te in taken)

    graphics = []
    for idx, p in enumerate(d.graphics):
        if len(graphics) >= cfg["claude"]["max_graphics"]:
            break
        g = graphic_from_pick(p, words, duration, (custom_components or {}).get(idx))
        if g and g.start < HOOK_SECONDS:  # hook title owns the top of the frame; slide the card in after it
            g = g.model_copy(update={"start": HOOK_SECONDS}) if g.end - HOOK_SECONDS >= 2.0 else None
        if g and free(g.start, g.end):
            taken.append((g.start, g.end))
            graphics.append(g)

    broll = []
    for p in sorted(d.broll, key=lambda p: p.from_word):
        span = _span(words, p.from_word, p.to_word)
        if span and known.get(p.asset) == "broll" and free(*span):
            taken.append(span)
            mode = "split" if "/fetched/screenshot/" in p.asset else p.mode  # full-frame crop cuts page text
            broll.append(BRoll(asset=p.asset, start=span[0], end=min(span[1], duration), mode=mode))
    popups = []
    for p in sorted(d.popups, key=lambda p: p.from_word):
        span = _span(words, p.from_word, p.to_word)
        if not span:
            continue
        content = p.content
        if p.kind == "logo":
            # Logo stickers are small and may sit on top of anything else, so they don't claim time.
            content = _icon(content if content.startswith("si:") else f"si:{content}")
            if content:
                popups.append(PopUp(kind="logo", content=content, start=span[0], end=min(span[1], duration),
                                    position=p.position))
            continue
        if p.kind in ("image", "video"):
            ok = known.get(content) == "overlays"
        elif p.kind == "phone":
            ok = known.get(content) in ("overlays", "broll")  # screenshots and screen recordings
        else:  # text, emoji, title, statement
            ok = bool(content.strip())
        if ok and free(*span):
            taken.append(span)
            popups.append(PopUp(kind=p.kind, content=content, start=span[0], end=min(span[1], duration),
                                position=p.position))
    sfx = [SoundEffect(asset=s.asset, start=words[s.at_word].start)
           for s in d.sfx if known.get(s.asset) == "sfx" and 0 <= s.at_word < len(words)]
    music = Music(asset=d.music) if known.get(d.music) == "music" else None

    # Punch-ins sit on the speaker layer, so they only clash with each other (and are pointless under full b-roll).
    zooms: list[Zoom] = []
    hidden = [(b.start, b.end) for b in broll if b.mode == "full"]
    for z in sorted(d.zooms, key=lambda z: z.from_word):
        span = _span(words, z.from_word, z.to_word)
        if not span:
            continue
        s, e = span[0], min(span[1], duration)
        if any(s < ze and e > zs for zs, ze in [*((x.start, x.end) for x in zooms), *hidden]):
            continue
        zooms.append(Zoom(start=s, end=e, scale=min(max(z.scale, 1.0), 1.25)))

    out = cfg["output"]
    return EDL(video_id=video_id, source=source_rel, format=fmt or cfg["format"], fps=out["fps"], width=out["width"],
               height=out["height"], duration=duration, hook=d.hook, segments=segments, words=words,
               broll=broll, popups=popups, sfx=sfx, graphics=graphics, zooms=zooms, music=music)
