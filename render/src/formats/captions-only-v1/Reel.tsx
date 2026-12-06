import React from "react";
import { AbsoluteFill } from "remotion";
import type { EDL } from "../../edl.types";
import { Captions } from "../../components/Captions";
import { NotebookHook } from "../../components/notebook/Overlays";
import { Speaker } from "../../components/Speaker";
import { theme } from "./theme";

// Layer order (bottom to top): the footage as it is, captions, title card. Nothing else is drawn, whatever the EDL holds.
export const CaptionsOnlyV1: React.FC<{ edl: EDL }> = ({ edl }) => (
  <AbsoluteFill style={{ backgroundColor: "black" }}>
    <Speaker src={edl.source} segments={edl.segments} fps={edl.fps} faceY={theme.layout.faceY} />
    <Captions words={edl.words} theme={theme} moves={edl.caption_moves ?? []} />
    <NotebookHook text={edl.hook ?? ""} theme={theme} />
  </AbsoluteFill>
);
