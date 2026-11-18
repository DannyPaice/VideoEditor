import React from "react";
import type { BstSpec } from "../edl.types";
import { bstState, layoutBst, SEARCH_STEP } from "./logic";
import { Edge, GraphicCard, lerp, Node, springAt, theme, useTime, VIEW } from "./primitives";

export const BstGraphic: React.FC<{ spec: BstSpec; offset: number; len: number }> = ({ spec, offset, len }) => {
  const { t, fps } = useTime(offset);
  const g = theme.graphics;
  const s = bstState(spec.ops, t);
  // Same level gap before and after so the tween only moves nodes that actually changed place.
  const depth = Math.max(layoutBst(s.values, 1).maxDepth, layoutBst(s.before, 1).maxDepth, 1);
  const gap = Math.min(150, (VIEW.h - 140) / depth);
  const now = layoutBst(s.values, VIEW.w, 70, gap);
  const prev = layoutBst(s.before, VIEW.w, 70, gap);
  const p = springAt(t, s.latestStructuralAt, fps);
  const r = Math.min(46, (VIEW.w / (s.values.length + 1)) * 0.42); // shrink nodes as the tree widens

  return (
    <GraphicCard title={spec.title} len={len}>
      {now.edges.map(([a, b]) => {
        const pa = now.pos.get(a)!, pb = now.pos.get(b)!;
        const qa = prev.pos.get(a) ?? pa, qb = prev.pos.get(b);
        const isNew = !qb;
        const onPath = s.visiting.includes(a) && s.visiting.includes(b);
        return (
          <Edge key={`${a}-${b}`} x1={lerp(qa.x, pa.x, p)} y1={lerp(qa.y, pa.y, p)}
            x2={lerp((qb ?? pb).x, pb.x, p)} y2={lerp((qb ?? pb).y, pb.y, p)}
            progress={isNew ? p : 1} color={onPath ? g.active : g.edge} width={onPath ? 9 : 6} />
        );
      })}
      {s.values.map((v) => {
        const to = now.pos.get(v)!;
        const from = prev.pos.get(v) ?? to;
        const isNew = !prev.pos.has(v);
        const visitIdx = s.visiting.indexOf(v);
        const isFound = s.found === v;
        const visited = visitIdx >= 0;
        // Pop the node currently being visited.
        const bump = visited && visitIdx === s.visiting.length - 1 && !isFound
          ? 1 + 0.12 * Math.sin(Math.min(1, ((t % SEARCH_STEP) / SEARCH_STEP)) * Math.PI) : 1;
        const fill = isFound || s.highlighted.has(v) ? g.done : visited ? g.active : g.node;
        return (
          <Node key={v} x={lerp(from.x, to.x, p)} y={lerp(from.y, to.y, p)} r={r} label={v}
            fill={fill} stroke={visited || isFound ? fill : g.nodeStroke}
            color={visited || isFound || s.highlighted.has(v) ? g.activeText : g.nodeText}
            scale={(isNew ? p : 1) * bump} />
        );
      })}
    </GraphicCard>
  );
};
