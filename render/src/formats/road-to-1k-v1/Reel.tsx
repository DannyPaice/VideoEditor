import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import type { EDL } from "../../edl.types";
import { ColdOpenLayer } from "../../components/ColdOpen";
import { Captions } from "../../components/Captions";
import { KineticTitle } from "../../components/kinetic/KineticTitle";
import { kineticWords } from "../../components/kinetic/logic";
import { AudioLayer, BRollLayer } from "../../components/Overlays";
import { NotebookPopUpLayer } from "../../components/notebook/Overlays";
import { Speaker } from "../../components/Speaker";
import { GraphicsLayer } from "../../graphics/GraphicsLayer";
import { kinetic, pilot, theme } from "./theme";

const HOOK_WINDOW = 9; // seconds of speech searched for the hook's words
const HOLD = 0.5; // a title stays this long after its last word, unless something else arrives

// Layer order (bottom to top): dimmed footage and b-roll, vignette, graphics, captions, pop-ups, kinetic titles.
// Captions step aside while a kinetic title is up, as in the pilot.
export const RoadTo1kV1: React.FC<{ edl: EDL }> = ({ edl }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const lead = edl.cold_open?.duration ?? 0;
  const popups = edl.popups ?? [];
  const arrivals = [...popups.filter((p) => p.kind !== "logo"), ...(edl.broll ?? [])].map((x) => x.start);
  const titles = popups.filter((p) => p.kind === "title").map((p) => ({
    ...p, end: Math.max(p.end, Math.min(p.end + HOLD, edl.duration, ...arrivals.filter((s) => s > p.start))),
  }));
  // The hook title is up from its first spoken word until just after its last.
  const hookWords = kineticWords(edl.hook ?? "", edl.words, lead, lead + HOOK_WINDOW);
  const said = Math.max(0, ...hookWords.map((w) => w.end));
  const hook = hookWords.length
    ? { from: hookWords[0].at, to: Math.min(said + HOLD, ...(edl.broll ?? []).map((b) => b.start).filter((s) => s >= said)) }
    : null;
  const titled = [...titles.map((p) => ({ from: p.start, to: p.end })), ...(hook ? [hook] : [])]
    .some((s) => t >= s.from && t < s.to);
  return (
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      <AbsoluteFill style={{ opacity: pilot.footageOpacity }}>
        <Speaker speechFrom={lead} src={edl.source} segments={edl.segments} fps={edl.fps} zooms={edl.zooms ?? []} faceY={theme.layout.faceY} />
        <ColdOpenLayer cold={edl.cold_open} />
        <BRollLayer items={edl.broll ?? []} theme={theme} />
      </AbsoluteFill>
      <AbsoluteFill style={{ background: pilot.vignette }} />
      <GraphicsLayer items={edl.graphics ?? []} theme={theme} />
      {titled ? null : <Captions words={edl.words} theme={theme} />}
      <NotebookPopUpLayer items={popups.filter((p) => p.kind !== "title")} theme={theme} />
      {hook ? <KineticTitle content={edl.hook ?? ""} spoken={edl.words} {...hook} position="top-left" sizes={kinetic.hook} style={kinetic} /> : null}
      {titles.map((p, i) => (
        <KineticTitle key={i} content={p.content} spoken={edl.words} from={p.start} to={p.end} position={p.position} sizes={kinetic.title} style={kinetic} />
      ))}
      <AudioLayer sfx={edl.sfx ?? []} music={edl.music} />
    </AbsoluteFill>
  );
};
