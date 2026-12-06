import { describe, expect, it } from "vitest";
import { kineticRows, kineticWords } from "./logic";

const say = (text: string) => text.split(" ").map((t, i) => ({ text: t, start: i, end: i + 0.5 }));

describe("kineticWords", () => {
  it("times each word from speech, in order, and marks accents", () => {
    const w = kineticWords("I have *no idea*", say("honest I I have no idea"), 2, 10);
    expect(w.map((x) => x.at)).toEqual([2, 3, 4, 5]);
    expect(w.map((x) => x.accent)).toEqual([false, false, true, true]);
    expect(kineticRows(w).map((r) => r.map((x) => x.text).join(" "))).toEqual(["I have", "no idea"]);
  });

  it("matches money despite punctuation and keeps unsaid words with the previous one", () => {
    const w = kineticWords("Goal: *$1,000*", say("make $1,000 of"), 0, 3);
    expect(w.map((x) => [x.text, x.at])).toEqual([["Goal:", 0], ["$1,000", 1]]);
  });

  it("breaks rows on new lines", () => {
    expect(kineticRows(kineticWords("*Editing*\n*Lighting*", say("editing lighting"), 0, 3))).toHaveLength(2);
  });
});
