// road-to-1k-v1: the Road to $1k series look (16:9), copied from the hand-edited pilot. Footage is dimmed with a
// vignette; captions are one or two small white words, with emphasised words in a Playfair Display italic; key lines
// are large kinetic titles that build word by word, with a serif accent in red (gold for money and numbers).
// Hard cuts, no cards, no push-in. Fonts: the pilot used Instagram's private UI font, so Inter stands in for it.
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadPlayfair } from "@remotion/google-fonts/PlayfairDisplay";

import { theme as land } from "../landscape-v1/theme";
import type { Theme } from "../clean-bold-v1/theme";

const { fontFamily: inter } = loadInter("normal", { weights: ["700", "800"], subsets: ["latin"] });
const { fontFamily: playfair } = loadPlayfair("italic", { weights: ["500"], subsets: ["latin"] });

const SHADOW = "0 2px 14px rgba(0,0,0,.45)";

export const theme: Theme = {
  ...land,
  font: inter,
  motion: { transitions: true }, // no drift: the pilot's takes are held still
  // A 9:16 cover: the darkened frame with the title in white, in the middle.
  cover: { bottom: 330, maxWidth: 940, sizes: [136, 116, 96], tilt: 0, scrim: 0.6, kinetic: true, portrait: true, focusX: 0.46,
    centred: true, textColor: "#FFFFFF" },
  captions: {
    ...land.captions,
    top: 0.67,
    fontSize: 64,
    weight: 700,
    activeColor: "#FFFFFF",
    highlightCurrent: false,
    maxWords: 2,
    maxChars: 14,
    shadow: SHADOW,
    emphasisFont: playfair,
    emphasisStyle: "italic",
    emphasisWeight: 500,
    emphasisScale: 1.35,
  },
};

export const pilot = {
  footageOpacity: 0.82, // over black, as in the pilot's project
  vignette: "radial-gradient(ellipse at center, rgba(0,0,0,0) 45%, rgba(0,0,0,.45) 100%)",
};

export const kinetic = {
  font: inter,
  accentFont: playfair,
  color: "#FFFFFF",
  red: "#E8262F",
  gold: "#EFC23F",
  shadow: SHADOW,
  hook: { size: 104, accentSize: 168 },
  title: { size: 68, accentSize: 190 },
};
