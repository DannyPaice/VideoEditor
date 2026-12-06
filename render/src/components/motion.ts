// Pure timing logic for captions and speaker motion (motion.test.ts).
import type { Camera, EDL, Segment, Word } from "../edl.types";

// Frame where each segment starts on the output timeline. Rounding the running total (not each
// length) keeps audio and captions from drifting over many cuts. `speechFrom` is where the first one
// starts: after the cold open, if there is one.
export const segmentFrames = (segments: Segment[], fps: number, speechFrom = 0) => {
  let t = speechFrom;
  return segments.map((s) => {
    const from = Math.round(t * fps);
    t += s.src_end - s.src_start;
    return { seg: s, from, to: Math.round(t * fps) };
  });
};

export type Drift = { minSeconds: number; amount: number };
type Zooms = NonNullable<EDL["zooms"]>;

/**
 * Slow push-in over a long take: 1 at the section's first frame to 1 + amount at its last, so it resets on the
 * cut. Short sections, and any section with a punch-in, stay still.
 */
export const driftScale = (
  frame: number, fps: number, ranges: { from: number; to: number }[], zooms: Zooms, drift?: Drift,
): number => {
  if (!drift) return 1;
  const r = ranges.find((x) => frame >= x.from && frame < x.to);
  if (!r || r.to - r.from < drift.minSeconds * fps) return 1;
  if (zooms.some((z) => z.start < r.to / fps && z.end > r.from / fps)) return 1;
  return 1 + drift.amount * ((frame - r.from) / Math.max(1, r.to - r.from - 1));
};

// --- Pan between back-to-back b-roll clips (theme.broll.pan) ------------------------------------------------
export type Pan = { seconds: number; maxGap: number };
export type PanSlot = {
  panIn: boolean; // this clip arrives by panning in from the right
  outFrom: number; // frame (inside this clip's Sequence) where it starts leaving to the left, or -1 if it doesn't
  extra: number; // frames to keep the clip on screen after its own end, so it can leave (and cover the gap)
};

/**
 * Which b-roll clips pan into each other. Only full-screen clip -> full-screen clip (a clip followed by another
 * within `maxGap` seconds), so the speaker is never in frame during a pan: a split card or a "behind" clip, on
 * either side, is a plain instant cut. The first clip stays up through a short gap, then both move left together
 * over `seconds`.
 */
export const panPlan = (items: { start: number; end: number; mode?: string }[], fps: number, pan?: Pan): PanSlot[] => {
  const slots: PanSlot[] = items.map(() => ({ panIn: false, outFrom: -1, extra: 0 }));
  if (!pan) return slots;
  const frames = Math.max(1, Math.round(pan.seconds * fps));
  const order = items.map((_, i) => i).sort((x, y) => items[x].start - items[y].start);
  order.forEach((i, n) => {
    const j = order[n + 1]; // the clip that comes next in time
    if (j === undefined) return;
    const a = items[i], b = items[j];
    if (a.mode !== "full" || b.mode !== "full" || b.start < a.end - 1e-6 || b.start - a.end > pan.maxGap + 1e-6) return;
    const aStart = Math.round(a.start * fps), aEnd = Math.round(a.end * fps), bStart = Math.round(b.start * fps);
    slots[j].panIn = true;
    slots[i].outFrom = bStart - aStart;
    slots[i].extra = bStart - aEnd + frames;
  });
  return slots;
};

/** How far through a pan we are (0-1): starts slowly, is quickest in the middle, eases to a stop as the next clip settles. */
export const panProgress = (frame: number, from: number, frames: number): number => {
  const t = Math.min(1, Math.max(0, (frame - from) / Math.max(1, frames)));
  return t * t * (3 - 2 * t);
};

/** Where captions starting at `at` sit (a fraction of the frame height): a caption move that covers `at`, else the usual place. */
export const captionTopAt = (moves: { start: number; end: number; top: number }[], at: number, usual: number): number =>
  moves.find((m) => at >= m.start && at < m.end)?.top ?? usual;

// Group words into short on-screen chunks: break on sentence punctuation, pauses, maxWords, or (when set)
// before the chunk would run past maxChars.
export const chunkWords = (words: Word[], maxWords: number, maxChars?: number): Word[][] => {
  const chunks: Word[][] = [];
  let cur: Word[] = [];
  words.forEach((w, i) => {
    if (maxChars && cur.length && [...cur, w].map((x) => x.text.replace(/[.,!?;:]+$/, "")).join(" ").length > maxChars) {
      chunks.push(cur);
      cur = [];
    }
    cur.push(w);
    const next = words[i + 1];
    const pause = next ? next.start - w.end > 0.25 : true;
    if (cur.length >= maxWords || /[.!?,:;]$/.test(w.text) || pause) {
      chunks.push(cur);
      cur = [];
    }
  });
  if (cur.length) chunks.push(cur);
  return chunks;
};

/** The word being said: the last one in the chunk that has started, so the highlight never blinks between words. */
export const currentWord = (chunk: Word[], t: number): number =>
  chunk.reduce((found, w, i) => (w.start <= t + 1e-6 ? i : found), -1);

// --- Virtual camera over a screen recording (BRoll.camera) -------------------------------------------------
// A view is the centre (x, y: 0-1 across the recording) and a zoom (1 = the recording covers the box, like
// object-fit: cover). S is the recording's width/height and B the box's: the same maths is in pipeline/camera.py.

export type View = { x: number; y: number; zoom: number };

/** The visible window, as a fraction of the recording's width and height. */
export const windowSize = (S: number, B: number, zoom: number) =>
  S > B ? { w: B / (S * zoom), h: 1 / zoom } : { w: 1 / zoom, h: S / (B * zoom) };

/** Keep the window inside the recording, so no edge or background ever shows. */
export const clampView = (v: View, S: number, B: number): View => {
  const { w, h } = windowSize(S, B, v.zoom);
  const limit = (c: number, size: number) => (size >= 1 ? 0.5 : Math.min(1 - size / 2, Math.max(size / 2, c)));
  return { zoom: v.zoom, x: limit(v.x, w), y: limit(v.y, h) };
};

/** Where the camera is `t` seconds into the clip: linear between keys, held before the first and after the last. */
export const cameraAt = (cam: Camera, t: number): View => {
  const keys = cam.keys;
  const zoomOf = (k: { zoom?: number }) => k.zoom ?? 1;
  let v: View;
  if (t <= keys[0].t) v = { x: keys[0].x, y: keys[0].y, zoom: zoomOf(keys[0]) };
  else if (t >= keys[keys.length - 1].t) {
    const k = keys[keys.length - 1];
    v = { x: k.x, y: k.y, zoom: zoomOf(k) };
  } else {
    const i = keys.findIndex((k) => k.t > t);
    const a = keys[i - 1], b = keys[i];
    const p = (t - a.t) / (b.t - a.t);
    v = { x: a.x + (b.x - a.x) * p, y: a.y + (b.y - a.y) * p, zoom: zoomOf(a) + (zoomOf(b) - zoomOf(a)) * p };
  }
  return clampView(v, cam.width / cam.height, cam.aspect);
};

/**
 * Style for the video element inside an overflow-hidden box: sized by the fitting side (height for a wide
 * recording in a narrow box), anchored at the box centre, then shifted so the view's centre lands there.
 * Percentages in `transform` are of the element itself, which is what makes this work for any box size.
 */
export type CameraStyle = {
  position: "absolute"; left: string | number; top: string | number; aspectRatio: string; transform: string;
  width?: string; height?: string;
};
export const cameraStyle = (v: View, cam: Camera): CameraStyle => {
  const S = cam.width / cam.height;
  return {
    position: "absolute", left: "50%", top: "50%", aspectRatio: `${S}`,
    ...(S > cam.aspect ? { height: `${v.zoom * 100}%` } : { width: `${v.zoom * 100}%` }),
    transform: `translate(${-v.x * 100}%, ${-v.y * 100}%)`,
  };
};

/**
 * Like `cameraStyle`, but in pixels for a view box that isn't the element's container: the box is `box.w` x `box.h`
 * with its top-left at the container's top-left, and the recording is drawn at the scale that fits it while
 * continuing past the box's edges. This is how a screen recording behind the speaker keeps going down the whole
 * frame at the same scale as the strip above their head that the camera was planned for.
 */
export const cameraStyleAt = (v: View, cam: Camera, box: { w: number; h: number }): CameraStyle => {
  const S = cam.width / cam.height;
  const h = S > cam.aspect ? v.zoom * box.h : (v.zoom * box.w) / S;
  const w = h * S;
  return {
    position: "absolute", left: box.w / 2, top: box.h / 2,
    aspectRatio: `${S}`, width: `${w}px`, height: `${h}px`,
    transform: `translate(${-v.x * 100}%, ${-v.y * 100}%)`,
  };
};
