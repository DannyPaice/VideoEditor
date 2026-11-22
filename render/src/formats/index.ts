import type React from "react";
import type { EDL } from "../edl.types";
import { CleanBoldV1 } from "./clean-bold-v1/Reel";
import { theme as cleanBoldV1Theme, type Theme } from "./clean-bold-v1/theme";
import { CleanBoldV2 } from "./clean-bold-v2/Reel";
import { theme as cleanBoldV2Theme } from "./clean-bold-v2/theme";

// Register new formats here. Never edit an existing format's look in place; copy it to a new
// versioned folder so previously planned EDLs keep rendering identically.
export const formats: Record<string, React.FC<{ edl: EDL }>> = {
  "clean-bold-v1": CleanBoldV1,
  "clean-bold-v2": CleanBoldV2,
};

// Each format's theme, so previews outside a Reel (graphic stills) can match the active format.
export const themes: Record<string, Theme> = {
  "clean-bold-v1": cleanBoldV1Theme,
  "clean-bold-v2": cleanBoldV2Theme,
};
