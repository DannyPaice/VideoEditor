import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Highlight, themes } from "prism-react-renderer";
import type { CodeSpec } from "../edl.types";
import { codeFocus, codeState } from "./logic";
import { cardBox, theme, useFormatTheme, useTime } from "./primitives";

// Code is HTML, not SVG (wrapping and monospace metrics are far easier), so it builds its own card
// with the same geometry as GraphicCard.
export const CodeGraphic: React.FC<{ spec: CodeSpec; offset: number; len: number }> = ({ spec, offset, len }) => {
  const { t } = useTime(offset);
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const fmt = useFormatTheme();
  const g = theme.graphics;
  const lines = spec.code.replace(/\t/g, "    ").split("\n");
  const s = codeState(lines, spec.ops, t);
  const card = fmt.codeCard;
  const highlighted = fmt.focus ? codeFocus(spec.ops, t, fmt.focus.releaseSeconds) : s.highlighted;
  const outOfFocus = fmt.focus?.dim ?? 0.45;
  // "# Label" lines of a markdown prompt: how many leading characters to hide, 0 for ordinary lines.
  const heading = (l: string) => (card?.headings && spec.language === "markdown" ? /^#+\s+/.exec(l)?.[0].length ?? 0 : 0);
  const animate = fmt.motion.transitions;
  const inP = animate ? spring({ frame, fps, config: { damping: 18, stiffness: 180 } }) : 1;
  const out = animate ? interpolate(frame, [len - 6, len], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 1;
  const longest = Math.max(...lines.map((l) => l.length), 20);
  // ~0.6em per monospace char. Lines must fit the card's width and height.
  const LINE = card ? 1.38 : 1.45;
  const BAR = 22; // highlight bar plus a line's side padding
  const titleHeight = card && spec.title ? card.titleSize * 1.25 + 12 : 0;
  const room = ((fmt.layout.cardBottom ?? fmt.layout.topCard) - (fmt.layout.safeTop ?? 0)) * height;
  const fontSize = card
    // As large as fits: the full width (no line numbers) and the space between the top bar and the face.
    ? Math.max(20, Math.min(card.maxFont, (width - 2 * (card.side + card.padding) - BAR) / (longest * 0.6),
        (room - 2 * card.padding - titleHeight) / (lines.length * LINE)))
    // 1250 / longest leaves room for the line-number gutter.
    : Math.max(20, Math.min(40, 1250 / longest, (1280 * fmt.layout.topCard) / lines.length));
  const box: React.CSSProperties = card
    ? { top: (fmt.layout.safeTop ?? 0.07) * height, height: "auto", bottom: "auto", padding: `0 ${card.side}px` }
    : fmt.layout.safeTop === undefined ? { padding: fmt.broll.splitMargin, height: `${fmt.layout.topCard * 100}%` } : cardBox(fmt, height);

  return (
    <AbsoluteFill style={{ ...box, opacity: out }}>
      <div style={{ width: "100%", height: card ? "auto" : "100%", background: g.cardBg, borderRadius: theme.broll.splitRadius,
        boxShadow: "0 20px 60px rgba(0,0,0,.55)", overflow: "hidden", padding: card ? card.padding : "26px 36px",
        boxSizing: "border-box", transform: `translateY(${(1 - inP) * -60}px)` }}>
        {spec.title ? (
          <div style={{ fontFamily: theme.font, fontWeight: 900, fontSize: card?.titleSize ?? 44, lineHeight: card ? 1.25 : undefined,
            color: g.title, textTransform: "uppercase", marginBottom: card ? 12 : 18, paddingLeft: card ? BAR - 6 : 0 }}>{spec.title}</div>
        ) : null}
        <Highlight theme={themes.vsDark} code={lines.join("\n")} language={spec.language ?? "python"}>
          {({ tokens, getTokenProps, style }) => (
            <pre style={{ margin: 0, fontFamily: g.mono, fontSize, lineHeight: LINE, background: "transparent",
              color: style.color, whiteSpace: "pre", overflow: "hidden" }}>
              {tokens.map((line, i) => {
                const ln = i + 1;
                const visible = s.visibleChars.get(ln);
                if (visible === undefined || (visible === 0 && lines[i].length > 0)) return <div key={i} style={{ height: fontSize * LINE }} />;
                const hl = highlighted.includes(ln);
                let budget = visible;
                const skip = heading(lines[i]);
                return (
                  <div key={i} style={{ display: "flex", borderRadius: 8, padding: "0 10px",
                    background: hl ? "rgba(255,225,77,.16)" : "transparent",
                    borderLeft: `6px solid ${hl ? g.active : "transparent"}`,
                    opacity: highlighted.length && !hl ? outOfFocus : 1 }}>
                    {card ? null : <span style={{ color: g.edge, width: fontSize * 1.6, flexShrink: 0 }}>{ln}</span>}
                    {skip ? (
                      <span style={{ color: g.active, fontWeight: 700 }}>{lines[i].slice(skip, Math.max(skip, visible))}</span>
                    ) : <span>
                      {line.map((token, k) => {
                        if (budget <= 0) return null;
                        const text = token.content.slice(0, budget);
                        budget -= token.content.length;
                        const props = getTokenProps({ token });
                        return <span key={k} {...props}>{text}</span>;
                      })}
                    </span>}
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
