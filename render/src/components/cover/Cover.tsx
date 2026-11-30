// The Reel's cover image: a clean frame of the speaker (no captions or overlays) with the format's title card
// over a soft gradient. Rendered as a single still; it never appears in the video.
import React from "react";
import { AbsoluteFill, OffthreadVideo, staticFile } from "remotion";
import type { EDL, Segment } from "../../edl.types";
import { themes } from "../../formats";
import type { Theme } from "../../formats/clean-bold-v1/theme";
import { TitleCard } from "../notebook/Overlays";
import { stripMarks } from "../notebook/hand";
import { coverFontSize, DEFAULT_COVER } from "./layout";

/** The source-video second that is on screen at output-timeline second `t`. */
export const sourceTime = (segments: Segment[], t: number) => {
  let out = 0;
  for (const s of segments) {
    const len = s.src_end - s.src_start;
    if (t < out + len) return s.src_start + Math.max(0, t - out);
    out += len;
  }
  return segments.length ? segments[segments.length - 1].src_end : 0;
};

const PlainTitle: React.FC<{ text: string; theme: Theme; fontSize: number }> = ({ text, theme, fontSize }) => (
  <div style={{ background: theme.hook.background, color: theme.hook.color, fontFamily: theme.font, fontWeight: 900,
    fontSize, lineHeight: 1.1, padding: "26px 44px", borderRadius: 24, textAlign: "center", textTransform: "uppercase" }}>
    {stripMarks(text)}
  </div>
);

export const Cover: React.FC<{ edl: EDL }> = ({ edl }) => {
  const theme = themes[edl.format];
  if (!theme) throw new Error(`Unknown format "${edl.format}"`);
  if (!edl.cover) return <AbsoluteFill style={{ backgroundColor: "black" }} />;
  const style = theme.cover ?? DEFAULT_COVER;
  const fontSize = coverFontSize(edl.cover.title, style);
  const from = Math.round((edl.cover.source_time ?? sourceTime(edl.segments, edl.cover.time - (edl.cold_open?.duration ?? 0))) * edl.fps);
  return (
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      <OffthreadVideo muted src={staticFile(edl.source)} trimBefore={from}
        style={{ width: "100%", height: "100%", objectFit: "cover" }} />
      <AbsoluteFill style={{
        background: `linear-gradient(to bottom, rgba(0,0,0,0) 50%, rgba(0,0,0,${style.scrim}) 74%, rgba(0,0,0,${style.scrim * 0.6}) 100%)`,
      }} />
      <AbsoluteFill style={{ top: "auto", bottom: edl.cover.card_bottom ?? style.bottom, height: "auto", alignItems: "center" }}>
        <div style={{ maxWidth: style.maxWidth, whiteSpace: "pre-line" }}>
          {theme.notebook ? (
            // A late frame, so the marker swipe is fully drawn.
            <TitleCard text={edl.cover.title} theme={theme} fontSize={fontSize} tilt={style.tilt} frame={999} fps={edl.fps} />
          ) : (
            <PlainTitle text={edl.cover.title} theme={theme} fontSize={fontSize} />
          )}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
