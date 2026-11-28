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
  const enter = theme.motion.transitions && !c.still
    ? spring({ frame: frame - Math.round(chunk[0].start * fps), fps,
        config: c.playful ? { damping: 9, stiffness: 240, mass: 0.6 } : { damping: 14, stiffness: 220 } })
    : 1;
  // Emphasised words take the accent colours in turn (yellow, red, yellow...) across the whole video.
  const emphasisColor = (w: Word) => {
    if (!c.emphasisColors?.length) return c.emphasisColor;
    const n = words.slice(0, words.indexOf(w)).filter((x) => x.emphasis).length;
    return c.emphasisColors[n % c.emphasisColors.length];
  };
  const tilt = c.playful ? [-2.5, 1.5, -1, 2.5, -1.5][idx % 5] : 0;

  return (
    <AbsoluteFill style={{ top: height * c.top, height: "auto", alignItems: "center" }}>
      <div
        style={{
          display: "flex", flexWrap: "wrap", justifyContent: "center", alignItems: c.emphasisFont ? "baseline" : undefined, gap: "0 22px", padding: "0 70px",
          fontFamily: theme.font, fontWeight: c.weight, fontSize: c.fontSize, lineHeight: 1.1,
          textTransform: c.uppercase ? "uppercase" : "none",
          transform: `scale(${0.85 + 0.15 * enter}) rotate(${tilt}deg)`,
        }}
      >
        {chunk.map((w, i) => {
          const active = t >= w.start && t < w.end + 0.05;
          const color = w.emphasis ? emphasisColor(w) : active ? c.activeColor : c.color;
          const wiggle = c.playful && w.emphasis && active ? Math.sin((t - w.start) * 18) * 4 : 0;
          const swap = w.emphasis && c.emphasisFont
            ? { fontFamily: c.emphasisFont, fontStyle: c.emphasisStyle ?? "normal", fontWeight: c.emphasisWeight ?? c.weight,
                fontSize: c.fontSize * (c.emphasisScale ?? 1), lineHeight: 1 }
            : {};
          return (
            <span
              key={i}
              style={{
                color,
                ...swap,
                ...(c.shadow && !c.stroke
                  ? { textShadow: c.shadow }
                  : { WebkitTextStroke: `${c.stroke}px black`, paintOrder: "stroke fill" }),
                // The scale pop is a transition too; it also eats the gap next to long words.
                transform: w.emphasis && active && theme.motion.transitions && !c.still
                  ? `scale(1.12)${wiggle ? ` rotate(${wiggle}deg)` : ""}` : undefined,
                // Playful formats: keep the gap around a popped word (the scale would otherwise swallow it).
                margin: c.playful && w.emphasis ? "0 0.12em" : undefined,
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
