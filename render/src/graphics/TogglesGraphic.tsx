import React from "react";
import { AbsoluteFill, interpolate, interpolateColors, spring, useVideoConfig } from "remotion";
import type { TogglesSpec } from "../edl.types";
import { FAST, Icon, nb } from "../components/notebook/hand";
import { togglesState } from "./logic";
import { useFormatTheme, useTime } from "./primitives";
import type { GraphicProps } from "./GraphicsLayer";

// A settings-style panel over slightly dimmed footage; switches flip on (with a bounce) at their op times.
export const TogglesGraphic: React.FC<GraphicProps<TogglesSpec>> = ({ spec, offset, len }) => {
  const { t, frame, fps } = useTime(offset);
  const theme = useFormatTheme();
  const frameH = useVideoConfig().height; // 1920 for a Reel, 1080 for landscape
  const s = nb(theme);
  const st = togglesState(spec.items, spec.ops, t);
  const enter = spring({ frame, fps, config: FAST });
  const out = interpolate(frame, [len - 4, len], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const rowH = spec.items.length > 5 ? 104 : 124;

  return (
    <AbsoluteFill style={{ opacity: out }}>
      <AbsoluteFill style={{ background: `rgba(0,0,0,${s.dim * Math.min(1, frame / 3)})` }} />
      <AbsoluteFill style={{ top: theme.layout.safeTop === undefined ? 140 : theme.layout.safeTop * frameH, padding: "0 46px", height: "auto" }}>
        {spec.title ? (
          <div style={{ fontFamily: s.display, fontWeight: s.weight, fontSize: 38, letterSpacing: 4, color: "rgba(255,255,255,.7)", margin: "0 0 12px 22px",
            textTransform: "uppercase", opacity: enter }}>
            {spec.title}
          </div>
        ) : null}
        <div style={{ background: s.panel, borderRadius: s.radius + 8, boxShadow: s.shadow, overflow: "hidden",
          border: "3px solid rgba(255,255,255,.08)",
          transform: `translateY(${(1 - enter) * -70}px) scale(${0.9 + 0.1 * enter}) rotate(${(1 - enter) * -3}deg)` }}>
          {spec.items.map((it, i) => {
            const rowIn = spring({ frame: frame - 1 - i, fps, config: FAST });
            const changed = Number.isFinite(st.changedAt[i]);
            const p = changed
              ? spring({ frame: Math.round(Math.max(0, t - st.changedAt[i]) * fps), fps, config: { damping: 11, stiffness: 480, mass: 0.45 } })
              : 1;
            const knob = changed ? (st.on[i] ? p : 1 - p) : st.on[i] ? 1 : 0;
            const hl = st.highlight === i;
            return (
              <div key={i} style={{ display: "flex", alignItems: "center", gap: 28, height: rowH, padding: "0 30px",
                borderTop: i ? `2px solid ${s.panelLine}` : "none", opacity: rowIn, transform: `translateX(${(1 - rowIn) * -40}px)` }}>
                <div style={{ width: rowH * 0.62, height: rowH * 0.62, borderRadius: rowH * 0.16, flexShrink: 0,
                  background: hl ? s.accents[1] ?? s.accents[0] : s.paper, display: "flex", alignItems: "center", justifyContent: "center",
                  transform: hl ? `rotate(${Math.sin(t * 6) * 6}deg)` : undefined }}>
                  <Icon name={it.icon || (hl ? "check" : "circle")} size={rowH * 0.36} color={hl ? "#FFFFFF" : s.ink} />
                </div>
                <div style={{ flex: 1, fontFamily: s.display, fontWeight: s.weight, fontSize: rowH * 0.4, color: "#FFFFFF", whiteSpace: "nowrap",
                  overflow: "hidden", textOverflow: "ellipsis" }}>
                  {it.label}
                </div>
                <div style={{ width: 132, height: 76, borderRadius: 40, flexShrink: 0, position: "relative",
                  background: interpolateColors(knob, [0, 1], [s.toggleOff, s.toggleOn]) }}>
                  <div style={{ position: "absolute", top: 6, left: 6 + knob * 56, width: 64, height: 64, borderRadius: 32,
                    background: "#F4F4F0", boxShadow: "0 4px 10px rgba(0,0,0,.35)", transform: `scale(${1 + 0.15 * Math.sin(knob * Math.PI)})` }} />
                </div>
              </div>
            );
          })}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
