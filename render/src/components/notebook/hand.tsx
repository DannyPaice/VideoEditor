// Hand-drawn building blocks for the notebook look: marker highlights, wobbly arrows, icons and logo tiles.
import React from "react";
import { icons as lucide } from "lucide-react";
import * as simpleIcons from "simple-icons";
import type { Theme } from "../../formats/clean-bold-v1/theme";
import type { NotebookStyle } from "../../formats/extras";

/** Quick, slightly bouncy entrance used by every notebook overlay (settles in ~8 frames). */
export const FAST = { damping: 13, stiffness: 420, mass: 0.5 };

/** The notebook style for a theme, or a derived fallback so the shared pieces work in any format. */
export const nb = (theme: Theme): NotebookStyle =>
  theme.notebook ?? {
    display: theme.font, weight: 800, accentFont: theme.font, accentStyle: "normal", accentWeight: 900,
    mono: theme.graphics.mono, paper: "#FFF8EC", ink: "#141414",
    accents: [theme.graphics.active, "#FF5A4F"], panel: "#1C1C1E", panelLine: "rgba(255,255,255,.08)",
    toggleOn: "#5BD97A", toggleOff: "#3A3A3C", radius: 36, shadow: "0 18px 50px rgba(0,0,0,.45)", dim: 0.35,
  };

/** "Or *screenshot* real apps" -> [{text:"Or ", marked:false}, {text:"screenshot", marked:true, n:0}, ...]. */
export type Piece = { text: string; marked: boolean; n: number };
export const parseMarked = (s: string): Piece[] => {
  const out: Piece[] = [];
  let n = 0;
  s.split(/(\*[^*]+\*)/g).forEach((part) => {
    if (!part) return;
    const marked = part.startsWith("*") && part.endsWith("*") && part.length > 2;
    out.push({ text: marked ? part.slice(1, -1) : part, marked, n: marked ? n++ : -1 });
  });
  return out;
};
export const stripMarks = (s: string) => s.replace(/\*([^*]+)\*/g, "$1");

/** Text with a hand-drawn marker swipe behind it. `progress` 0->1 draws the swipe left to right. */
export const Marker: React.FC<{ color: string; progress?: number; seed?: number; children: React.ReactNode }> = ({
  color, progress = 1, seed = 0, children,
}) => {
  const j = (k: number) => ((Math.sin(seed * 12.9898 + k * 78.233) * 43758.5453) % 1 + 1) % 1; // stable jitter
  const d = `M${2 + j(1) * 3},${14 + j(2) * 8} C 25,${6 + j(3) * 6} 70,${4 + j(4) * 8} ${97 - j(5) * 2},${10 + j(6) * 8}
    L ${99 - j(7) * 3},${86 + j(8) * 8} C 70,${95 - j(9) * 4} 30,${92 + j(10) * 6} ${1 + j(11) * 3},${88 - j(12) * 6} Z`;
  return (
    <span style={{ position: "relative", display: "inline-block", padding: "0 0.18em", zIndex: 0 }}>
      <svg viewBox="0 0 100 100" preserveAspectRatio="none"
        style={{ position: "absolute", left: "-0.06em", right: "-0.06em", top: "0.04em", bottom: "-0.02em",
          width: "calc(100% + 0.12em)", height: "92%", zIndex: -1, overflow: "visible",
          transform: `rotate(${(j(13) - 0.5) * 3}deg) scaleX(${progress})`, transformOrigin: "left center" }}>
        <path d={d} fill={color} />
      </svg>
      {children}
    </span>
  );
};

/** A slightly wobbly hand-drawn scribble underline. */
export const Scribble: React.FC<{ color: string; progress?: number }> = ({ color, progress = 1 }) => (
  <svg viewBox="0 0 200 24" preserveAspectRatio="none"
    style={{ position: "absolute", left: 0, right: 0, bottom: "-0.12em", width: "100%", height: "0.28em", overflow: "visible" }}>
    <path d="M3,14 C 40,6 80,20 120,11 S 180,8 197,13" fill="none" stroke={color} strokeWidth={7} strokeLinecap="round"
      pathLength={1} strokeDasharray={1} strokeDashoffset={1 - progress} />
  </svg>
);

/** Downward hand-drawn arrow that draws itself on. */
export const HandArrow: React.FC<{ color: string; progress?: number; height?: number }> = ({
  color, progress = 1, height = 90,
}) => (
  <svg width={60} height={height} viewBox={`0 0 60 ${height}`} style={{ overflow: "visible", display: "block" }}>
    <path d={`M30,4 C 24,${height * 0.3} 36,${height * 0.6} 30,${height - 8}`} fill="none" stroke={color}
      strokeWidth={7} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - progress} />
    {progress > 0.9 ? (
      <path d={`M14,${height - 26} L30,${height - 6} L46,${height - 28}`} fill="none" stroke={color} strokeWidth={7}
        strokeLinecap="round" strokeLinejoin="round" />
    ) : null}
  </svg>
);

type SimpleIcon = { slug: string; path: string; hex: string; title: string };
let bySlug: Map<string, SimpleIcon> | undefined;
export const brandIcon = (slug: string): SimpleIcon | undefined => {
  bySlug ??= new Map(
    Object.values(simpleIcons as unknown as Record<string, SimpleIcon>)
      .filter((i) => i && typeof i === "object" && "slug" in i)
      .map((i) => [i.slug, i]),
  );
  return bySlug.get(slug.toLowerCase());
};

const pascal = (s: string) => s.replace(/(^|[-_ ])([a-z0-9])/gi, (_, __, c: string) => c.toUpperCase());
const luminance = (hex: string) => {
  const n = parseInt(hex, 16);
  return (0.299 * ((n >> 16) & 255) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255)) / 255;
};

/** A Lucide icon ("terminal") or a brand mark ("si:github"); renders nothing for unknown names. */
export const Icon: React.FC<{ name: string; size: number; color: string }> = ({ name, size, color }) => {
  if (!name) return null;
  if (name.startsWith("si:")) {
    const b = brandIcon(name.slice(3));
    return b ? (
      <svg width={size} height={size} viewBox="0 0 24 24"><path d={b.path} fill={color} /></svg>
    ) : null;
  }
  const L = (lucide as Record<string, React.FC<{ size?: number; color?: string; strokeWidth?: number }>>)[pascal(name)];
  return L ? <L size={size} color={color} strokeWidth={2.4} /> : null;
};

/** Rounded app-style tile for a brand logo: brand colour background, white mark (dark mark on light brands). */
export const LogoTile: React.FC<{ slug: string; size: number; style?: React.CSSProperties }> = ({ slug, size, style }) => {
  const b = brandIcon(slug.replace(/^si:/, ""));
  const bg = b ? `#${b.hex}` : "#FFFFFF";
  const fg = b && luminance(b.hex) > 0.75 ? "#141414" : "#FFFFFF";
  return (
    <div style={{ width: size, height: size, borderRadius: size * 0.26, background: bg, display: "flex",
      alignItems: "center", justifyContent: "center", boxShadow: "0 14px 34px rgba(0,0,0,.35), inset 0 0 0 3px rgba(255,255,255,.18)",
      ...style }}>
      {b ? <svg width={size * 0.56} height={size * 0.56} viewBox="0 0 24 24"><path d={b.path} fill={fg} /></svg> : null}
    </div>
  );
};

/** Stable pseudo-random in [-1, 1] from an integer, for playful tilts that don't change between renders. */
export const jitter = (n: number) => Math.sin(n * 91.345 + 3.7) ;
