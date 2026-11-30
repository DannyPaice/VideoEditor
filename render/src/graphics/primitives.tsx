// Building blocks for every explainer graphic, catalog and AI-generated alike. Generated
// components may only import from here (plus react/remotion) so they inherit the format's look.
import React, { createContext, useContext } from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { theme, type Theme } from "../formats/clean-bold-v1/theme";

// `theme` is the shared colour palette (identical across formats). Card geometry and motion come from
// the active format via FormatTheme, which each format's Reel provides around its GraphicsLayer.
export { theme };
export type GraphicTheme = typeof theme.graphics;

export const FormatTheme = createContext<Theme>(theme);
export const useFormatTheme = () => useContext(FormatTheme);

/** Drawing area inside the card. Graphics draw in this coordinate space; the SVG scales it to fit. */
export const VIEW = { w: 1000, h: 700 };

/** Absolute output-timeline seconds, given the graphic's start (frames inside a Sequence are relative). */
export const useTime = (offset: number) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return { t: offset + frame / fps, frame, fps };
};

/** 0→1 spring that starts at absolute time `at`. Safe to call in loops (not a hook). */
export const springAt = (t: number, at: number, fps: number, stiff = 200) =>
  !Number.isFinite(at) ? 1 : at > t ? 0 : spring({ frame: Math.round((t - at) * fps), fps, config: { damping: 16, stiffness: stiff } });

export const lerp = (a: number, b: number, p: number) => a + (b - a) * p;

/** Where a top card goes. Formats with `safeTop` keep it below the app's top bar and above the face. */
export const cardBox = (fmt: Theme, height: number): React.CSSProperties => {
  const { safeTop, cardBottom, topCard } = fmt.layout;
  return safeTop === undefined || cardBottom === undefined
    ? { padding: fmt.broll.splitMargin, height: `${topCard * 100}%` }
    : { top: safeTop * height, height: (cardBottom - safeTop) * height, padding: `0 ${fmt.broll.splitMargin}px` };
};

/** Top-half card (speaker stays visible below). Same geometry as split-mode b-roll. */
export const GraphicCard: React.FC<{ title?: string; len: number; viewH?: number; children: React.ReactNode }> = ({
  title, len, viewH = VIEW.h, children,
}) => {
  const frame = useCurrentFrame();
  const { fps, height } = useVideoConfig();
  const fmt = useFormatTheme();
  const g = theme.graphics;
  const animate = fmt.motion.transitions;
  const inP = animate ? spring({ frame, fps, config: { damping: 18, stiffness: 180 } }) : 1;
  const out = animate ? interpolate(frame, [len - 6, len], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 1;
  return (
    <AbsoluteFill style={{ ...cardBox(fmt, height), opacity: out }}>
      <div style={{
        width: "100%", height: "100%", background: g.cardBg, borderRadius: theme.broll.splitRadius,
        boxShadow: "0 20px 60px rgba(0,0,0,.55)", display: "flex", flexDirection: "column", overflow: "hidden",
        transform: `translateY(${(1 - inP) * -60}px) scale(${0.96 + 0.04 * inP})`,
      }}>
        {title ? (
          <div style={{ fontFamily: theme.font, fontWeight: 900, fontSize: 44, color: g.title, textTransform: "uppercase",
            padding: "26px 36px 0", letterSpacing: 1 }}>{title}</div>
        ) : null}
        <svg viewBox={`0 0 ${VIEW.w} ${viewH}`} preserveAspectRatio="xMidYMid meet" style={{ flex: 1, width: "100%" }}>
          {children}
        </svg>
      </div>
    </AbsoluteFill>
  );
};

export const Node: React.FC<{
  x: number; y: number; r?: number; label: string | number; fill?: string; stroke?: string;
  color?: string; scale?: number; opacity?: number;
}> = ({ x, y, r = 46, label, fill, stroke, color, scale = 1, opacity = 1 }) => {
  const g = theme.graphics;
  return (
    <g transform={`translate(${x} ${y}) scale(${scale})`} opacity={opacity}>
      <circle r={r} fill={fill ?? g.node} stroke={stroke ?? g.nodeStroke} strokeWidth={6} />
      <text textAnchor="middle" dominantBaseline="central" fontFamily={theme.font} fontWeight={900}
        fontSize={r * 0.8} fill={color ?? g.nodeText}>{label}</text>
    </g>
  );
};

/** Line that draws itself on as `progress` goes 0→1. */
export const Edge: React.FC<{
  x1: number; y1: number; x2: number; y2: number; progress?: number; color?: string; width?: number; arrow?: boolean;
}> = ({ x1, y1, x2, y2, progress = 1, color, width = 6, arrow }) => {
  const c = color ?? theme.graphics.edge;
  const len = Math.hypot(x2 - x1, y2 - y1);
  const ang = Math.atan2(y2 - y1, x2 - x1);
  const tipX = x1 + Math.cos(ang) * len * progress;
  const tipY = y1 + Math.sin(ang) * len * progress;
  return (
    <g>
      <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={c} strokeWidth={width} strokeLinecap="round"
        strokeDasharray={len} strokeDashoffset={len * (1 - progress)} />
      {arrow && progress > 0.95 ? (
        <polygon points="0,0 -26,-13 -26,13" fill={c}
          transform={`translate(${tipX} ${tipY}) rotate(${(ang * 180) / Math.PI})`} />
      ) : null}
    </g>
  );
};

export const Box: React.FC<{
  x: number; y: number; w: number; h: number; label: string | number; fill?: string; color?: string;
  stroke?: string; fontSize?: number; opacity?: number; scale?: number; radius?: number;
  lines?: string[]; // multi-line label (overrides `label`), centred vertically
}> = ({ x, y, w, h, label, fill, color, stroke, fontSize = 44, opacity = 1, scale = 1, radius = 16, lines }) => {
  const g = theme.graphics;
  const rows = lines && lines.length > 1 ? lines : null;
  return (
    <g transform={`translate(${x} ${y}) scale(${scale})`} opacity={opacity}>
      <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={radius} fill={fill ?? g.node}
        stroke={stroke ?? g.nodeStroke} strokeWidth={5} />
      <text textAnchor="middle" dominantBaseline="central" fontFamily={theme.font} fontWeight={900}
        fontSize={fontSize} fill={color ?? g.nodeText}>
        {rows
          ? rows.map((r, i) => (
              <tspan key={i} x={0} y={(i - (rows.length - 1) / 2) * fontSize * 1.1}>{r}</tspan>
            ))
          : label}
      </text>
    </g>
  );
};

/** Split a label into at most two balanced lines at a space (for narrow boxes). */
export const wrapLabel = (label: string, maxChars: number): string[] => {
  if (label.length <= maxChars || !label.includes(" ")) return [label];
  const mid = label.length / 2;
  let best = -1;
  for (let i = 0; i < label.length; i++) if (label[i] === " " && (best < 0 || Math.abs(i - mid) < Math.abs(best - mid))) best = i;
  return [label.slice(0, best), label.slice(best + 1)];
};

export const Label: React.FC<{ x: number; y: number; text: string; color?: string; size?: number }> = ({
  x, y, text, color, size = 34,
}) => (
  <text x={x} y={y} textAnchor="middle" dominantBaseline="central" fontFamily={theme.font} fontWeight={800}
    fontSize={size} fill={color ?? theme.graphics.title}>{text}</text>
);
