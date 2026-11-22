import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Highlight, themes } from "prism-react-renderer";
import type { CodeSpec } from "../edl.types";
import { codeState } from "./logic";
import { theme, useFormatTheme, useTime } from "./primitives";

// Code is HTML, not SVG (wrapping and monospace metrics are far easier), so it builds its own card
// with the same geometry as GraphicCard.
export const CodeGraphic: React.FC<{ spec: CodeSpec; offset: number; len: number }> = ({ spec, offset, len }) => {
  const { t } = useTime(offset);
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const fmt = useFormatTheme();
  const g = theme.graphics;
  const lines = spec.code.replace(/\t/g, "    ").split("\n");
  const s = codeState(lines, spec.ops, t);
  const animate = fmt.motion.transitions;
  const inP = animate ? spring({ frame, fps, config: { damping: 18, stiffness: 180 } }) : 1;
  const out = animate ? interpolate(frame, [len - 6, len], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 1;
  const longest = Math.max(...lines.map((l) => l.length), 20);
  // ~0.6em per monospace char; leave room for the line-number gutter. Lines must fit the card's height.
  const fontSize = Math.max(20, Math.min(40, 1250 / longest, (1280 * fmt.layout.topCard) / lines.length));

  return (
    <AbsoluteFill style={{ padding: fmt.broll.splitMargin, height: `${fmt.layout.topCard * 100}%`, opacity: out }}>
      <div style={{ width: "100%", height: "100%", background: g.cardBg, borderRadius: theme.broll.splitRadius,
        boxShadow: "0 20px 60px rgba(0,0,0,.55)", overflow: "hidden", padding: "26px 36px",
        transform: `translateY(${(1 - inP) * -60}px)` }}>
        {spec.title ? (
          <div style={{ fontFamily: theme.font, fontWeight: 900, fontSize: 44, color: g.title,
            textTransform: "uppercase", marginBottom: 18 }}>{spec.title}</div>
        ) : null}
        <Highlight theme={themes.vsDark} code={lines.join("\n")} language={spec.language ?? "python"}>
          {({ tokens, getTokenProps, style }) => (
            <pre style={{ margin: 0, fontFamily: g.mono, fontSize, lineHeight: 1.45, background: "transparent",
              color: style.color, whiteSpace: "pre", overflow: "hidden" }}>
              {tokens.map((line, i) => {
                const ln = i + 1;
                const visible = s.visibleChars.get(ln);
                if (visible === undefined || (visible === 0 && lines[i].length > 0)) return <div key={i} style={{ height: fontSize * 1.45 }} />;
                const hl = s.highlighted.includes(ln);
                let budget = visible;
                return (
                  <div key={i} style={{ display: "flex", borderRadius: 8, padding: "0 10px",
                    background: hl ? "rgba(255,225,77,.16)" : "transparent",
                    borderLeft: `6px solid ${hl ? g.active : "transparent"}`,
                    opacity: s.highlighted.length && !hl ? 0.45 : 1 }}>
                    <span style={{ color: g.edge, width: fontSize * 1.6, flexShrink: 0 }}>{ln}</span>
                    <span>
                      {line.map((token, k) => {
                        if (budget <= 0) return null;
                        const text = token.content.slice(0, budget);
                        budget -= token.content.length;
                        const props = getTokenProps({ token });
                        return <span key={k} {...props}>{text}</span>;
                      })}
                    </span>
                  </div>
                );
              })}
            </pre>
          )}
        </Highlight>
      </div>
    </AbsoluteFill>
  );
};
