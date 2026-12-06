// Generated from pipeline/edl.py (uv run reel schema, then npm run types). Do not edit.

export type SchemaVersion = number;
export type VideoId = string;
/**
 * Source video path, relative to render/public/
 */
export type Source = string;
export type Format = string;
export type Fps = number;
export type Width = number;
export type Height = number;
export type Duration = number;
/**
 * Title text shown during the first seconds
 */
export type Hook = string;
export type SrcStart = number;
export type SrcEnd = number;
/**
 * Punch-in scale for this segment
 */
export type Zoom = number;
export type Segments = Segment[];
export type Text = string;
export type Start = number;
export type End = number;
export type Emphasis = boolean;
export type Words = Word[];
/**
 * Path relative to library/, e.g. broll/laptop-typing.mp4
 */
export type Asset = string;
export type Start1 = number;
export type End1 = number;
export type Mode = "full" | "split" | "behind";
/**
 * Second of the asset's own video to start playing from (ignored for stills); lets a clip begin partway into a long recording
 */
export type SrcStart1 = number;
/**
 * Size of the recording in pixels (gives its aspect ratio)
 */
export type Width1 = number;
export type Height1 = number;
/**
 * Width / height of the box the keys were planned for; used to keep the view inside the recording
 */
export type Aspect = number;
/**
 * @minItems 1
 */
export type Keys = [CameraKey, ...CameraKey[]];
/**
 * Seconds from the start of the b-roll slot (not the output timeline)
 */
export type T = number;
/**
 * Centre of the view across the recording, 0 = left edge, 1 = right edge
 */
export type X = number;
/**
 * Centre of the view down the recording, 0 = top edge, 1 = bottom edge
 */
export type Y = number;
/**
 * 1 = the recording fills the box (cover); 2 = twice as close
 */
export type Zoom1 = number;
export type Broll = BRoll[];
export type Kind = "text" | "emoji" | "image" | "video" | "title" | "statement" | "logo" | "phone";
/**
 * Text, emoji, 'si:<slug>' for logo, or a library-relative path
 */
export type Content = string;
export type Start2 = number;
export type End2 = number;
export type Position = "top" | "center" | "bottom" | "top-left" | "top-right" | "bottom-left" | "bottom-right";
export type Popups = PopUp[];
export type Asset1 = string;
export type Start3 = number;
export type Volume = number;
export type Sfx = SoundEffect[];
export type Start4 = number;
export type End3 = number;
export type Spec = BstSpec | ArraySpec | CodeSpec | FlowSpec | StackSpec | ChipsSpec | TogglesSpec | CustomSpec;
export type Template = "bst";
export type Title = string;
export type Op = "insert" | "search" | "highlight" | "remove";
export type Value = number;
export type At = number;
export type Ops = BstOp[];
export type Template1 = "array";
export type Title1 = string;
export type Values = number[];
export type Style = "bars" | "boxes";
export type Op1 = "compare" | "swap" | "mark" | "pointer" | "split";
export type I = number;
export type J = number | null;
export type Label = string;
export type At1 = number;
export type Ops1 = ArrayOp[];
export type Template2 = "code";
export type Title2 = string;
export type Language = string;
export type Code = string;
export type Op2 = "type" | "highlight";
export type Lines = number[];
export type At2 = number;
export type Ops2 = CodeOp[];
export type Template3 = "flow";
export type Title3 = string;
export type Direction = "lr" | "tb";
export type Id = string;
export type Label1 = string;
export type Kind1 = "client" | "server" | "db" | "queue" | "plain";
export type Nodes = FlowNode[];
export type Source1 = string;
export type Target = string;
export type Label2 = string;
export type Edges = FlowEdge[];
export type Op3 = "reveal" | "pulse" | "traverse";
export type Ids = string[];
export type At3 = number;
export type Ops3 = FlowOp[];
export type Template4 = "stack";
export type Title4 = string;
export type Style1 = "boxes" | "cars";
export type Input = string[];
export type Op4 = "push" | "pop" | "blocked" | "highlight" | "cursor";
export type Label3 = string;
export type I1 = number | null;
export type At4 = number;
export type Ops4 = StackOp[];
export type Template5 = "chips";
export type Title5 = string;
export type Label4 = string;
export type Icon = string;
export type Style2 = "dark" | "accent" | "light" | "logo";
export type Items = Chip[];
export type Joiner = string;
export type Rows = ChipRow[];
export type Op5 = "reveal" | "pulse";
export type I2 = number;
export type At5 = number;
export type Ops5 = ChipsOp[];
export type Template6 = "toggles";
export type Title6 = string;
export type Label5 = string;
export type Icon1 = string;
export type Highlight = boolean;
export type Items1 = ToggleItem[];
export type Op6 = "on" | "off" | "highlight";
export type I3 = number;
export type At6 = number;
export type Ops6 = TogglesOp[];
export type Template7 = "custom";
export type Title7 = string;
export type Component = string;
export type Beats = number[];
export type Graphics = Graphic[];
export type Start5 = number;
export type End4 = number;
export type Scale = number;
export type Zooms = Zoom2[];
export type Asset2 = string;
export type Volume1 = number;
/**
 * Cover headline, ~3-6 words; *word* is highlighted
 */
export type Title8 = string;
/**
 * Output-timeline second of the speaker frame used as the background
 */
export type Time = number;
/**
 * Raw-recording second to use instead of `time`; may be a moment cut from the edit
 */
export type SourceTime = number | null;
/**
 * Px from the frame's bottom to the title card, when it covers the face
 */
export type CardBottom = number | null;
/**
 * Path relative to library/
 */
export type Asset3 = string;
export type Duration1 = number;
/**
 * Second of the clip to start playing from
 */
export type StartFrom = number;
export type Fit = "full" | "card";
export type Start6 = number;
export type End5 = number;
export type Top = number;
export type CaptionMoves = CaptionMove[];
/**
 * The speaker with the background removed (transparent WebM), relative to render/public/; needed for any b-roll in mode 'behind'
 */
export type Cutout = string | null;

export interface EDL {
  schema_version?: SchemaVersion;
  video_id: VideoId;
  source: Source;
  format: Format;
  fps: Fps;
  width: Width;
  height: Height;
  duration: Duration;
  hook?: Hook;
  segments: Segments;
  words: Words;
  broll?: Broll;
  popups?: Popups;
  sfx?: Sfx;
  graphics?: Graphics;
  zooms?: Zooms;
  music?: Music | null;
  cover?: Cover | null;
  cold_open?: ColdOpen | null;
  caption_moves?: CaptionMoves;
  cutout?: Cutout;
}
/**
 * A kept range of the source video, laid end-to-end on the output timeline.
 */
export interface Segment {
  src_start: SrcStart;
  src_end: SrcEnd;
  zoom?: Zoom;
}
export interface Word {
  text: Text;
  start: Start;
  end: End;
  emphasis?: Emphasis;
}
export interface BRoll {
  asset: Asset;
  start: Start1;
  end: End1;
  mode?: Mode;
  src_start?: SrcStart1;
  /**
   * Pan and zoom over a screen recording; null = a still crop
   */
  camera?: Camera | null;
}
/**
 * A virtual camera over a screen recording: it pans and zooms to follow the cursor and what is being said.
 *
 * Hand-editable. The renderer interpolates between keys, so a handful of them is enough.
 */
export interface Camera {
  width: Width1;
  height: Height1;
  aspect: Aspect;
  keys: Keys;
}
export interface CameraKey {
  t: T;
  x: X;
  y: Y;
  zoom?: Zoom1;
}
/**
 * Something that pops in over the speaker.
 *
 * text/emoji: a card or emoji. image/video: a library overlay. title: a title card where *word* is
 * marker-highlighted. statement: big left-aligned text where *word* is accented. logo: a brand logo
 * sticker, content "si:<simple-icons slug>" (may overlap other overlays). phone: a library image or clip
 * shown inside a phone frame.
 */
export interface PopUp {
  kind?: Kind;
  content: Content;
  start: Start2;
  end: End2;
  position?: Position;
}
export interface SoundEffect {
  asset: Asset1;
  start: Start3;
  volume?: Volume;
}
/**
 * Explainer graphic in a top-half card, speaker visible below.
 */
export interface Graphic {
  start: Start4;
  end: End3;
  spec: Spec;
}
/**
 * Binary search tree built and queried step by step.
 */
export interface BstSpec {
  template: Template;
  title?: Title;
  ops: Ops;
}
export interface BstOp {
  op: Op;
  value: Value;
  at: At;
}
/**
 * Array for sorting / searching walkthroughs. Indices refer to positions at the time of the op.
 */
export interface ArraySpec {
  template: Template1;
  title?: Title1;
  values: Values;
  style?: Style;
  ops: Ops1;
}
export interface ArrayOp {
  op: Op1;
  i: I;
  j?: J;
  label?: Label;
  at: At1;
}
export interface CodeSpec {
  template: Template2;
  title?: Title2;
  language?: Language;
  code: Code;
  ops: Ops2;
}
export interface CodeOp {
  op: Op2;
  lines: Lines;
  at: At2;
}
/**
 * Nodes and edges: architecture diagrams, request flows, BFS/DFS.
 */
export interface FlowSpec {
  template: Template3;
  title?: Title3;
  direction?: Direction;
  nodes: Nodes;
  edges: Edges;
  ops: Ops3;
}
export interface FlowNode {
  id: Id;
  label: Label1;
  kind?: Kind1;
}
export interface FlowEdge {
  source: Source1;
  target: Target;
  label?: Label2;
}
export interface FlowOp {
  op: Op3;
  ids: Ids;
  at: At3;
}
/**
 * Stack (LIFO) as a horizontal lane: bottom on the left, items push in and pop out on the right.
 * `cars` draws a top-down driveway (the item that's stuck is the one first in); `input` adds a row of
 * tokens above the lane with a cursor, for walkthroughs such as bracket matching.
 */
export interface StackSpec {
  template: Template4;
  title?: Title4;
  style?: Style1;
  input?: Input;
  ops: Ops4;
}
export interface StackOp {
  op: Op4;
  label?: Label3;
  i?: I1;
  at: At4;
}
/**
 * Rows of pills (icon + short label) linked top-down by hand-drawn arrows, drawn straight on the
 * footage. Rows appear on `reveal`; `pulse` bounces one.
 */
export interface ChipsSpec {
  template: Template5;
  title?: Title5;
  rows: Rows;
  ops: Ops5;
}
export interface ChipRow {
  items: Items;
  joiner?: Joiner;
}
export interface Chip {
  label?: Label4;
  icon?: Icon;
  style?: Style2;
}
export interface ChipsOp {
  op: Op5;
  i: I2;
  at: At5;
}
/**
 * A settings-style panel: rows of icon + label + switch; switches flip on at word times. `title` is the
 * small header above the panel. The footage dims behind it.
 */
export interface TogglesSpec {
  template: Template6;
  title?: Title6;
  items: Items1;
  ops: Ops6;
}
export interface ToggleItem {
  label: Label5;
  icon?: Icon1;
  highlight?: Highlight;
}
export interface TogglesOp {
  op: Op6;
  i: I3;
  at: At6;
}
/**
 * One-off component written by the graphics agent (render/src/generated/).
 */
export interface CustomSpec {
  template: Template7;
  title?: Title7;
  component: Component;
  beats?: Beats;
}
/**
 * Deliberate instant punch-in on the speaker for a key line (multiplies any Segment.zoom).
 */
export interface Zoom2 {
  start: Start5;
  end: End4;
  scale?: Scale;
}
export interface Music {
  asset: Asset2;
  volume?: Volume1;
}
/**
 * The Reel's cover image (Explore page and profile grid): a clean speaker frame with a title card.
 *
 * Rendered as a separate JPEG; it is never part of the video.
 */
export interface Cover {
  title: Title8;
  time: Time;
  source_time?: SourceTime;
  card_bottom?: CardBottom;
}
/**
 * A silent clip shown before the first word, usually the result the video promises.
 *
 * It occupies the start of the output timeline, so the first speaker segment begins at `duration`.
 */
export interface ColdOpen {
  asset: Asset3;
  duration: Duration1;
  start_from?: StartFrom;
  fit?: Fit;
}
/**
 * Captions that start inside this window sit at `top` (a fraction of the frame height) instead of their usual
 * place, e.g. to clear a full-screen card with text of its own. Only formats that read it (captions-only-v1) use it.
 */
export interface CaptionMove {
  start: Start6;
  end: End5;
  top: Top;
}
