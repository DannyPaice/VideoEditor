// landscape-v1: notebook-v3's look for a 16:9 (1920x1080) frame, for a cinematic feel. Same fonts, colours and
// motion; positions and sizes are retuned because the frame is short and wide. Captions sit in the lower third,
// cards in a short band at the top, and b-roll always fills the frame (the planner forces it).
import { theme as v3 } from "../notebook-v3/theme";
import type { Theme } from "../clean-bold-v1/theme";

export const theme: Theme = {
  ...v3,
  layout: { ...v3.layout, topCard: 0.08, safeTop: 0.06, cardBottom: 0.42, faceY: 0.4 },
  captions: { ...v3.captions, top: 0.78, behindTop: 0.87, fontSize: 64, maxChars: 22 },
  hook: { ...v3.hook, fontSize: 60 },
  popup: { ...v3.popup, fontSize: 52 },
  codeCard: { side: 420, padding: 24, maxFont: 46, titleSize: 42, headings: true }, // a centred card, not a full-width band over the head
  cover: { bottom: 110, maxWidth: 1300, sizes: [120, 104, 88], tilt: -2, scrim: 0.5 },
};
