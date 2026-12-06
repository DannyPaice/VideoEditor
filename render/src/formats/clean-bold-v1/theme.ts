// The "clean-bold" look. Every visual constant for the format lives here so a style refresh
// is a new format folder, not edits scattered across components.
import { loadFont } from "@remotion/google-fonts/Montserrat";

import { loadFont as loadMono } from "@remotion/google-fonts/JetBrainsMono";

import type { CodeCardStyle, FocusStyle, NotebookStyle } from "../extras";
import type { CoverStyle } from "../../components/cover/layout";
import type { Drift } from "../../components/motion";

const { fontFamily } = loadFont("normal", { weights: ["800", "900"], subsets: ["latin"] });
const { fontFamily: monoFamily } = loadMono("normal", { weights: ["500", "700"], subsets: ["latin"] });

export const theme = {
  font: fontFamily,
  motion: {
    transitions: true, // spring/fade entrances and exits on captions, b-roll, pop-ups, hook and graphic cards
  },
  layout: {
    topCard: 0.5, // fraction of the frame height used by graphic cards and split-mode b-roll
    faceY: 0.5, // vertical zoom anchor (fraction of height) for deliberate punch-ins on the speaker
    // Flow-diagram geometry in the card's 1000-wide viewBox. viewH should match the card's aspect.
    flow: { viewH: 700, nodeW: 240, nodeH: 96, maxFont: 38, wrapLabels: false },
  },
  captions: {
    top: 0.66, // fraction of height; clear of the Reels UI at the bottom
    fontSize: 78,
    weight: 900,
    color: "#FFFFFF",
    activeColor: "#FFE14D",
    emphasisColor: "#4DFF88",
    stroke: 10,
    maxWords: 3,
    uppercase: true,
  },
  hook: {
    seconds: 3,
    fontSize: 64,
    background: "#FFE14D",
    color: "#0B0B0B",
  },
  popup: {
    fontSize: 88,
    background: "#0B0B0B",
    color: "#FFFFFF",
    accent: "#FFE14D",
    radius: 28,
  },
  broll: {
    splitRadius: 36,
    splitMargin: 48,
  },
  progressBar: { height: 10, color: "#FFE14D" },
  graphics: {
    cardBg: "#101418",
    title: "#FFFFFF",
    node: "#1F2933",
    nodeStroke: "#3E4C59",
    nodeText: "#FFFFFF",
    active: "#FFE14D", // currently being visited / compared
    activeText: "#0B0B0B",
    done: "#4DFF88", // found / sorted / highlighted
    edge: "#52606D",
    pointer: "#7CC4FA",
    blocked: "#FF6B6B", // something that can't move (stack: the car that's stuck)
    mono: monoFamily,
    kinds: { client: "#7CC4FA", server: "#FFE14D", db: "#4DFF88", queue: "#F7A1C4", plain: "#CBD2D9" },
  },
};

// Formats may add optional extras on top of the clean-bold shape (absent = the original look).
export type CaptionShot = { scale: number; top: number };

export type Theme = typeof theme & {
  motion: typeof theme.motion & { drift?: Drift }; // slow push-in on long takes
  layout: typeof theme.layout & {
    // Top cards (graphics, split b-roll) sit between these fractions of the frame height instead of using topCard,
    // keeping them clear of the app's top bar and above the face.
    safeTop?: number;
    cardBottom?: number;
    // "behind" b-roll: the speaker is cut out and drawn in front of it at this scale (1 = full size), sitting on
    // the bottom edge. Formats without it draw "behind" clips as plain full b-roll.
    behind?: { scale: number };
  };
  codeCard?: CodeCardStyle; // code graphics size their card to the text, so the text can be larger
  focus?: FocusStyle; // graphics pick out whatever is being talked about
  // cut: b-roll appears and disappears instantly. pan: when one b-roll clip is followed by another (gap of at most
  // maxGap seconds), the next one pans in from the right while the first leaves to the left, over `seconds`.
  broll: typeof theme.broll & { cut?: boolean; pan?: { seconds: number; maxGap: number } };
  captions: typeof theme.captions & {
    behindTop?: number; // caption position (fraction of height) while a "behind" clip is on, clear of the smaller speaker
    shadow?: string; // CSS text-shadow; used instead of the outline when stroke is 0
    emphasisColors?: string[]; // emphasised words cycle through these instead of emphasisColor
    playful?: boolean; // chunks tilt slightly and emphasised words wiggle
    still?: boolean; // no caption animation at all (no pop-in, no emphasis scale), even with transitions on
    emphasisFont?: string; // emphasised words switch to this font (e.g. a dramatic italic serif)
    emphasisStyle?: "normal" | "italic";
    emphasisWeight?: number;
    emphasisScale?: number; // emphasised words are this much bigger (1 = same size)
    maxChars?: number; // longest caption chunk
    highlightCurrent?: boolean; // the word being said is shown in activeColor
    // Size and position change with the shot: smaller and lower over full-frame b-roll (like film subtitles),
    // bigger during a punch-in. Formats without it keep one size.
    byShot?: { broll: CaptionShot; zoom: CaptionShot };
  };
  notebook?: NotebookStyle;
  cover?: CoverStyle; // formats without it use DEFAULT_COVER
};
