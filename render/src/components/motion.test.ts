import { describe, expect, it } from "vitest";
import type { Camera } from "../edl.types";
import { cameraAt, captionTopAt, cameraStyle, cameraStyleAt, chunkWords, clampView, currentWord, driftScale, panPlan, panProgress, segmentFrames, windowSize } from "./motion";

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

  it("draws the recording at the strip's scale and lets it run on past the strip", () => {
    // 1080 wide frame, a strip 845 px tall (aspect 1.2784), a wide recording, zoom 1.5, view centred on the recording
    const c = cam([{ t: 0, x: 0.5, y: 0.5 }], 1080 / 845);
    const style = cameraStyleAt({ x: 0.5, y: 0.5, zoom: 1.5 }, c, { w: 1080, h: 845 });
    expect(style.height).toBe(`${1.5 * 845}px`); // the recording is 1.5 strips tall at this zoom ...
    expect(style.left).toBe(540); // ... anchored at the strip's centre, not the frame's
    expect(style.top).toBe(422.5);
    expect(style.transform).toBe("translate(-50%, -50%)");
    // so the part of the recording below the strip is drawn at the same size as the part inside it
    const full = cameraStyle({ x: 0.5, y: 0.5, zoom: 1.5 }, c);
    expect(parseFloat(style.width!) / 1080).toBeCloseTo(parseFloat(full.height!) / 100 * 845 * (3024 / 1964) / 1080, 6);
  });
});


describe("pan between back-to-back b-roll", () => {
  const pan = { seconds: 0.7, maxGap: 0.5 }; // 21 frames at 30 fps
  const none = { panIn: false, outFrom: -1, extra: 0 };
  const clips = (...c: [number, number, string?][]) => c.map(([start, end, mode]) => ({ start, end, mode: mode ?? "full" }));

  it("does nothing without a pan setting (older formats)", () => {
    expect(panPlan(clips([1, 3], [3, 5]), 30, undefined)).toEqual([none, none]);
  });
  it("pans from a full-screen clip straight into the next one", () => {
    const [a, b] = panPlan(clips([1, 3], [3, 5]), 30, pan);
    expect(a).toEqual({ panIn: false, outFrom: 60, extra: 21 }); // leaves when the next one starts, 21 frames later
    expect(b.panIn).toBe(true);
  });
  it("keeps the first clip up through a short gap, so the speaker never shows between them", () => {
    const [a, b] = panPlan(clips([1, 3], [3.3, 5]), 30, pan);
    expect(a).toEqual({ panIn: false, outFrom: 69, extra: 9 + 21 });
    expect(b.panIn).toBe(true);
  });
  it("never pans when the speaker is in frame: a split or behind clip on either side is a plain cut", () => {
    for (const mode of ["split", "behind"]) {
      expect(panPlan(clips([1, 3, mode], [3, 5]), 30, pan)).toEqual([none, none]);
      expect(panPlan(clips([1, 3], [3, 5, mode]), 30, pan)).toEqual([none, none]);
      expect(panPlan(clips([1, 3, mode], [3, 5, mode]), 30, pan)).toEqual([none, none]);
    }
  });
  it("leaves a longer gap and a lone clip alone", () => {
    expect(panPlan(clips([1, 3], [4, 5]), 30, pan)).toEqual([none, none]); // a 1 s gap is a real cut back to the speaker
    expect(panPlan(clips([1, 3]), 30, pan)).toEqual([none]);
  });
  it("chains three clips, whatever order they are listed in, and skips the one a split card breaks", () => {
    const [a, b, c] = panPlan(clips([5, 7], [1, 3], [3, 5]), 30, pan);
    expect(b.outFrom).toBe(60); expect(c.panIn && c.outFrom === 60).toBe(true); expect(a.panIn).toBe(true);
    const [x, y, z] = panPlan(clips([1, 3], [3, 5, "split"], [5, 7]), 30, pan);
    expect([x, y, z]).toEqual([none, none, none]);
  });
  it("speeds up slowly, is quickest in the middle and slows to a stop, never faster than about 2.2 widths a second", () => {
    const frames = 21;
    const p = Array.from({ length: frames + 1 }, (_, f) => panProgress(f, 0, frames));
    expect(p[0]).toBe(0); expect(p[frames]).toBe(1); expect(panProgress(-5, 0, frames)).toBe(0); expect(panProgress(99, 0, frames)).toBe(1);
    const steps = p.slice(1).map((v, i) => v - p[i]);
    expect(steps.every((d) => d > 0)).toBe(true); // never stalls or reverses mid-way
    const fastest = steps.indexOf(Math.max(...steps));
    expect(fastest).toBeGreaterThanOrEqual(frames / 2 - 2); expect(fastest).toBeLessThanOrEqual(frames / 2 + 1);
    expect(steps[0]).toBeLessThan(steps[fastest] / 5); // a slow start ...
    expect(steps[frames - 1]).toBeLessThan(steps[fastest] / 5); // ... and a soft landing
    expect(Math.max(...steps) * 30).toBeLessThan(2.2);
  });
});

describe("caption moves", () => {
  const moves = [{ start: 36.2, end: 37.7, top: 0.775 }, { start: 42, end: 45.7, top: 0.84 }];
  it("uses the usual place unless a window covers the caption's first word", () => {
    expect([0, 36.19, 37.7, 40, 45.7].map((t) => captionTopAt(moves, t, 0.66))).toEqual([0.66, 0.66, 0.66, 0.66, 0.66]);
    expect([36.2, 37.0, 37.69, 42, 44.9].map((t) => captionTopAt(moves, t, 0.66))).toEqual([0.775, 0.775, 0.775, 0.84, 0.84]);
  });
  it("changes nothing when there are no moves (every other format)", () => {
    expect(captionTopAt([], 40, 0.66)).toBe(0.66);
  });
});
