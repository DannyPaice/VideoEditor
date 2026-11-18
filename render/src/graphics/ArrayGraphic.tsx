import React from "react";
import type { ArraySpec } from "../edl.types";
import { arrayState } from "./logic";
import { Box, GraphicCard, Label, lerp, springAt, theme, useTime, VIEW } from "./primitives";

export const ArrayGraphic: React.FC<{ spec: ArraySpec; offset: number; len: number }> = ({ spec, offset, len }) => {
  const { t, fps } = useTime(offset);
  const g = theme.graphics;
  const n = spec.values.length;
  const s = arrayState(n, spec.ops, t);
  const p = springAt(t, s.swapAt, fps, 140);

  const splitGap = 30;
  const slot = (VIEW.w - 80 - splitGap * s.splits.size) / Math.max(n, 1);
  const w = Math.min(130, slot * 0.86);
  // x of a position, pushed right by any split gaps before it (merge-sort halves).
  const xAt = (pos: number) =>
    40 + slot * (pos + 0.5) + splitGap * [...s.splits].filter((k) => k < pos).length;
  const maxV = Math.max(...spec.values.map(Math.abs), 1);
  const baseY = spec.style === "bars" ? VIEW.h - 170 : VIEW.h / 2 - 40;

  const colourFor = (pos: number) =>
    s.comparing.includes(pos) ? g.active : s.marked.has(pos) ? g.done : g.node;

  return (
    <GraphicCard title={spec.title} len={len}>
      {s.order.map((id, pos) => {
        const prevPos = s.prevOrder.indexOf(id);
        const x = lerp(xAt(prevPos), xAt(pos), p);
        // Swapped items arc over/under each other instead of sliding through.
        const lift = prevPos !== pos ? Math.sin(p * Math.PI) * (prevPos < pos ? -70 : 70) : 0;
        const fill = colourFor(pos);
        const textCol = fill === g.node ? g.nodeText : g.activeText;
        if (spec.style === "bars") {
          const h = (Math.abs(spec.values[id]) / maxV) * (VIEW.h - 300);
          return (
            <g key={id} transform={`translate(0 ${lift})`}>
              <rect x={x - w / 2} y={baseY - h} width={w} height={h} rx={10} fill={fill} />
              <Label x={x} y={baseY + 36} text={String(spec.values[id])} color={textCol === g.nodeText ? g.title : fill} />
            </g>
          );
        }
        return <Box key={id} x={x} y={baseY + lift} w={w} h={w} label={spec.values[id]} fill={fill} color={textCol}
          stroke={fill === g.node ? g.nodeStroke : fill} fontSize={Math.min(48, w * 0.45)} />;
      })}
      {spec.style === "boxes" ? s.order.map((_, pos) => (
        <Label key={`i${pos}`} x={xAt(pos)} y={baseY - w / 2 - 30} text={String(pos)} size={24} color={g.edge} />
      )) : null}
      {[...s.pointers].map(([label, pos], k) => {
        const y = baseY + (spec.style === "bars" ? 90 : w / 2 + 50) + k * 0;
        return (
          <g key={label}>
            <polygon points={`${xAt(pos)},${y - 22} ${xAt(pos) - 16},${y} ${xAt(pos) + 16},${y}`} fill={g.pointer} />
            <Label x={xAt(pos)} y={y + 30} text={label} color={g.pointer} size={30} />
          </g>
        );
      })}
    </GraphicCard>
  );
};
