import { describe, expect, it } from "vitest";
import { chunkWords, currentWord, driftScale, segmentFrames } from "./motion";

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
