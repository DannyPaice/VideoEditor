"""Edit Decision List: the contract between the Python planner and the Remotion renderer.

All times are in seconds on the OUTPUT timeline (after deadspace cuts), except
`Segment.src_start/src_end` which point into the source video. TypeScript types in
render/src/edl.types.ts are generated from this file (`reel schema`), so change it here only.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

SCHEMA_VERSION = 1


class Segment(BaseModel):
    """A kept range of the source video, laid end-to-end on the output timeline."""

    src_start: float
    src_end: float
    zoom: float = Field(1.0, ge=1.0, le=1.5, description="Punch-in scale for this segment")


class Word(BaseModel):
    text: str
    start: float
    end: float
    emphasis: bool = False


class CameraKey(BaseModel):
    t: float = Field(ge=0, description="Seconds from the start of the b-roll slot (not the output timeline)")
    x: float = Field(ge=0, le=1, description="Centre of the view across the recording, 0 = left edge, 1 = right edge")
    y: float = Field(ge=0, le=1, description="Centre of the view down the recording, 0 = top edge, 1 = bottom edge")
    zoom: float = Field(1.0, ge=1.0, le=4.0, description="1 = the recording fills the box (cover); 2 = twice as close")


class Camera(BaseModel):
    """A virtual camera over a screen recording: it pans and zooms to follow the cursor and what is being said.

    Hand-editable. The renderer interpolates between keys, so a handful of them is enough."""

    width: int = Field(gt=0, description="Size of the recording in pixels (gives its aspect ratio)")
    height: int = Field(gt=0)
    aspect: float = Field(gt=0, description="Width / height of the box the keys were planned for; used to keep "
                          "the view inside the recording")
    keys: list[CameraKey] = Field(min_length=1)


class BRoll(BaseModel):
    asset: str = Field(description="Path relative to library/, e.g. broll/laptop-typing.mp4")
    start: float
    end: float
    # full = covers the speaker, split = top half, behind = fills the frame with the speaker cut out in front of it
    mode: Literal["full", "split", "behind"] = "full"
    src_start: float = Field(0.0, ge=0, description="Second of the asset's own video to start playing from "
                             "(ignored for stills); lets a clip begin partway into a long recording")
    camera: Camera | None = Field(None, description="Pan and zoom over a screen recording; null = a still crop")


PopUpPosition = Literal["top", "center", "bottom", "top-left", "top-right", "bottom-left", "bottom-right"]


class PopUp(BaseModel):
    """Something that pops in over the speaker.

    text/emoji: a card or emoji. image/video: a library overlay. title: a title card where *word* is
    marker-highlighted. statement: big left-aligned text where *word* is accented. logo: a brand logo
    sticker, content "si:<simple-icons slug>" (may overlap other overlays). phone: a library image or clip
    shown inside a phone frame.
    """

    kind: Literal["text", "emoji", "image", "video", "title", "statement", "logo", "phone"] = "text"
    content: str = Field(description="Text, emoji, 'si:<slug>' for logo, or a library-relative path")
    start: float
    end: float
    position: PopUpPosition = "top"


class SoundEffect(BaseModel):
    asset: str
    start: float
    volume: float = Field(0.6, ge=0, le=1)


class BstOp(BaseModel):
    op: Literal["insert", "search", "highlight", "remove"]
    value: int
    at: float


class BstSpec(BaseModel):
    """Binary search tree built and queried step by step."""

    template: Literal["bst"]
    title: str = ""
    ops: list[BstOp]


class ArrayOp(BaseModel):
    op: Literal["compare", "swap", "mark", "pointer", "split"]
    i: int
    j: int | None = None
    label: str = ""  # pointer name, e.g. "lo", "mid", "hi"
    at: float


class ArraySpec(BaseModel):
    """Array for sorting / searching walkthroughs. Indices refer to positions at the time of the op."""

    template: Literal["array"]
    title: str = ""
    values: list[int]
    style: Literal["bars", "boxes"] = "boxes"
    ops: list[ArrayOp]


class CodeOp(BaseModel):
    op: Literal["type", "highlight"]
    lines: list[int]  # 1-based
    at: float


class CodeSpec(BaseModel):
    template: Literal["code"]
    title: str = ""
    language: str = "python"
    code: str
    ops: list[CodeOp]


class FlowNode(BaseModel):
    id: str
    label: str
    kind: Literal["client", "server", "db", "queue", "plain"] = "plain"


class FlowEdge(BaseModel):
    source: str
    target: str
    label: str = ""


class FlowOp(BaseModel):
    op: Literal["reveal", "pulse", "traverse"]
    ids: list[str]  # node ids; for traverse, the path in order
    at: float


class FlowSpec(BaseModel):
    """Nodes and edges: architecture diagrams, request flows, BFS/DFS."""

    template: Literal["flow"]
    title: str = ""
    # lr: layers left-to-right (pipelines). tb: layers top-down (hierarchies, one node fanning out).
    direction: Literal["lr", "tb"] = "lr"
    nodes: list[FlowNode]
    edges: list[FlowEdge]
    ops: list[FlowOp]


class StackOp(BaseModel):
    op: Literal["push", "pop", "blocked", "highlight", "cursor"]
    label: str = ""  # push: the item's text
    # blocked/highlight: slot from the bottom (0 = first in; -1 clears highlight). cursor: input token (-1 hides).
    i: int | None = None
    at: float


class StackSpec(BaseModel):
    """Stack (LIFO) as a horizontal lane: bottom on the left, items push in and pop out on the right.
    `cars` draws a top-down driveway (the item that's stuck is the one first in); `input` adds a row of
    tokens above the lane with a cursor, for walkthroughs such as bracket matching."""

    template: Literal["stack"]
    title: str = ""
    style: Literal["boxes", "cars"] = "boxes"
    input: list[str] = []
    ops: list[StackOp]


class Chip(BaseModel):
    label: str = ""
    # Lucide icon name in kebab-case (e.g. "terminal", "image"), "si:<slug>" for a brand logo, or "".
    icon: str = ""
    style: Literal["dark", "accent", "light", "logo"] = "dark"  # logo: icon-only app tile, no label


class ChipRow(BaseModel):
    items: list[Chip]
    joiner: str = ""  # word between items in the row, e.g. "or", "+"


class ChipsOp(BaseModel):
    op: Literal["reveal", "pulse"]
    i: int  # row index
    at: float


class ChipsSpec(BaseModel):
    """Rows of pills (icon + short label) linked top-down by hand-drawn arrows, drawn straight on the
    footage. Rows appear on `reveal`; `pulse` bounces one."""

    template: Literal["chips"]
    title: str = ""
    rows: list[ChipRow]
    ops: list[ChipsOp]


class ToggleItem(BaseModel):
    label: str
    icon: str = ""  # Lucide icon name or "si:<slug>"
    highlight: bool = False


class TogglesOp(BaseModel):
    op: Literal["on", "off", "highlight"]
    i: int  # item index
    at: float


class TogglesSpec(BaseModel):
    """A settings-style panel: rows of icon + label + switch; switches flip on at word times. `title` is the
    small header above the panel. The footage dims behind it."""

    template: Literal["toggles"]
    title: str = ""
    items: list[ToggleItem]
    ops: list[TogglesOp]


class CustomSpec(BaseModel):
    """One-off component written by the graphics agent (render/src/generated/)."""

    template: Literal["custom"]
    title: str = ""
    component: str
    beats: list[float] = []


GraphicSpec = Annotated[BstSpec | ArraySpec | CodeSpec | FlowSpec | StackSpec | ChipsSpec | TogglesSpec | CustomSpec,
                        Field(discriminator="template")]


class Graphic(BaseModel):
    """Explainer graphic in a top-half card, speaker visible below."""

    start: float
    end: float
    spec: GraphicSpec


class Music(BaseModel):
    asset: str
    volume: float = Field(0.12, ge=0, le=1)


class Zoom(BaseModel):
    """Deliberate instant punch-in on the speaker for a key line (multiplies any Segment.zoom)."""

    start: float
    end: float
    scale: float = Field(1.1, ge=1.0, le=1.25)


class CaptionMove(BaseModel):
    """Captions that start inside this window sit at `top` (a fraction of the frame height) instead of their usual
    place, e.g. to clear a full-screen card with text of its own. Only formats that read it (captions-only-v1) use it."""

    start: float
    end: float
    top: float = Field(ge=0, le=0.95)


class Cover(BaseModel):
    """The Reel's cover image (Explore page and profile grid): a clean speaker frame with a title card.

    Rendered as a separate JPEG; it is never part of the video.
    """

    title: str = Field(min_length=1, description="Cover headline, ~3-6 words; *word* is highlighted")
    time: float = Field(ge=0, description="Output-timeline second of the speaker frame used as the background")
    source_time: float | None = Field(
        None, ge=0, description="Raw-recording second to use instead of `time`; may be a moment cut from the edit")
    # 270 keeps the tilted card's lowest corner inside the profile grid crop, which ends 240 px up.
    card_bottom: int | None = Field(
        None, ge=270, le=900, description="Px from the frame's bottom to the title card, when it covers the face")


class ColdOpen(BaseModel):
    """A silent clip shown before the first word, usually the result the video promises.

    It occupies the start of the output timeline, so the first speaker segment begins at `duration`.
    """

    asset: str = Field(description="Path relative to library/")
    duration: float = Field(ge=0.5, le=3.0)
    start_from: float = Field(0.0, ge=0, description="Second of the clip to start playing from")
    fit: Literal["full", "card"] = "full"  # card: landscape media shown whole over a blurred copy of itself


class EDL(BaseModel):
    schema_version: int = SCHEMA_VERSION
    video_id: str
    source: str = Field(description="Source video path, relative to render/public/")
    format: str
    fps: int
    width: int
    height: int
    duration: float
    hook: str = Field("", description="Title text shown during the first seconds")
    segments: list[Segment]
    words: list[Word]
    broll: list[BRoll] = []
    popups: list[PopUp] = []
    sfx: list[SoundEffect] = []
    graphics: list[Graphic] = []
    zooms: list[Zoom] = []
    music: Music | None = None
    cover: Cover | None = None
    cold_open: ColdOpen | None = None
    caption_moves: list[CaptionMove] = []
    cutout: str | None = Field(None, description="The speaker with the background removed (transparent WebM), "
                               "relative to render/public/; needed for any b-roll in mode 'behind'")

    @model_validator(mode="after")
    def _check_bounds(self) -> EDL:
        if any(b.mode == "behind" for b in self.broll) and not self.cutout:
            raise ValueError("b-roll in mode 'behind' needs a cutout; `reel cutout <id>` makes one "
                             "(plan, preview and render do it for you)")
        for item in [*self.broll, *self.popups, *self.graphics, *self.zooms, *self.caption_moves]:
            if not (0 <= item.start < item.end <= self.duration + 0.05):
                raise ValueError(f"{type(item).__name__} {item.start}-{item.end} outside 0-{self.duration}")
        if self.cold_open and self.cold_open.duration >= self.duration:
            raise ValueError("Cold open is longer than the video")
        if self.cover and self.cover.time > self.duration:
            raise ValueError(f"Cover frame at {self.cover.time} outside 0-{self.duration}")
        for s in self.sfx:
            if not 0 <= s.start <= self.duration:
                raise ValueError(f"Sfx at {s.start} outside 0-{self.duration}")
        return self
