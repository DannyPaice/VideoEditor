import { describe, expect, it } from "vitest";
import type { Camera } from "../edl.types";
import {
  cameraAt, cameraStyle, chunkWords, clampView, cutoutRanges, currentWord, driftScale, isBehind, segmentFrames,
  windowSize,
} from "./motion";

const words = (text: string) => text.split(" ").map((t, i) => ({ text: t, start: i * 0.3, end: i * 0.3 + 0.25 }));
const texts = (chunks: { text: string }[][]) => chunks.map((c) => c.map((w) => w.text).join(" "));

describe("captions", () => {
  it("keeps one-word captions as they were", () => {
    expect(texts(chunkWords(words("save this prompt"), 1))).toEqual(["save", "this", "prompt"]);
  });
  it("groups up to three words, breaking at punctuation and before long lines", () => {
    expect(texts(chunkWords(words("Save this for your next prompt, and follow"), 3, 16)))
      .toEqual(["Save this for", "your next prompt,", "and follow"]);
    expect(texts(chunkWords(words("internships this summer"), 3, 16))).toEqual(["internships this", "summer"]);
    expect(texts(chunkWords(words("extraordinarily"), 3, 8))).toEqual(["extraordinarily"]); // never an empty chunk
  });
  it("highlights the latest word that has started", () => {
    const [chunk] = chunkWords(words("one two three"), 3);
    expect([-0.1, 0, 0.28, 0.31, 0.9].map((t) => currentWord(chunk, t))).toEqual([-1, 0, 0, 1, 2]);
  });
});

describe("speaker motion", () => {
  const segments = [{ src_start: 0, src_end: 4 }, { src_start: 5, src_end: 6 }];
  const ranges = segmentFrames(segments, 30);
  const drift = { minSeconds: 2.5, amount: 0.04 };
  it("starts the speech after the cold open", () => {
    expect(segmentFrames(segments, 30, 1.2).map((r) => [r.from, r.to])).toEqual([[36, 156], [156, 186]]);
    expect(ranges.map((r) => r.from)).toEqual([0, 120]);
  });
  it("pushes in over a long take and resets on the cut", () => {
    expect(driftScale(0, 30, ranges, [], drift)).toBe(1);
    expect(driftScale(119, 30, ranges, [], drift)).toBeCloseTo(1.04);
    expect(driftScale(120, 30, ranges, [], drift)).toBe(1); // next section is too short
  });
  it("stays still when the section has a punch-in, or the format has no drift", () => {
    expect(driftScale(60, 30, ranges, [{ start: 1, end: 2, scale: 1.1 }], drift)).toBe(1);
    expect(driftScale(60, 30, ranges, [])).toBe(1);
  });
});

describe("screen-recording camera", () => {
  // A 3024x1964 recording (S = 1.54) in a 9:16 box (B = 0.5625): the box shows a narrow slice of the width.
  const S = 3024 / 1964, B = 9 / 16;
  const cam = (keys: { t: number; x: number; y: number; zoom?: number }[], aspect = B) =>
    ({ width: 3024, height: 1964, aspect, keys }) as Camera;

  it("sizes the visible window from the two aspect ratios", () => {
    const w = windowSize(S, B, 1);
    expect(w.w).toBeCloseTo(0.3653, 3); // 0.5625 / 1.5397: a 9:16 slice of a wide screen
    expect(w.h).toBe(1);
    expect(windowSize(S, B, 2).h).toBeCloseTo(0.5, 6); // twice as close sees half the height
    expect(windowSize(1.0, 1.75, 1)).toEqual({ w: 1, h: 1 / 1.75 }); // a square recording in a wide box crops its height
  });

  it("keeps the window inside the recording", () => {
    expect(clampView({ x: 0, y: 0.9, zoom: 1 }, S, B)).toEqual({ x: windowSize(S, B, 1).w / 2, y: 0.5, zoom: 1 });
    const z = clampView({ x: 1, y: 0, zoom: 2 }, S, B);
    expect(z.x).toBeCloseTo(1 - windowSize(S, B, 2).w / 2, 6);
    expect(z.y).toBeCloseTo(0.25, 6);
    expect(clampView({ x: 0.2, y: 0.2, zoom: 1 }, 1.0, 1.0)).toEqual({ x: 0.5, y: 0.5, zoom: 1 }); // nothing to pan
  });

  it("interpolates between keys and holds at both ends", () => {
    const c = cam([{ t: 1, x: 0.3, y: 0.5 }, { t: 3, x: 0.7, y: 0.5, zoom: 1.4 }]);
    expect(cameraAt(c, 0)).toEqual(cameraAt(c, 1));
    expect(cameraAt(c, 99)).toEqual(cameraAt(c, 3));
    const mid = cameraAt(c, 2);
    expect(mid.x).toBeCloseTo(0.5, 6);
    expect(mid.zoom).toBeCloseTo(1.2, 6);
  });

  it("puts the view's centre at the box centre", () => {
    const style = cameraStyle({ x: 0.25, y: 0.6, zoom: 1.5 }, cam([{ t: 0, x: 0.5, y: 0.5 }]));
    expect(style.height).toBe("150%"); // wide recording in a tall box: fit by height
    expect(style.transform).toBe("translate(-25%, -60%)");
    const tall = cameraStyle({ x: 0.5, y: 0.5, zoom: 2 }, { width: 1000, height: 2000, aspect: 1.75, keys: [{ t: 0, x: 0.5, y: 0.5 }] });
    expect(tall.width).toBe("200%"); // tall recording in a wide box: fit by width
  });
});

describe("cut-out ranges", () => {
  // Two segments of 4 s and 1 s taken from 0-4 and 5-6 of the source, at 30 fps: output frames 0-120 and 120-150.
  const ranges = segmentFrames([{ src_start: 0, src_end: 4 }, { src_start: 5, src_end: 6 }], 30);

  it("plays the cut-out from the matching source frame", () => {
    expect(cutoutRanges(ranges, [{ start: 1, end: 2 }], 30)).toEqual([{ from: 30, to: 60, trimBefore: 30 }]);
  });
  it("splits a clip that spans a cut, and jumps the source across the gap", () => {
    // 3.5-4.5 s: 0.5 s of the first segment (source 3.5-4) and 0.5 s of the second (source 5-5.5)
    expect(cutoutRanges(ranges, [{ start: 3.5, end: 4.5 }], 30))
      .toEqual([{ from: 105, to: 120, trimBefore: 105 }, { from: 120, to: 135, trimBefore: 150 }]);
  });
  it("starts after the cold open when the speech does", () => {
    const later = segmentFrames([{ src_start: 2, src_end: 6 }], 30, 1.2); // speech starts at output 1.2 s
    expect(cutoutRanges(later, [{ start: 2.2, end: 3.2 }], 30)).toEqual([{ from: 66, to: 96, trimBefore: 90 }]);
  });
  it("is empty without clips, outside the speech, and sorted by time", () => {
    expect(cutoutRanges(ranges, [], 30)).toEqual([]);
    expect(cutoutRanges(ranges, [{ start: 20, end: 21 }], 30)).toEqual([]);
    const two = cutoutRanges(ranges, [{ start: 3, end: 3.5 }, { start: 1, end: 1.5 }], 30);
    expect(two.map((r) => r.from)).toEqual([30, 90]);
  });
  it("knows when a behind clip is on screen", () => {
    const clips = [{ start: 2, end: 4 }];
    expect([1.99, 2, 3.99, 4].map((t) => isBehind(clips, t))).toEqual([false, true, true, false]);
  });
});
