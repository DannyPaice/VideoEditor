import React from "react";
import { AbsoluteFill, OffthreadVideo, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import type { EDL, Segment } from "../edl.types";
import { driftScale, segmentFrames, type Drift } from "./motion";

export { segmentFrames };

type Zooms = NonNullable<EDL["zooms"]>;

/** Scale of the deliberate punch-in active at output time `t` (instant in and out). */
export const zoomAt = (zooms: Zooms, t: number) => zooms.find((z) => t >= z.start && t < z.end)?.scale ?? 1;

type ClipProps = { src: string; seg: Segment; fps: number; length: number; fadeIn: boolean; fadeOut: boolean };

const Clip: React.FC<ClipProps> = ({ src, seg, fps, length, fadeIn, fadeOut }) => {
  const frame = useCurrentFrame();
  // One-frame fade at each edge of the clip stops audible clicks at cut points.
  const edge = (fadeIn && frame === 0) || (fadeOut && frame === length - 1) ? 0.4 : 1;
  return (
    <AbsoluteFill style={{ transform: `scale(${seg.zoom ?? 1})` }}>
      <OffthreadVideo
        src={staticFile(src)}
        trimBefore={Math.round(seg.src_start * fps)}
        // Not round(src_end): that can be one frame short of the sequence, which flashes black before the cut.
        trimAfter={Math.round(seg.src_start * fps) + length}
        volume={edge}
        style={{ width: "100%", height: "100%", objectFit: "cover" }}
      />
    </AbsoluteFill>
  );
};

// Two sections that run straight on in the source (split at a jump in the footage) need no click-removing fade.
const contiguous = (a?: Segment, b?: Segment) => !!a && !!b && Math.abs(a.src_end - b.src_start) < 1e-3;

type SpeakerProps = {
  src: string; segments: Segment[]; fps: number; zooms?: Zooms; faceY?: number; speechFrom?: number; drift?: Drift;
};

export const Speaker: React.FC<SpeakerProps> = ({
  src, segments, fps, zooms = [], faceY = 0.5, speechFrom = 0, drift,
}) => {
  const frame = useCurrentFrame();
  const { fps: vfps } = useVideoConfig();
  const ranges = segmentFrames(segments, fps, speechFrom);
  const scale = zoomAt(zooms, frame / vfps) * driftScale(frame, vfps, ranges, zooms, drift);
  return (
    <AbsoluteFill style={{ backgroundColor: "black", overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: `scale(${scale})`, transformOrigin: `50% ${faceY * 100}%` }}>
        {ranges.map(({ seg, from, to }, i) =>
          to > from ? (
            <Sequence key={i} from={from} durationInFrames={to - from}>
              <Clip src={src} seg={seg} fps={fps} length={to - from}
                fadeIn={!contiguous(segments[i - 1], seg)} fadeOut={!contiguous(seg, segments[i + 1])} />
            </Sequence>
          ) : null,
        )}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
