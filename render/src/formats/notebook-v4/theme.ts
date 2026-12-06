// notebook-v4: notebook-v3 plus a sideways pan between b-roll clips that follow each other. When one b-roll clip is
// followed by another (a gap of at most 0.5 s), the next pans in from the right as the first leaves to the left,
// over 0.6 s at a steady pace so any text on them stays readable. Everything else, and anything that isn't
// clip -> clip, is exactly notebook-v3.
import { theme as v3 } from "../notebook-v3/theme";
import type { Theme } from "../clean-bold-v1/theme";

export const theme: Theme = {
  ...v3,
  broll: { ...v3.broll, pan: { seconds: 0.6, maxGap: 0.5 } },
};
