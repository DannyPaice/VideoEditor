import React from "react";
import type { FlowSpec } from "../edl.types";
import { flowState, layoutFlow, SEARCH_STEP } from "./logic";
import { Box, Edge, GraphicCard, Label, springAt, theme, useTime, VIEW } from "./primitives";

const TRAVERSE_STEP = SEARCH_STEP * 1.6;

export const FlowGraphic: React.FC<{ spec: FlowSpec; offset: number; len: number }> = ({ spec, offset, len }) => {
  const { t, fps } = useTime(offset);
  const g = theme.graphics;
  const pos = layoutFlow(spec.nodes, spec.edges, VIEW.w, VIEW.h);
  const s = flowState(spec.nodes, spec.ops, t);
  const nodeW = Math.min(240, (VIEW.w / Math.max(1, new Set([...pos.values()].map((p) => p.x)).size)) * 0.78);
  const nodeH = 96;
  const shown = (id: string) => s.visible.has(id);
  const appear = (id: string) => (s.revealAt.has(id) ? springAt(t, s.revealAt.get(id)!, fps) : 1);

  // Traverse: which hop the packet is on and how far along it.
  let hop = -1, hopP = 0;
  const visited = new Set<string>();
  if (s.traverse) {
    const elapsed = (t - s.traverse.at) / TRAVERSE_STEP;
    hop = Math.min(Math.floor(elapsed), s.traverse.path.length - 1);
    hopP = Math.min(1, elapsed - hop);
    s.traverse.path.slice(0, hop + 1).forEach((id) => visited.add(id));
  }

  // Edges stop short of node boxes so arrowheads stay visible.
  const clip = (ax: number, ay: number, bx: number, by: number) => {
    const ang = Math.atan2(by - ay, bx - ax);
    const pad = Math.abs(Math.cos(ang)) > 0.5 ? nodeW / 2 + 8 : nodeH / 2 + 8;
    return { x1: ax + Math.cos(ang) * pad, y1: ay + Math.sin(ang) * pad, x2: bx - Math.cos(ang) * pad, y2: by - Math.sin(ang) * pad };
  };

  return (
    <GraphicCard title={spec.title} len={len}>
      {spec.edges.map((e, i) => {
        const a = pos.get(e.source), b = pos.get(e.target);
        if (!a || !b || !shown(e.source) || !shown(e.target)) return null;
        const c = clip(a.x, a.y, b.x, b.y);
        const lit = visited.has(e.source) && visited.has(e.target);
        return (
          <g key={i}>
            <Edge {...c} arrow progress={Math.min(appear(e.source), appear(e.target))} color={lit ? g.active : g.edge} />
            {e.label ? <Label x={(c.x1 + c.x2) / 2} y={(c.y1 + c.y2) / 2 - 24} text={e.label} size={26} color={g.edge} /> : null}
          </g>
        );
      })}
      {spec.nodes.map((n) => {
        if (!shown(n.id)) return null;
        const p = pos.get(n.id)!;
        const pulse = s.pulses.has(n.id) ? 1 + 0.15 * Math.sin(Math.min(1, (t - s.pulses.get(n.id)!) / 0.4) * Math.PI) : 1;
        const lit = visited.has(n.id);
        const accent = g.kinds[n.kind ?? "plain"];
        return (
          <Box key={n.id} x={p.x} y={p.y} w={nodeW} h={nodeH} label={n.label} fontSize={Math.min(38, nodeW / 6)}
            fill={lit ? g.active : g.node} color={lit ? g.activeText : g.nodeText} stroke={accent}
            scale={appear(n.id) * pulse} opacity={appear(n.id)} />
        );
      })}
      {s.traverse && hop >= 0 && hop < s.traverse.path.length - 1 ? (() => {
        const a = pos.get(s.traverse.path[hop]), b = pos.get(s.traverse.path[hop + 1]);
        if (!a || !b) return null;
        return <circle cx={a.x + (b.x - a.x) * hopP} cy={a.y + (b.y - a.y) * hopP} r={18} fill={g.active} />;
      })() : null}
    </GraphicCard>
  );
};
