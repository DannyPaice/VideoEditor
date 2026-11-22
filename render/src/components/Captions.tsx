import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import type { Word } from "../edl.types";
import type { Theme } from "../formats/clean-bold-v1/theme";

// Group words into short on-screen chunks: break on sentence punctuation, pauses, or maxWords.
export const chunkWords = (words: Word[], maxWords: number): Word[][] => {
  const chunks: Word[][] = [];
  let cur: Word[] = [];
  words.forEach((w, i) => {
    cur.push(w);
    const next = words[i + 1];
    const pause = next ? next.start - w.end > 0.25 : true;
    if (cur.length >= maxWords || /[.!?,:;]$/.test(w.text) || pause) {
      chunks.push(cur);
      cur = [];
    }
  });
  if (cur.length) chunks.push(cur);
  return chunks;
};

export const Captions: React.FC<{ words: Word[]; theme: Theme }> = ({ words, theme }) => {
  const frame = useCurrentFrame();
  const { fps, height } = useVideoConfig();
  const t = frame / fps;
  const c = theme.captions;

  const chunks = chunkWords(words, c.maxWords);
  const idx = chunks.findIndex((ch, i) => {
    const end = chunks[i + 1]?.[0].start ?? ch[ch.length - 1].end + 0.4;
    return t >= ch[0].start && t < end;
  });
  if (idx < 0) return null;
  const chunk = chunks[idx];
  const enter = theme.motion.transitions
    ? spring({ frame: frame - Math.round(chunk[0].start * fps), fps, config: { damping: 14, stiffness: 220 } })
    : 1;

  return (
    <AbsoluteFill style={{ top: height * c.top, height: "auto", alignItems: "center" }}>
      <div
        style={{
          display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "0 22px", padding: "0 70px",
          fontFamily: theme.font, fontWeight: c.weight, fontSize: c.fontSize, lineHeight: 1.1,
          textTransform: c.uppercase ? "uppercase" : "none", transform: `scale(${0.85 + 0.15 * enter})`,
        }}
      >
        {chunk.map((w, i) => {
          const active = t >= w.start && t < w.end + 0.05;
          const color = w.emphasis ? c.emphasisColor : active ? c.activeColor : c.color;
          return (
            <span
              key={i}
              style={{
                color,
                WebkitTextStroke: `${c.stroke}px black`,
                paintOrder: "stroke fill",
                // The scale pop is a transition too; it also eats the gap next to long words.
                transform: w.emphasis && active && theme.motion.transitions ? "scale(1.12)" : undefined,
                display: "inline-block",
              }}
            >
              {w.text.replace(/[.,!?;:]+$/, "")}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
