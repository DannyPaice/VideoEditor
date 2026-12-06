// captions-only-v1: for a video that is already edited. notebook-v3's captions and title card on the footage exactly
// as it is: no slow push-in (nothing may move the picture), no cuts, no other overlays.
import { theme as v3 } from "../notebook-v3/theme";
import type { Theme } from "../clean-bold-v1/theme";

export const theme: Theme = {
  ...v3,
  motion: { transitions: v3.motion.transitions }, // no drift
};
