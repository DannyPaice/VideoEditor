import React from "react";
import { AbsoluteFill } from "remotion";
import type { EDL } from "../../edl.types";
import { Captions } from "../../components/Captions";
import { AudioLayer, BRollLayer, Hook, PopUpLayer, ProgressBar } from "../../components/Overlays";
import { Speaker } from "../../components/Speaker";
import { GraphicsLayer } from "../../graphics/GraphicsLayer";
import { theme } from "./theme";

// Layer order (bottom to top): speaker, b-roll, graphics, captions, pop-ups, hook, progress bar.
export const CleanBoldV1: React.FC<{ edl: EDL }> = ({ edl }) => (
  <AbsoluteFill style={{ backgroundColor: "black" }}>
    <Speaker src={edl.source} segments={edl.segments} fps={edl.fps} />
    <BRollLayer items={edl.broll ?? []} theme={theme} />
    <GraphicsLayer items={edl.graphics ?? []} />
    <Captions words={edl.words} theme={theme} />
    <PopUpLayer items={edl.popups ?? []} theme={theme} />
    <Hook text={edl.hook ?? ""} theme={theme} />
    <ProgressBar theme={theme} />
    <AudioLayer sfx={edl.sfx ?? []} music={edl.music} />
  </AbsoluteFill>
);
