import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import type { BRoll, EDL, Word } from "../edl.types";
import type { Theme } from "../formats/clean-bold-v1/theme";
import { captionTopAt, chunkWords, currentWord } from "./motion";

export { chunkWords };

export const Captions: React.FC<{ words: Word[]; theme: Theme; broll?: BRoll[]; zooms?: NonNullable<EDL["zooms"]>; moves?: NonNullable<EDL["caption_moves"]> }> = ({
  words, theme, broll = [], zooms = [], moves = [] }) => {
  const frame = useCurrentFrame();
  const { fps, height } = useVideoConfig();
  const t = frame / fps;
  const c = theme.captions;

  const chunks = chunkWords(words, c.maxWords, c.maxChars);
  const idx = chunks.findIndex((ch, i) => {
    const end = chunks[i + 1]?.[0].start ?? ch[ch.length - 1].end + 0.4;
    return t >= ch[0].start && t < end;
  });
  if (idx < 0) return null;
  const chunk = chunks[idx];
  // The shot under this caption chunk (decided at its first word, so a chunk never resizes mid-phrase).
  const at = chunk[0].start;
  const inside = (xs: { start: number; end: number }[]) => xs.some((x) => at >= x.start && at < x.end);
  const shot = !c.byShot ? null
    : inside(broll.filter((b) => b.mode === "full")) ? c.byShot.broll
    : inside(zooms) ? c.byShot.zoom : null;
  const behind = c.behindTop !== undefined && inside(broll.filter((b) => b.mode === "behind"));
  const size = c.fontSize * (shot?.scale ?? 1);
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
    <AbsoluteFill style={{ top: height * captionTopAt(moves, at, behind ? c.behindTop! : shot?.top ?? c.top), height: "auto", alignItems: "center" }}>
      <div
        style={{
          display: "flex", flexWrap: "wrap", justifyContent: "center", alignItems: c.emphasisFont ? "baseline" : undefined, gap: "0 22px", padding: "0 70px",
          fontFamily: theme.font, fontWeight: c.weight, fontSize: size, lineHeight: 1.1,
          textTransform: c.uppercase ? "uppercase" : "none",
          transform: `scale(${0.85 + 0.15 * enter}) rotate(${tilt}deg)`,
        }}
      >
        {chunk.map((w, i) => {
          const active = c.highlightCurrent ? i === currentWord(chunk, t) : t >= w.start && t < w.end + 0.05;
          // highlightCurrent: the word being said takes the highlight colour even when it is emphasised.
          const color = c.highlightCurrent && active ? c.activeColor
            : w.emphasis ? emphasisColor(w) : active ? c.activeColor : c.color;
          const wiggle = c.playful && w.emphasis && active ? Math.sin((t - w.start) * 18) * 4 : 0;
          const swap = w.emphasis && c.emphasisFont
            ? { fontFamily: c.emphasisFont, fontStyle: c.emphasisStyle ?? "normal", fontWeight: c.emphasisWeight ?? c.weight,
                fontSize: size * (c.emphasisScale ?? 1), lineHeight: 1 }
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
