// notebook-v2: notebook-v1 with b-roll that cuts in and out instantly, and compact chips so four rows can flow
// top to bottom above the face.
// Playful overlays on a clean type system. Bold Inter everywhere; captions are plain white, one word at a time,
// soft shadow, no outline and no animation. Emphasised words stay white but switch to a dramatic Libre Bodoni
// italic, a little larger. Paper title cards with marker highlights, chips, toggles, stickers and phones pop in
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
  },
  layout: {
    topCard: 0.34, // split b-roll and catalog graphic cards stay above the face
    faceY: 0.45,
    flow: { viewH: 480, nodeW: 280, nodeH: 150, maxFont: 50, wrapLabels: true },
  },
  captions: {
    top: 0.68,
    fontSize: 80,
    weight: 800,
    color: "#FFFFFF",
    activeColor: "#FFFFFF", // no karaoke colouring
    emphasisColor: "#FFFFFF", // emphasis is a font change, not a colour change
    stroke: 0,
    shadow: "0 4px 0 rgba(0,0,0,.35), 0 8px 22px rgba(0,0,0,.6)",
    maxWords: 1,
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
