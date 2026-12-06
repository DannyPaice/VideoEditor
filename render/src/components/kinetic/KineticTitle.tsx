import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import type { PopUp, Word } from "../../edl.types";
import type { kinetic } from "../../formats/road-to-1k-v1/theme";
import { kineticRows, kineticWords } from "./logic";

type Style = typeof kinetic;

/** Large text that builds as it is spoken. Positions keep it to a side of the frame, clear of the face. */
export const KineticTitle: React.FC<{
  content: string; spoken: Word[]; from: number; to: number; position: PopUp["position"];
  sizes: Style["title"]; style: Style;
}> = ({ content, spoken, from, to, position = "top-left", sizes, style }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const t = frame / fps;
  if (t < from || t >= to) return null;
  const words = kineticWords(content, spoken, from, to);
  const side = position.endsWith("left") ? "left" : position.endsWith("right") ? "right" : "center";
  const max = width * (side === "center" ? 0.8 : 0.34);
  const longest = Math.max(1, ...words.filter((w) => w.accent).map((w) => w.text.length));
  const accentSize = Math.min(sizes.accentSize, max / (longest * 0.5));
  // A list with no accents is stacked in growing sizes, so it builds to the last item.
  const stack = content.includes("\n") && !content.includes("*");
  const rows = kineticRows(words);
  const stackSize = (r: number) => Math.min(
    sizes.size * 0.78 + (sizes.accentSize * 0.84 - sizes.size * 0.78) * (r / Math.max(1, rows.length - 1)),
    max / (Math.max(1, rows[r].map((w) => w.text).join(" ").length) * 0.55)); // each line still fits the column
  const align = side === "left" ? "flex-start" : side === "right" ? "flex-end" : "center";
  return (
    <AbsoluteFill style={{ top: height * (position.startsWith("bottom") ? 0.6 : 0.08), height: "auto",
      alignItems: align, padding: "0 64px" }}>
      <div style={{ maxWidth: max, display: "flex", flexDirection: "column", alignItems: align }}>
        {rows.map((row, r) => {
          const accent = row[0].accent;
          const color = !accent ? style.color : row.some((w) => /[\d$]/.test(w.text)) ? style.gold : style.red;
          const size = stack ? stackSize(r) : accent ? accentSize : sizes.size;
          return (
            <div key={r} style={{ display: "flex", flexWrap: "wrap", justifyContent: align, columnGap: size * 0.24,
              fontFamily: accent ? style.accentFont : style.font, fontStyle: accent ? "italic" : "normal",
              fontWeight: accent ? 500 : 800, fontSize: size, lineHeight: accent ? 1.05 : 1.1, color,
              textShadow: style.shadow }}>
              {row.map((w, i) => {
                const pop = spring({ frame: frame - Math.round(w.at * fps), fps, config: { damping: 20, stiffness: 300 } });
                return (
                  <span key={i} style={{ display: "inline-block", opacity: t >= w.at ? pop : 0,
                    transform: `translateY(${(1 - pop) * 14}px)` }}>{w.text}</span>
                );
              })}
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
