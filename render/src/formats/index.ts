import type React from "react";
import type { EDL } from "../edl.types";
import { CleanBoldV1 } from "./clean-bold-v1/Reel";

// Register new formats here. Never edit an existing format's look in place; copy it to a new
// versioned folder so previously planned EDLs keep rendering identically.
export const formats: Record<string, React.FC<{ edl: EDL }>> = {
  "clean-bold-v1": CleanBoldV1,
};
