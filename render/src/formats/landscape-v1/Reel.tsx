import React from "react";
import { AbsoluteFill } from "remotion";
import type { EDL } from "../../edl.types";
import { ColdOpenLayer } from "../../components/ColdOpen";
import { Captions } from "../../components/Captions";
import { CutoutLayer } from "../../components/Cutout";
import { AudioLayer, BRollLayer } from "../../components/Overlays";
import { NotebookHook, NotebookPopUpLayer } from "../../components/notebook/Overlays";
import { Speaker } from "../../components/Speaker";
import { GraphicsLayer } from "../../graphics/GraphicsLayer";
import { theme } from "./theme";

// The notebook-v3 look laid out for a 16:9 landscape frame.
// Layer order (bottom to top): speaker, b-roll, cut-out (behind b-roll only), graphics, captions, pop-ups, hook. No progress bar.
export const LandscapeV1: React.FC<{ edl: EDL }> = ({ edl }) => (
  <AbsoluteFill style={{ backgroundColor: "black" }}>
    <Speaker speechFrom={edl.cold_open?.duration ?? 0} src={edl.source} segments={edl.segments} fps={edl.fps} zooms={edl.zooms ?? []} faceY={theme.layout.faceY} drift={theme.motion.drift} />
    <ColdOpenLayer cold={edl.cold_open} />
    <BRollLayer items={edl.broll ?? []} theme={theme} />
    <CutoutLayer edl={edl} theme={theme} />
    <GraphicsLayer items={edl.graphics ?? []} theme={theme} />
    <Captions words={edl.words} theme={theme} broll={edl.broll ?? []} />
    <NotebookPopUpLayer items={edl.popups ?? []} theme={theme} />
    <NotebookHook lead={edl.cold_open?.duration ?? 0} text={edl.hook ?? ""} theme={theme} />
    <AudioLayer sfx={edl.sfx ?? []} music={edl.music} />
  </AbsoluteFill>
);
