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
};
