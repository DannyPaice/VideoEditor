"""Turn a cut transcript + asset library (+ optional brief) into an EDL.

Claude decides *what* goes *where* by referencing word indices; this module converts those
indices to exact output-timeline seconds and enforces library/format constraints. If Claude is
unavailable, `rule_decisions` produces a simpler keyword-matched plan.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from . import briefs, claude, config, library, retention, review, sound
from . import camera as camera_mod
from .edl import (EDL, BRoll, Camera, ColdOpen, Cover, FlowEdge, FlowNode, Graphic, GraphicSpec, Music, PopUp, PopUpPosition, Segment,
                  SoundEffect, Word, Zoom)
from .retention import MAX_ZOOM, MIN_ZOOM, snap_zoom  # noqa: F401  (re-exported)
from .sources import logos


class FocusPick(BaseModel):
    at_word: int
    text: str = Field(description="Text written on screen in the recording that the camera should be on")


class BRollPick(BaseModel):
    asset: str
    from_word: int
    to_word: int
    mode: Literal["full", "split", "behind"]
    moment: int | None = Field(
        default=None, description="Long recordings only: the number (#n in the library list) of the moment "
        "that shows what the speaker is saying; the clip starts there. Null for other clips")
    src_start: float = Field(
        default=0.0, description="Second of the clip to start playing from, when the brief names a time "
        "(`file@m:ss`) in a long recording; else 0. Wins over `moment`")
    camera: bool = Field(
        default=True, description="false for animations and footage made to be seen whole (a handheld phone shot, a "
        "motion graphic): no cursor-following camera, the clip plays as it is. Leave true for screen recordings")
    focus: list[FocusPick] = Field(
        default_factory=list, description="Screen recordings only, optional: put the camera on this on-screen text "
        "while this word is said. The camera already follows the cursor and any word that is also written on screen")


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


class CoverPick(BaseModel):
    title: str = Field(description="Cover headline, 3-6 words, one *highlighted* word")
    at_word: int = Field(description="Word during which the speaker frame for the cover is taken")


class ColdOpenPick(BaseModel):
    asset: str = Field(description="The library clip the brief names as the cold open")
    start_from: float = Field(0.0, description="Second of the clip where the moment worth seeing begins")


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
    cover: CoverPick | None = Field(None, description="The Reel's cover image for the Explore page and profile grid")
    cold_open: ColdOpenPick | None = Field(None, description="Only when the brief names a cold open clip; else null")


SYSTEM = """You are the editor for a short-form channel about building with AI, side projects and startups. You receive a word-indexed transcript of a \
talking-head reel (already trimmed of silences) and an asset library. Decide the edit by referencing word indices.

Editing rules:
- Keep the speaker's face visible for the first 3 seconds of speech and the final CTA; b-roll goes on concrete \
nouns/actions.
- Pace: put something new on screen about every 3 seconds. In order of preference: proof footage, a graphic step or \
highlight as the speaker refers to it, a pop-up, a zoom. The editor adds punch-ins on cuts in any long stretch you \
leave, and the format pushes in slowly on long takes, so never add a filler overlay just to fill time.
- Proof: show, don't just say. When the brief's recording list ties a clip to a line, use that clip on that line (the \
list is your only description of what a clip shows; never use a clip for something it doesn't show).
- `behind` (a b-roll mode) fills the frame with the clip and puts the speaker, cut out, in front of it, smaller and \
low in the frame. Use it for at most two clips, for scenic or generated b-roll where being seen in front of it \
adds something (the thing they are describing, a place, an animation made for it). It never gets the \
cursor-following camera, so do not put a screen recording behind the speaker: it would sit centred and mostly \
hidden. Screen recordings go split or full, where the camera follows the cursor. Everywhere else use full or split. \
The editor changes it to split/full for any look that can't draw it.
- Each b-roll spans 1.5-5s of speech. "split" is a wide card above the speaker: only for landscape clips. Portrait \
clips go "full" (or in a phone pop-up). Screenshots (broll/fetched/screenshot/) are always split and need ~3-4s \
to be read.
- A long recording plays from its start unless you choose where. Its moments are listed under it in the library \
(`#n m:ss-m:ss what is happening | on screen: text`): set `moment` to the number of the one that shows what the \
speaker is saying right then, and never pick a clip for something none of its moments show. When the brief names a \
time in a clip (e.g. "`rec.mov@4:12`" = 4 minutes 12 seconds in), set `src_start` to that many seconds (252) instead.
- Screen recordings get a camera that follows the cursor and zooms on text the speaker names. To pin it to a \
specific thing, add `focus` entries: the word it should arrive on and the text written on screen (copy it from the \
moment's "on screen" list). Skip `focus` when the cursor already shows where to look. Set `camera` false on anything that is not a screen \
recording (animations, handheld phone footage of a laptop, scenery) so it is not panned or zoomed.
- Cold open: a silent ~1s clip of the result, shown before the first word. Set `cold_open` ONLY when the brief names \
one (e.g. "Cold open: `file.mov`") and that file is in the library; otherwise null. It is added before the \
transcript, so it doesn't use any words and doesn't count towards overlay limits.
- Pop-ups reinforce a key number, term or punchline in 1-4 words; emoji pop-ups sparingly. image/video pop-ups \
use overlays/ assets (logos, screenshots, short reaction or demo clips) as `content`. Never two overlays at once \
(logo stickers excepted). More pop-up kinds:
  - title: a short headline card (2-6 words); wrap the key word in *asterisks* to highlight it, e.g. "Start with a *pain point*".
  - statement: a big multi-line statement over dimmed footage (max ~12 words, one per reel at most); put line \
breaks as \\n and *asterisks* around the accented words. Use it ONLY where the creator's brief explicitly asks for \
a statement on a specific line (e.g. "Statement: ..."), on exactly that line; never on your own initiative.
  - logo: a brand logo sticker when a tool/brand is named; `content` "si:<brand>" (e.g. si:github, si:notion, si:claude), \
position top-left/top-right (or bottom-left/bottom-right). Stickers may overlap other overlays; 1-2s each. A sticker \
can also be a transparent overlays/ asset used verbatim as `content` (e.g. a mascot named in the library list): use it \
when the speaker names that character, once per name.
  - phone: a library screenshot or screen recording (broll/ or overlays/) shown inside a tilted phone frame, \
position top-right or top-left; for app demos.
- Emphasise ~1 word per sentence: numbers, the key term, or the payoff word.
- SFX: the editor already adds the same sounds for every graphic, b-roll, pop-up and graphic step. Add an sfx only \
as a rare accent with a different sound (e.g. a thud on the one payoff line, or one the brief asks for); usually \
leave the list empty.
- Only use asset paths that appear in the library list verbatim. Fewer, well-placed edits beat many.
- Zooms: an instant slight punch-in (scale 1.08-1.15) on the speaker for a key line, e.g. a tip's headline or \
the payoff, held for that phrase (1-4s). Only where the speaker is visible (not under full b-roll); a few per reel. \
A zoom must be part of a cut, never start straight after one: edges near a cut are moved onto it automatically.
- Pauses: if a cut lands too fast before a new section (e.g. right before "Tip two"), restore a beat (0.3-1.0s) \
after the last word of the previous section. Only works where a silence was cut; use sparingly, and never so that \
one gap sounds noticeably longer than the others.
- Cover: the still image people see on the Explore page and profile grid before they press play. Write a 3-6 \
word headline (about 30 characters at most) with one *highlighted* word. It should make a stranger curious \
while only claiming what the video delivers; make it a different line from the hook title where you can. If the \
brief gives a cover title, use it verbatim. `at_word` picks the frame of the speaker used behind it: a word \
where they are likely facing the camera with energy, such as the payoff or an emphasised word, not the very \
start or end of the video.

Explainer graphics (animated diagram in a card at the top; the speaker stays visible below). Use one only while \
the speaker is explaining a concept that a diagram makes clearer, spanning that whole explanation (typically 4-12s). \
Every op's at_word is the word where the speaker says that step ("insert EIGHT", "then we SWAP them"):
- bst: ops insert/search/highlight/remove with `value`. Build the tree with inserts first, then search.
- array: `values` + `style`; ops compare(i,j) / swap(i,j) / mark(i[,j] range, e.g. sorted) / pointer(i,label; \
i=-1 removes) / split(i: gap after i). Positions refer to the array as it is at that moment.
- code: `language`, `code` (short, readable at phone size: aim for at most 7 lines of 32 characters; in markdown, \
a line starting "# " is shown as a coloured section label); ops type(lines) to reveal, highlight(lines) to point at \
lines when the speaker goes back to them, highlight with empty lines to light everything again. The newest typed \
lines are picked out automatically.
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
Follow the speech: use highlight (code, toggles) and pulse (chips, flow) when the speaker refers back to an item. \
Whatever a call to action asks viewers to save must be fully lit and on screen during that ask: keep that graphic's \
to_word on the last word.
Graphics take priority over b-roll and pop-ups; nothing else may overlap them. Never start a graphic in \
the first 3 seconds (the hook title is on screen)."""


LANDSCAPE_HINT = """ (16:9 landscape, cinematic, the notebook look). B-roll always fills the frame. \
The top card area is short, so use at most 2 graphics and keep them small (chips or a short code card); prefer \
title and text pop-ups."""

ROAD_HINT = """ (16:9 landscape vlog, the Road to $1k series). Full-frame real-life b-roll on concrete actions. \
Key lines are `title` pop-ups at position top-left or top-right: write the words exactly as spoken (they appear one \
by one as said), with *asterisks* around the payoff words. Use red accents sparingly (two or three a video, on \
the very key words). A spoken list is one title with \\n between items and no asterisks (white, growing in size). The hook is written the same \
way, from words in the first sentence. No graphics, chips, stickers, phones or zooms."""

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
Visual format: {fmt}{ROAD_HINT if fmt.startswith("road") else NOTEBOOK_HINT if fmt.startswith("notebook") else LANDSCAPE_HINT if fmt.startswith("landscape") else ""}"""
    if brief:
        prompt += f"\n\nCreator's brief (guidance only; the transcript is what was actually said):\n{brief.as_prompt()}"
    prompt += review.lessons_for_prompt("edit")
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


def cover_from_pick(pick: CoverPick | None, hook: str, words: list[Word], duration: float,
                    brief_title: str = "") -> Cover | None:
    """Title: the brief's, else the planner's, else the hook. Frame: the middle of the picked word.

    An unusable word index falls back to the first emphasised word, then to one second in.
    """
    title = (brief_title or (pick.title if pick else "") or hook).strip()
    if not title:
        return None
    if pick and 0 <= pick.at_word < len(words):
        word = words[pick.at_word]
    else:
        word = next((w for w in words if w.emphasis), None)
    time = (word.start + word.end) / 2 if word else 1.0
    return Cover(title=title, time=round(min(max(time, 0.0), max(duration - 0.1, 0.0)), 3))


_SPEC = TypeAdapter(GraphicSpec)
HOLD_TO_END = 0.6  # a graphic ending this close to the end of the video stays up until it ends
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


def broll_src_start(wanted: float, asset, seconds: float) -> float:
    """Where a b-roll video starts inside its file: 0 for stills, and never so late that the clip runs out.

    A moment too close to the end of the file is pulled back so the b-roll still plays for its whole slot; a clip
    shorter than the slot starts at 0 (nothing to skip into)."""
    if asset.path.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif")) or wanted <= 0 or asset.duration <= 0:
        return 0.0
    return round(max(0.0, min(wanted, asset.duration - seconds)), 3)


def broll_camera(asset, pick: BRollPick, words: list[Word], span: tuple[float, float], end: float, src_start: float,
                 mode: str, size: tuple[int, int] | None) -> Camera | None:
    """A pan-and-zoom camera for a b-roll clip that is a screen recording, else None.

    Never fails the plan: the camera is an improvement over a still crop, so a problem is reported and skipped."""
    if asset.path.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif")) or not asset.width or not asset.height:
        return None
    if mode == "behind" and not (config.load().get("cutout") or {}).get("camera", False):
        return None  # green screen and cursor-follow don't run together (config cutout.camera turns that back on)
    out = config.load()["output"]
    frame_w, frame_h = size or (out["width"], out["height"])
    if mode == "split":
        box = camera_mod.cfg()["split_aspect"]
    elif mode == "behind" and frame_h > frame_w:
        # The speaker covers the lower part of the frame, so a recording is planned for (and drawn in) the strip above
        # their head: the camera aims at what can be seen. The renderer sizes that strip from this aspect.
        box = frame_w / (frame_h * float((config.load().get("cutout") or {}).get("view", 0.44)))
    else:
        box = frame_w / frame_h
    lo, hi = sorted((pick.from_word, pick.to_word))
    spoken = [(w.text, round(w.start - span[0], 2)) for w in words[lo:hi + 1] if w.start >= span[0] - 0.01]
    hints = [(round(words[h.at_word].start - span[0], 2), h.text) for h in pick.focus if 0 <= h.at_word < len(words)]
    try:
        return camera_mod.camera_for(config.LIBRARY / asset.path, asset.width, asset.height, src_start,
                                     end - span[0], box, spoken, hints)
    except Exception as e:  # noqa: BLE001
        print(f"  ! no camera for {asset.path}: {e}")
        return None


def cold_open_from_pick(pick: ColdOpenPick | None, assets: dict, seconds: float, fps: int) -> ColdOpen | None:
    """None unless the clip is a usable library visual with at least half a second to show."""
    asset = assets.get(pick.asset) if pick else None
    if not asset or asset.kind not in ("broll", "overlays") or seconds <= 0:
        return None
    still = asset.path.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif"))
    start = 0.0 if still else max(pick.start_from, 0.0)
    length = seconds if still else min(seconds, asset.duration - start)
    length = int(length * fps) / fps  # whole frames, so speech starts exactly where the clip ends
    if length < 0.5:
        return None
    fit = "card" if asset.shape in ("landscape", "square") else "full"
    return ColdOpen(asset=asset.path, duration=round(length, 4), start_from=round(start, 3), fit=fit)


def to_edl(video_id: str, source_rel: str, segments: list[Segment], words: list[Word], d: Decisions,
           custom_components: dict[int, str] | None = None, fmt: str | None = None,
           cover_title: str = "", size: tuple[int, int] | None = None) -> EDL:
    """`custom_components` maps the index of a custom pick in `d.graphics` to its generated component.
    `fmt` overrides config.yaml `format`; `size` (width, height) overrides config.yaml output."""
    cfg = config.load()
    landscape = bool(size and size[0] > size[1])
    duration = round(sum(s.src_end - s.src_start for s in segments), 3)
    assets = {a.path: a for a in library.load_index()}
    known = {path: a.kind for path, a in assets.items()}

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
        if g and duration - g.end <= HOLD_TO_END:  # don't fade a card out just before the video stops
            g = g.model_copy(update={"end": duration})
        if g and free(g.start, g.end):
            taken.append((g.start, g.end))
            graphics.append(g)

    broll = []
    cutout_cfg, behind_used = cfg.get("cutout") or {}, 0
    for p in sorted(d.broll, key=lambda p: p.from_word):
        span = _span(words, p.from_word, p.to_word)
        if span and known.get(p.asset) == "broll" and free(*span):
            taken.append(span)
            mode = "split" if "/fetched/screenshot/" in p.asset else p.mode  # full-frame crop cuts page text
            if landscape or assets[p.asset].shape == "portrait":  # landscape: b-roll fills the wide frame
                mode = "full"  # the wide split card would crop a tall clip to a strip
            if p.mode == "behind" and "/fetched/screenshot/" not in p.asset:
                if cutout_cfg.get("method") and (fmt or cfg["format"]) in cutout_cfg.get("formats", []) \
                        and behind_used < cutout_cfg.get("max_behind", 2):
                    mode, behind_used = "behind", behind_used + 1  # fills the frame, any clip shape
                elif not (landscape or assets[p.asset].shape == "portrait"):
                    mode = "split" if assets[p.asset].shape == "landscape" else "full"  # the format can't draw it
            end = min(span[1], duration)
            wanted = p.src_start
            if wanted <= 0 and p.moment is not None and 0 <= p.moment < len(assets[p.asset].moments):
                wanted = assets[p.asset].moments[p.moment].start
            src_start = broll_src_start(wanted, assets[p.asset], end - span[0])
            cam = broll_camera(assets[p.asset], p, words, span, end, src_start, mode, size) if p.camera else None
            broll.append(BRoll(asset=p.asset, start=span[0], end=end, mode=mode, src_start=src_start, camera=cam))
    popups = []
    for p in sorted(d.popups, key=lambda p: p.from_word):
        span = _span(words, p.from_word, p.to_word)
        if not span:
            continue
        content = p.content
        if p.kind == "logo":
            # Stickers are small and may sit on top of anything else, so they don't claim time. A sticker is a brand
            # icon ("si:<slug>") or a transparent overlays/ asset (a mascot); a video one can't outlast its file.
            end = min(span[1], duration)
            if known.get(content) == "overlays":
                asset = assets[content]
                if not content.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif")) and asset.duration > 0:
                    end = min(end, span[0] + asset.duration)
            else:
                content = _icon(content if content.startswith("si:") else f"si:{content}")
            if content and end - span[0] >= 0.3:
                popups.append(PopUp(kind="logo", content=content, start=span[0], end=end, position=p.position))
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
    hidden = [(b.start, b.end) for b in broll if b.mode in ("full", "behind")]
    cuts = retention.cut_points(segments)
    for z in sorted(d.zooms, key=lambda z: z.from_word):
        span = _span(words, z.from_word, z.to_word)
        if not span:
            continue
        s, e = snap_zoom(span[0], min(span[1], duration), cuts, duration,
                         cfg.get("edit", {}).get("zoom_snap_s", 0.75), cfg["output"]["fps"])
        if any(s < ze and e > zs for zs, ze in [*((x.start, x.end) for x in zooms), *hidden]):
            continue
        zooms.append(Zoom(start=s, end=e, scale=min(max(z.scale, 1.0), 1.25)))

    out = cfg["output"]
    edl = EDL(video_id=video_id, source=source_rel, format=fmt or cfg["format"], fps=out["fps"], width=(size or (out["width"], 0))[0],
              height=(size or (0, out["height"]))[1], duration=duration, hook=d.hook, segments=segments, words=words,
              broll=broll, popups=popups, sfx=sfx, graphics=graphics, zooms=zooms, music=music,
              cover=cover_from_pick(d.cover, d.hook, words, duration, cover_title),
              # The file itself is made by matte.make (plan and render do it); only its place is fixed here.
              cutout=f"media/{video_id}.cutout.webm" if behind_used else None)
    edit_cfg = cfg.get("edit", {})
    edit_cfg = {**edit_cfg, **edit_cfg.get("formats", {}).get(edl.format, {})}  # per-format overrides
    retention.fill_static(edl, lambda e: [t for t, _ in review.visual_events(e)],
                          edit_cfg.get("max_static_s", 0), edit_cfg.get("auto_zoom_scale", 1.08))
    cold = cold_open_from_pick(d.cold_open, assets, edit_cfg.get("cold_open_s", 0), out["fps"])
    if cold:
        edl = retention.add_cold_open(edl, cold)
    edl.sfx = sound.design(edl, edl.sfx, cfg.get("sound", {}),
                           {path for path, kind in known.items() if kind == "sfx"})
    return edl
