// notebook-v3: notebook-v2 built for retention. Captions show two or three words with the one being said in yellow,
// just below the middle of the frame. Top cards start below the app's top bar; code cards size to their text so it
// is larger. Graphics pick out what is being talked about, and long takes push in slowly.
// Playful overlays on a clean type system. Bold Inter everywhere; captions have a soft shadow, no outline and no
// animation. Emphasised words switch to a dramatic Libre Bodoni italic, a little larger. Paper title cards with marker highlights, chips, toggles, stickers and phones pop in
// quickly with a small bounce and tilt. No progress bar.
// Every visual constant for the format lives here so a style refresh is a new format folder.
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadBodoni } from "@remotion/google-fonts/LibreBodoni";
import { loadFont as loadMono } from "@remotion/google-fonts/JetBrainsMono";

import type { Theme } from "../clean-bold-v1/theme";

const { fontFamily: inter } = loadInter("normal", { weights: ["700", "800"], subsets: ["latin"] });
const { fontFamily: bodoni } = loadBodoni("italic", { weights: ["600"], subsets: ["latin"] });
const { fontFamily: monoFamily } = loadMono("normal", { weights: ["500", "700"], subsets: ["latin"] });

const YELLOW = "#FFE14D";
const RED = "#FF5A4F";
const PAPER = "#FFF8EC";
const INK = "#141414";

export const theme: Theme = {
  font: inter,
  motion: {
    transitions: true, // overlays pop in (quickly); captions opt out via captions.still
    drift: { minSeconds: 2.5, amount: 0.045 },
  },
  layout: {
    topCard: 0.34, // used where safeTop doesn't apply (graphic preview backdrop)
    safeTop: 0.09,
    cardBottom: 0.385, // just above the top of the head when framed as the briefs describe
    faceY: 0.45,
    behind: { scale: 0.78 }, // speaker cut out in front of "behind" b-roll, sitting on the bottom edge
    flow: { viewH: 480, nodeW: 280, nodeH: 150, maxFont: 50, wrapLabels: true },
  },
  captions: {
    top: 0.62, // a little below the middle, just under the chin
    behindTop: 0.7, // the speaker is smaller and lower while b-roll plays behind them
    fontSize: 76,
    weight: 800,
    color: "#FFFFFF",
    activeColor: YELLOW, // the word being said
    highlightCurrent: true,
    emphasisColor: "#FFFFFF", // emphasis is a font change, not a colour change
    stroke: 0,
    shadow: "0 4px 0 rgba(0,0,0,.35), 0 8px 22px rgba(0,0,0,.6)",
    maxWords: 3,
    maxChars: 16,
    uppercase: false,
    still: true,
    emphasisFont: bodoni,
    emphasisStyle: "italic",
    emphasisWeight: 600,
    emphasisScale: 1.25,
  },
  hook: {
    seconds: 3,
    fontSize: 72,
    background: PAPER,
    color: INK,
  },
  popup: {
    fontSize: 60,
    background: PAPER,
    color: INK,
    accent: YELLOW,
    radius: 34,
  },
  broll: {
    splitRadius: 44,
    splitMargin: 44,
    cut: true, // no fade, zoom or slide
  },
  progressBar: { height: 0, color: YELLOW },
  codeCard: { side: 26, padding: 24, maxFont: 46, titleSize: 42, headings: true },
  focus: { dim: 0.58, rowDim: 0.72, lift: 0.06, releaseSeconds: 2.2 },
  cover: { bottom: 400, maxWidth: 940, sizes: [136, 116, 96], tilt: -2.5, scrim: 0.55 },
  graphics: {
    cardBg: "#1C1C1E",
    title: "#FFFFFF",
    node: "#2A2A2D",
    nodeStroke: "#444448",
    nodeText: "#FFFFFF",
    active: YELLOW,
    activeText: INK,
    done: "#5BD97A",
    edge: "#8A8A90",
    pointer: "#7CC4FA",
    blocked: RED,
    mono: monoFamily,
    kinds: { client: "#7CC4FA", server: YELLOW, db: "#5BD97A", queue: "#F7A1C4", plain: "#D8D8DC" },
  },
  notebook: {
    display: inter,
    weight: 800,
    accentFont: bodoni,
    accentStyle: "italic",
    accentWeight: 600,
    mono: monoFamily,
    paper: PAPER,
    ink: INK,
    accents: [YELLOW, RED],
    panel: "#1C1C1E",
    panelLine: "rgba(255,255,255,.08)",
    toggleOn: "#5BD97A",
    toggleOff: "#3A3A3C",
    radius: 36,
    shadow: "0 18px 50px rgba(0,0,0,.45)",
    dim: 0.38,
    compactChips: { top: 130, title: 50, titleGap: 6, font: 38, arrow: 52, arrowGap: 0, padY: 0.3, arrowShadow: "drop-shadow(0 2px 3px rgba(0,0,0,.85))" },
  },
};
