// Optional style blocks that only some formats define. Shared components fall back to the old look
// when a block is absent, so formats without it keep rendering exactly as before.

/** Hand-drawn, playful look used by notebook-* formats (title cards, stickers, chips, toggles, phone, statements). */
export type NotebookStyle = {
  display: string; // font family for card, statement and panel text
  weight: number; // its weight
  accentFont: string; // *marked* words in titles and statements switch to this font
  accentStyle: "normal" | "italic";
  accentWeight: number;
  mono: string; // monospace font family for technical chip labels
  paper: string; // off-white card colour
  ink: string; // dark text colour
  accents: string[]; // emphasis colours, used in turn (yellow, red)
  panel: string; // dark panel / chip colour
  panelLine: string; // dividers inside panels
  toggleOn: string;
  toggleOff: string;
  radius: number;
  shadow: string; // CSS box-shadow for cards
  dim: number; // 0-1 darkening of the footage behind panels and statements
  // Smaller chips used when there are more than 3 rows (px). `padY` is a multiple of the font size.
  compactChips?: { top: number; title: number; titleGap: number; font: number; arrow: number; arrowGap: number; padY: number; arrowShadow: string };
};

/** A code card as tall as its text, with no line numbers, so the text can be as large as will fit. */
export type CodeCardStyle = {
  side: number; // px from the frame's edges
  padding: number; // px inside the card
  maxFont: number;
  titleSize: number;
  headings: boolean; // markdown "# Label" lines are shown as coloured section labels, without the "#"
};

/** Which part of a graphic is being talked about. Everything lights up again `releaseSeconds` after the last step. */
export type FocusStyle = {
  dim: number; // opacity of code lines out of focus
  rowDim: number; // opacity of chip rows out of focus
  lift: number; // how much bigger the chip row in focus is
  releaseSeconds: number;
};
