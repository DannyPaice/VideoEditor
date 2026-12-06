// Pure geometry for the cover image, so the profile-grid safe area can be tested.

export type CoverStyle = {
  bottom: number; // px from the bottom of the 1920 frame to the bottom of the title card
  maxWidth: number; // widest the title card may be, px
  sizes: [number, number, number]; // title font size for short, medium and long headlines
  tilt: number; // card rotation, degrees
  scrim: number; // 0-1 darkness of the gradient behind the card
  kinetic?: boolean; // the title is set like the format's kinetic titles instead of on a card
  centred?: boolean; // the whole frame is darkened by `scrim` and the title sits in the middle
  textColor?: string; // one colour for the whole kinetic title, instead of white with red or gold accents
  portrait?: boolean; // the cover is 9:16 even when the video isn't
  focusX?: number; // 0-1: where the speaker is across a wide frame, kept centred when cropping it to 9:16
};

export const COVER_FRAME = { width: 1080, height: 1920 };
// The profile grid shows only the centred 3:4 area.
export const GRID_SAFE = { top: 240, bottom: 1680 };

export const DEFAULT_COVER: CoverStyle = { bottom: 400, maxWidth: 940, sizes: [136, 116, 96], tilt: -2.5, scrim: 0.55 };

const CARD_PADDING_X = 88;
const CHAR_WIDTH = 0.64; // average glyph width of the bold display faces, as a share of the font size

/** Smaller type for longer headlines, and never so big that the longest word overflows the card. */
export const coverFontSize = (title: string, style: CoverStyle): number => {
  const plain = title.replace(/\*/g, "");
  const tier = plain.length <= 20 ? style.sizes[0] : plain.length <= 32 ? style.sizes[1] : style.sizes[2];
  const longest = Math.max(1, ...plain.split(/\s+/).map((w) => w.length));
  return Math.min(tier, Math.floor((style.maxWidth - CARD_PADDING_X) / (longest * CHAR_WIDTH)));
};
