import { describe, expect, it } from "vitest";
import { COVER_FRAME, coverFontSize, DEFAULT_COVER, GRID_SAFE } from "./layout";

describe("cover layout", () => {
  it("anchors the title card inside the profile-grid crop", () => {
    expect(GRID_SAFE.bottom - GRID_SAFE.top).toBe((COVER_FRAME.width * 4) / 3);
    expect(COVER_FRAME.height - DEFAULT_COVER.bottom).toBeLessThanOrEqual(GRID_SAFE.bottom);
    expect(DEFAULT_COVER.maxWidth).toBeLessThan(COVER_FRAME.width);
  });
  it("shrinks long headlines", () => {
    const short = coverFontSize("AI edits my *Reels*", DEFAULT_COVER);
    const long = coverFontSize("How I stopped editing every single *video* myself", DEFAULT_COVER);
    expect(short).toBe(DEFAULT_COVER.sizes[0]);
    expect(long).toBe(DEFAULT_COVER.sizes[2]);
  });
  it("keeps a very long word within the card", () => {
    const word = "Internationalisation";
    expect(coverFontSize(word, DEFAULT_COVER) * word.length * 0.64).toBeLessThanOrEqual(DEFAULT_COVER.maxWidth);
  });
});
