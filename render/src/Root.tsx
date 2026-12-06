import React from "react";
import { AbsoluteFill, Composition } from "remotion";
import { Cover } from "./components/cover/Cover";
import { COVER_FRAME } from "./components/cover/layout";
import type { CustomSpec, EDL } from "./edl.types";
import { formats, themes } from "./formats";
import { generated } from "./generated";
import { FormatTheme, theme as defaultTheme } from "./graphics/primitives";

const Reel: React.FC<{ edl: EDL }> = ({ edl }) => {
  const Format = formats[edl.format];
  if (!Format) throw new Error(`Unknown format "${edl.format}". Registered: ${Object.keys(formats).join(", ")}`);
  return <Format edl={edl} />;
};

// Placeholder used only when Studio opens without --props.
const empty: EDL = {
  video_id: "empty", source: "", format: "clean-bold-v1", fps: 30, width: 1080, height: 1920,
  duration: 1, segments: [], words: [],
};

type PreviewProps = { component: string; spec: CustomSpec; start: number; end: number; fps: number; format?: string };

// The graphics agent's test bench: one generated graphic over a stand-in for the speaker, in the
// active format's card geometry.
const GeneratedPreview: React.FC<PreviewProps> = ({ component, spec, start, end, fps, format }) => {
  const C = generated[component];
  const fmt = themes[format ?? ""] ?? defaultTheme;
  return (
    <AbsoluteFill style={{ background: "linear-gradient(#3a3f47, #23272e)" }}>
      <AbsoluteFill style={{ top: `${(fmt.layout.topCard + 0.05) * 100}%`, alignItems: "center", color: "#8a929c",
        fontSize: 48, fontFamily: "sans-serif" }}>
        (speaker visible here)
      </AbsoluteFill>
      <FormatTheme.Provider value={fmt}>
        {C ? <C spec={spec} offset={start} len={Math.round((end - start) * fps)} /> : (
          <AbsoluteFill style={{ color: "red", fontSize: 60, padding: 60 }}>Component "{component}" not registered</AbsoluteFill>
        )}
      </FormatTheme.Provider>
    </AbsoluteFill>
  );
};

export const Root: React.FC = () => (
  <>
  <Composition
    id="GeneratedPreview"
    component={GeneratedPreview}
    defaultProps={{ component: "", spec: { template: "custom", component: "", beats: [] }, start: 0, end: 1, fps: 30 } as PreviewProps}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={30}
    calculateMetadata={({ props }) => ({
      durationInFrames: Math.max(1, Math.round((props.end - props.start) * props.fps)), fps: props.fps,
    })}
  />
  <Composition
    id="Cover"
    component={Cover}
    defaultProps={{ edl: empty }}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={1}
    calculateMetadata={({ props }) => ({
      ...(themes[props.edl.format]?.cover?.portrait ? COVER_FRAME : { width: props.edl.width, height: props.edl.height }),
      fps: props.edl.fps,
    })}
  />
  <Composition
    id="Reel"
    component={Reel}
    defaultProps={{ edl: empty }}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={30}
    // Size and length come from the EDL; `reel render` passes the whole EDL as props.
    calculateMetadata={({ props }) => {
      const edl = (props as unknown as { edl?: EDL }).edl ?? (props as unknown as EDL);
      return {
        props: { edl },
        width: edl.width, height: edl.height, fps: edl.fps,
        durationInFrames: Math.max(1, Math.round(edl.duration * edl.fps)),
      };
    }}
  />
  </>
);
