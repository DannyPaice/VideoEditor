import React from "react";
import { AbsoluteFill, interpolate, spring, useVideoConfig } from "remotion";
import type { ChipsSpec } from "../edl.types";
import { FAST, HandArrow, Icon, jitter, LogoTile, nb } from "../components/notebook/hand";
import { chipsFocus, chipsState } from "./logic";
import { useFormatTheme, useTime } from "./primitives";
import type { GraphicProps } from "./GraphicsLayer";

// Rows of pills linked top-down by hand-drawn arrows, drawn straight on the footage (no card).
export const ChipsGraphic: React.FC<GraphicProps<ChipsSpec>> = ({ spec, offset, len }) => {
  const { t, frame, fps } = useTime(offset);
  const theme = useFormatTheme();
  const frameH = useVideoConfig().height; // 1920 for a Reel, 1080 for landscape
  const s = nb(theme);
  const st = chipsState(spec.rows.length, spec.ops, t);
  const focus = theme.focus;
  const inFocus = focus ? chipsFocus(spec.rows.length, spec.ops, t, focus.releaseSeconds) : -1;
  const out = interpolate(frame, [len - 4, len], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const bouncy = (at: number) =>
    !Number.isFinite(at) ? (at < 0 ? spring({ frame, fps, config: FAST }) : 0)
      : at > t ? 0 : spring({ frame: Math.round((t - at) * fps), fps, config: FAST });
  const many = spec.rows.length > 3;
  const compact = many ? s.compactChips : undefined;
  const pillFont = compact?.font ?? (many ? 46 : 58);
  const top = theme.layout.safeTop === undefined ? compact?.top ?? 170 : theme.layout.safeTop * frameH;

  return (
    <AbsoluteFill style={{ top, height: "auto", alignItems: "center", opacity: out }}>
      {spec.title ? (
        <div style={{ fontFamily: s.display, fontWeight: s.weight, fontSize: compact?.title ?? 60, color: s.ink, background: s.paper, borderRadius: 22,
          padding: "4px 26px 8px", marginBottom: compact?.titleGap ?? 30, boxShadow: s.shadow,
          transform: `rotate(-3deg) scale(${spring({ frame, fps, config: FAST })})` }}>
          {spec.title}
        </div>
      ) : null}
      {spec.rows.map((row, ri) => {
        const pop = bouncy(st.revealAt[ri]);
        const pulse = st.pulseAt[ri] !== undefined
          ? 1 + 0.12 * Math.sin(Math.min(1, (t - st.pulseAt[ri]!) / 0.22) * Math.PI) : 1;
        const arrowAt = st.revealAt[ri];
        const arrowP = ri === 0 ? 0 : !Number.isFinite(arrowAt) ? (arrowAt < 0 ? 1 : 0)
          : interpolate(t - arrowAt, [0, 0.15], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        return (
          <React.Fragment key={ri}>
            {ri > 0 ? (
              <div style={{ margin: `${compact?.arrowGap ?? 4}px 0`, opacity: arrowP > 0 ? 1 : 0, filter: compact?.arrowShadow }}>
                <HandArrow color={s.accents[0]} progress={arrowP} height={compact?.arrow ?? (many ? 70 : 100)} />
              </div>
            ) : null}
            <div style={{ display: "flex", alignItems: "center", gap: 30,
              opacity: Math.min(1, pop * 1.5) * (focus && inFocus >= 0 && inFocus !== ri ? focus.rowDim : 1),
              transform: `scale(${pop * pulse * (focus && inFocus === ri ? 1 + focus.lift : 1)}) rotate(${jitter(ri) * 2.5}deg)` }}>
              {row.items.map((c, ci) => (
                <React.Fragment key={ci}>
                  {ci > 0 && row.joiner ? (
                    <span style={{ fontFamily: s.accentFont, fontStyle: s.accentStyle, fontWeight: s.accentWeight, fontSize: 72, color: "#FFFFFF", textShadow: "0 4px 0 rgba(0,0,0,.35), 0 6px 16px rgba(0,0,0,.6)" }}>
                      {row.joiner}
                    </span>
                  ) : null}
                  {c.style === "logo" ? (
                    <LogoTile slug={c.icon ?? ""} size={many ? 150 : 190} style={{ transform: `rotate(${jitter(ri * 7 + ci) * 6}deg)` }} />
                  ) : (
                    <Pill label={c.label ?? ""} icon={c.icon ?? ""} kind={c.style ?? "dark"} font={pillFont} padY={compact?.padY ?? 0.42} s={s} />
                  )}
                </React.Fragment>
              ))}
            </div>
          </React.Fragment>
        );
      })}
    </AbsoluteFill>
  );
};

const Pill: React.FC<{ label: string; icon: string; kind: string; font: number; padY: number; s: ReturnType<typeof nb> }> = ({
  label, icon, kind, font, padY, s,
}) => {
  const bg = kind === "accent" ? s.accents[0] : kind === "light" ? s.paper : s.panel;
  const fg = kind === "dark" ? "#FFFFFF" : s.ink;
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 18, background: bg, color: fg, borderRadius: 999,
      padding: `${font * padY}px ${font * 0.8}px`, boxShadow: s.shadow, fontFamily: s.mono, fontSize: font, fontWeight: 700,
      border: kind === "dark" ? "3px solid rgba(255,255,255,.12)" : "none", whiteSpace: "nowrap" }}>
      {icon ? <Icon name={icon} size={font * 1.05} color={kind === "dark" ? s.accents[0] : fg} /> : null}
      <span>{label}</span>
    </div>
  );
};
