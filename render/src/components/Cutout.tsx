import React from "react";
import { AbsoluteFill, OffthreadVideo, Sequence, staticFile, useVideoConfig } from "remotion";
import type { EDL } from "../edl.types";
import type { Theme } from "../formats/clean-bold-v1/theme";
import { cutoutRanges, segmentFrames } from "./motion";

/**
 * The speaker with their background removed, drawn over "behind" b-roll: smaller and sitting low in the frame, so
 * the b-roll fills the screen behind them. Renders nothing unless a clip uses mode "behind" and the format sets
 * `layout.behind`, so EDLs planned before this existed look exactly as they did.
 *
 * The cut-out is a transparent copy of the master (same timeline), so it plays from the same source frame as the
 * speaker underneath would. The speaker's own audio is already playing, hence muted.
 */
export const CutoutLayer: React.FC<{ edl: EDL; theme: Theme }> = ({ edl, theme }) => {
  const { fps } = useVideoConfig();
  const behind = theme.layout.behind;
  const clips = (edl.broll ?? []).filter((b) => b.mode === "behind");
  if (!behind || !edl.cutout || clips.length === 0) return null;
  const ranges = cutoutRanges(segmentFrames(edl.segments, edl.fps, edl.cold_open?.duration ?? 0), clips, fps);
  return (
    <>
      {ranges.map((r, i) => (
        <Sequence key={i} from={r.from} durationInFrames={r.to - r.from}>
          <AbsoluteFill style={{ transform: `scale(${behind.scale})`, transformOrigin: "50% 100%" }}>
            <OffthreadVideo transparent muted src={staticFile(edl.cutout!)} trimBefore={r.trimBefore}
              style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          </AbsoluteFill>
        </Sequence>
      ))}
    </>
  );
};
