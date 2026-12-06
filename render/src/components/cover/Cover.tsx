// The Reel's cover image: a clean frame of the speaker (no captions or overlays) with the format's title card
// over a soft gradient. Rendered as a single still; it never appears in the video.
import React from "react";
import { AbsoluteFill, OffthreadVideo, staticFile } from "remotion";
import type { EDL, Segment } from "../../edl.types";
import { themes } from "../../formats";
import type { Theme } from "../../formats/clean-bold-v1/theme";
import { kinetic } from "../../formats/road-to-1k-v1/theme";
import { kineticRows, kineticWords } from "../kinetic/logic";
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

// The kinetic title as a still: white lead-ins, then the accent in the serif italic (gold for money, else red).
const KineticStill: React.FC<{ text: string; width: number; textColor?: string }> = ({ text, width, textColor }) => (
  <div style={{ display: "flex", flexDirection: "column", alignItems: "center" }}>
    {kineticRows(kineticWords(text, [], 0, 0)).map((row, i) => {
      const accent = row[0].accent;
      const line = row.map((w) => w.text).join(" ");
      const color = textColor ?? (!accent ? kinetic.color : /[\d$]/.test(line) ? kinetic.gold : kinetic.red);
      return (
        <div key={i} style={{ fontFamily: accent ? kinetic.accentFont : kinetic.font, fontStyle: accent ? "italic" : "normal",
          fontWeight: accent ? 500 : 800, color, textShadow: kinetic.shadow, lineHeight: accent ? 1.05 : 1.2, whiteSpace: "nowrap",
          fontSize: Math.min(accent ? 250 : 92, width / (line.length * (accent ? 0.5 : 0.6))) }}>
          {line}
        </div>
      );
    })}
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
        style={{ width: "100%", height: "100%", objectFit: "cover",
          objectPosition: style.focusX === undefined ? undefined : `${style.focusX * 100}% 50%` }} />
      <AbsoluteFill style={{
        background: style.centred ? `rgba(0,0,0,${style.scrim})` : `linear-gradient(to bottom, rgba(0,0,0,0) 50%, rgba(0,0,0,${style.scrim}) 74%, rgba(0,0,0,${style.scrim * 0.6}) 100%)`,
      }} />
      <AbsoluteFill style={style.centred ? { alignItems: "center", justifyContent: "center" }
        : { top: "auto", bottom: edl.cover.card_bottom ?? style.bottom, height: "auto", alignItems: "center" }}>
        <div style={{ maxWidth: style.maxWidth, whiteSpace: "pre-line" }}>
          {style.kinetic ? (
            <KineticStill text={edl.cover.title} width={style.maxWidth} textColor={style.textColor} />
          ) : theme.notebook ? (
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
