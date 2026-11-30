import type React from "react";
import type { EDL } from "../edl.types";
import { CleanBoldV1 } from "./clean-bold-v1/Reel";
import { theme as cleanBoldV1Theme, type Theme } from "./clean-bold-v1/theme";
import { CleanBoldV2 } from "./clean-bold-v2/Reel";
import { theme as cleanBoldV2Theme } from "./clean-bold-v2/theme";
import { NotebookV1 } from "./notebook-v1/Reel";
import { theme as notebookV1Theme } from "./notebook-v1/theme";
import { NotebookV2 } from "./notebook-v2/Reel";
import { theme as notebookV2Theme } from "./notebook-v2/theme";
import { NotebookV3 } from "./notebook-v3/Reel";
import { theme as notebookV3Theme } from "./notebook-v3/theme";

// Register new formats here. Never edit an existing format's look in place; copy it to a new
// versioned folder so previously planned EDLs keep rendering identically.
export const formats: Record<string, React.FC<{ edl: EDL }>> = {
  "clean-bold-v1": CleanBoldV1,
  "clean-bold-v2": CleanBoldV2,
  "notebook-v1": NotebookV1,
  "notebook-v2": NotebookV2,
  "notebook-v3": NotebookV3,
};

// Each format's theme, so previews outside a Reel (graphic stills) can match the active format.
export const themes: Record<string, Theme> = {
  "clean-bold-v1": cleanBoldV1Theme,
  "clean-bold-v2": cleanBoldV2Theme,
  "notebook-v1": notebookV1Theme,
  "notebook-v2": notebookV2Theme,
  "notebook-v3": notebookV3Theme,
};
