import React from "react";
import { AbsoluteFill, OffthreadVideo, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import type { EDL, Segment } from "../edl.types";

type Zooms = NonNullable<EDL["zooms"]>;

// Frame where each segment starts on the output timeline. Rounding the running total (not each
// length) keeps audio and captions from drifting over many cuts.
export const segmentFrames = (segments: Segment[], fps: number) => {
  let t = 0;
  return segments.map((s) => {
    const from = Math.round(t * fps);
    t += s.src_end - s.src_start;
    return { seg: s, from, to: Math.round(t * fps) };
  });
};

/** Scale of the deliberate punch-in active at output time `t` (instant in and out). */
export const zoomAt = (zooms: Zooms, t: number) => zooms.find((z) => t >= z.start && t < z.end)?.scale ?? 1;

const Clip: React.FC<{ src: string; seg: Segment; fps: number; length: number }> = ({ src, seg, fps, length }) => {
  const frame = useCurrentFrame();
  // One-frame fade at each edge of the clip stops audible clicks at cut points.
  const edge = frame === 0 || frame === length - 1 ? 0.4 : 1;
  return (
    <AbsoluteFill style={{ transform: `scale(${seg.zoom ?? 1})` }}>
      <OffthreadVideo
        src={staticFile(src)}
        trimBefore={Math.round(seg.src_start * fps)}
        trimAfter={Math.round(seg.src_end * fps)}
        volume={edge}
        style={{ width: "100%", height: "100%", objectFit: "cover" }}
      />
    </AbsoluteFill>
  );
};

export const Speaker: React.FC<{ src: string; segments: Segment[]; fps: number; zooms?: Zooms; faceY?: number }> = ({
  src, segments, fps, zooms = [], faceY = 0.5,
}) => {
  const frame = useCurrentFrame();
  const { fps: vfps } = useVideoConfig();
  const scale = zoomAt(zooms, frame / vfps);
  return (
    <AbsoluteFill style={{ backgroundColor: "black", overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: `scale(${scale})`, transformOrigin: `50% ${faceY * 100}%` }}>
        {segmentFrames(segments, fps).map(({ seg, from, to }, i) =>
          to > from ? (
            <Sequence key={i} from={from} durationInFrames={to - from}>
              <Clip src={src} seg={seg} fps={fps} length={to - from} />
            </Sequence>
          ) : null,
        )}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
