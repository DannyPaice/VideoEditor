// A silent clip before the first word, usually the result the video promises. Landscape media is shown whole
// in a card over a blurred copy of itself, because filling a 9:16 frame would crop most of it away.
import React from "react";
import { AbsoluteFill, Img, interpolate, OffthreadVideo, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import type { ColdOpen } from "../edl.types";
import { isStill } from "./Overlays";

const Clip: React.FC<{ cold: ColdOpen; length: number }> = ({ cold, length }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const src = staticFile(`library/${cold.asset}`);
  const media = (style: React.CSSProperties) =>
    isStill(cold.asset) ? <Img src={src} style={style} />
      : <OffthreadVideo muted src={src} trimBefore={Math.round((cold.start_from ?? 0) * fps)} style={style} />;
  const push = interpolate(frame, [0, Math.max(1, length)], [1, 1.05], { extrapolateRight: "clamp" });
  const fill: React.CSSProperties = { width: "100%", height: "100%", objectFit: "cover" };
  return (
    <AbsoluteFill style={{ backgroundColor: "black", overflow: "hidden" }}>
      {cold.fit === "card" ? (
        <>
          <AbsoluteFill style={{ filter: "blur(36px) brightness(0.45)", transform: "scale(1.15)" }}>{media(fill)}</AbsoluteFill>
          <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", padding: 36 }}>
            <div style={{ width: "100%", transform: `scale(${push})`, borderRadius: 32, overflow: "hidden",
              boxShadow: "0 30px 80px rgba(0,0,0,.6)" }}>
              {media({ width: "100%", display: "block" })}
            </div>
          </AbsoluteFill>
        </>
      ) : (
        <AbsoluteFill style={{ transform: `scale(${push})` }}>{media(fill)}</AbsoluteFill>
      )}
    </AbsoluteFill>
  );
};

export const ColdOpenLayer: React.FC<{ cold?: ColdOpen | null }> = ({ cold }) => {
  const { fps } = useVideoConfig();
  if (!cold) return null;
  const length = Math.round(cold.duration * fps);
  return (
    <Sequence durationInFrames={length}>
      <Clip cold={cold} length={length} />
    </Sequence>
  );
};
