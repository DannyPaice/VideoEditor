// notebook-v4: notebook-v3 plus a sideways pan between full-screen b-roll clips that follow each other. When one
// full-screen clip is followed by another (a gap of at most 0.5 s), the next pans in from the right as the first
// leaves to the left, over 0.7 s: slow at first, quickest in the middle, easing to a stop, so text stays readable.
// Never when the talking head is in frame: split cards and everything else cut in instantly, as in notebook-v3.
import { theme as v3 } from "../notebook-v3/theme";
import type { Theme } from "../clean-bold-v1/theme";

export const theme: Theme = {
  ...v3,
  broll: { ...v3.broll, pan: { seconds: 0.7, maxGap: 0.5 } },
};
