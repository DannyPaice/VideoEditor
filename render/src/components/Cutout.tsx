import React from "react";
import { AbsoluteFill, OffthreadVideo, Sequence, staticFile, useVideoConfig } from "remotion";
import type { EDL } from "../edl.types";
import type { Theme } from "../formats/clean-bold-v1/theme";

/**
 * The speaker with their background removed, drawn over "behind" b-roll: smaller and sitting low in the frame, so
 * the b-roll fills the screen behind them. Renders nothing unless a clip uses mode "behind" and the format sets
 * `layout.behind`, so EDLs planned before this existed look exactly as they did.
 *
 * The cut-out file is on the output timeline (frame n of the file is frame n of the video, transparent where no
 * "behind" clip shows), so each clip simply plays from its own start frame. Its colours were drawn by Remotion from
 * the master, so they match the speaker. The speaker's own audio is already playing, hence muted.
 */
export const CutoutLayer: React.FC<{ edl: EDL; theme: Theme }> = ({ edl, theme }) => {
  const { fps } = useVideoConfig();
  const behind = theme.layout.behind;
  const clips = (edl.broll ?? []).filter((b) => b.mode === "behind");
  if (!behind || !edl.cutout || clips.length === 0) return null;
  return (
    <>
      {clips.map((b, i) => {
        const from = Math.round(b.start * fps), to = Math.round(b.end * fps);
        return (
          <Sequence key={i} from={from} durationInFrames={to - from}>
            <AbsoluteFill style={{ transform: `scale(${behind.scale})`, transformOrigin: "50% 100%" }}>
              <OffthreadVideo transparent muted src={staticFile(edl.cutout!)} trimBefore={from}
                style={{ width: "100%", height: "100%", objectFit: "cover" }} />
            </AbsoluteFill>
          </Sequence>
        );
      })}
    </>
  );
};
