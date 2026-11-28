import React from "react";
import { AbsoluteFill } from "remotion";
import type { EDL } from "../../edl.types";
import { Captions } from "../../components/Captions";
import { AudioLayer, BRollLayer } from "../../components/Overlays";
import { NotebookHook, NotebookPopUpLayer } from "../../components/notebook/Overlays";
import { Speaker } from "../../components/Speaker";
import { GraphicsLayer } from "../../graphics/GraphicsLayer";
import { theme } from "./theme";

// Layer order (bottom to top): speaker, b-roll, graphics, captions, pop-ups, hook. No progress bar.
export const NotebookV1: React.FC<{ edl: EDL }> = ({ edl }) => (
  <AbsoluteFill style={{ backgroundColor: "black" }}>
    <Speaker src={edl.source} segments={edl.segments} fps={edl.fps} zooms={edl.zooms ?? []} faceY={theme.layout.faceY} />
    <BRollLayer items={edl.broll ?? []} theme={theme} />
    <GraphicsLayer items={edl.graphics ?? []} theme={theme} />
    <Captions words={edl.words} theme={theme} />
    <NotebookPopUpLayer items={edl.popups ?? []} theme={theme} />
    <NotebookHook text={edl.hook ?? ""} theme={theme} />
    <AudioLayer sfx={edl.sfx ?? []} music={edl.music} />
  </AbsoluteFill>
);
