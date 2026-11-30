// Pure timing logic for captions and speaker motion (motion.test.ts).
import type { EDL, Segment, Word } from "../edl.types";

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
