// clean-bold-v2: same colours and type as v1, but hard cuts instead of transitions, a shorter
// top card (the speaker's face sits in the upper-middle of the frame) and punch-ins anchored on the face.
// Every visual constant for the format lives here so a style refresh is a new format folder.
import { loadFont } from "@remotion/google-fonts/Montserrat";

import { loadFont as loadMono } from "@remotion/google-fonts/JetBrainsMono";

import type { Theme } from "../clean-bold-v1/theme";

const { fontFamily } = loadFont("normal", { weights: ["800", "900"], subsets: ["latin"] });
const { fontFamily: monoFamily } = loadMono("normal", { weights: ["500", "700"], subsets: ["latin"] });

export const theme: Theme = {
  font: fontFamily,
  motion: {
    transitions: false, // everything appears and disappears on a hard cut
  },
  layout: {
    topCard: 0.34, // graphic cards and split-mode b-roll stay above the speaker's face
    faceY: 0.45, // punch-ins scale around the face so it stays in place
    // The shorter card is ~2:1, so the flow viewBox is too; bigger boxes, two-line labels, phone-legible text.
    flow: { viewH: 480, nodeW: 280, nodeH: 150, maxFont: 50, wrapLabels: true },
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
