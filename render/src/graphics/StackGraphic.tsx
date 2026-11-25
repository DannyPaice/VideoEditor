import React from "react";
import { Easing, interpolate } from "remotion";
import type { StackSpec } from "../edl.types";
import { stackState, type StackItem } from "./logic";
import { Box, GraphicCard, Label, lerp, theme, useFormatTheme, useTime, VIEW } from "./primitives";

// Items driving/sliding in and out ARE the explanation, so they always move, even in formats with
// transitions off (those still hard-cut the card itself in and out).
const ENTER = 0.6; // seconds to drive in to its slot
const EXIT = 0.6; // seconds to leave the lane
const STUCK_LABEL = 1.6; // seconds the "STUCK" tag shows after a blocked op

const ease = (t: number, from: number, dur: number, curve: (x: number) => number) =>
  interpolate(t, [from, from + dur], [0, 1], { easing: curve, extrapolateLeft: "clamp", extrapolateRight: "clamp" });

/** Top-down car facing left (toward the garage), centred on (0, 0). */
const Car: React.FC<{ len: number; wid: number; colour: string; label: string; outline?: string }> = ({
  len, wid, colour, label, outline,
}) => {
  const wheelL = len * 0.17, wheelW = wid * 0.17;
  return (
    <g>
      {[-1, 1].flatMap((sx) => [-1, 1].map((sy) => (
        <rect key={`${sx}${sy}`} x={sx * len * 0.3 - wheelL / 2} y={sy * (wid / 2) - wheelW / 2} width={wheelL} height={wheelW}
          rx={4} fill="#0B0B0B" />
      )))}
      <rect x={-len / 2} y={-wid / 2} width={len} height={wid} rx={wid * 0.3} fill={colour}
        stroke={outline ?? "none"} strokeWidth={outline ? 9 : 0} />
      <rect x={-len / 2 + len * 0.17} y={-wid / 2 + wid * 0.13} width={len * 0.15} height={wid * 0.74} rx={8}
        fill="#0B0B0B" opacity={0.55} />
      <rect x={len / 2 - len * 0.2} y={-wid / 2 + wid * 0.17} width={len * 0.09} height={wid * 0.66} rx={6}
        fill="#0B0B0B" opacity={0.45} />
      <rect x={-len / 2 + len * 0.34} y={-wid / 2 + wid * 0.13} width={len * 0.44} height={wid * 0.74} rx={10}
        fill="#FFFFFF" opacity={0.14} />
      {[-1, 1].map((sy) => <circle key={sy} cx={-len / 2 + 9} cy={sy * wid * 0.3} r={7} fill="#FFF6C2" />)}
      {label ? (
        <text x={len * 0.06} y={0} textAnchor="middle" dominantBaseline="central" fontFamily={theme.font}
          fontWeight={900} fontSize={Math.min(46, wid * 0.42)} fill="#0B0B0B">{label}</text>
      ) : null}
    </g>
  );
};

export const StackGraphic: React.FC<{ spec: StackSpec; offset: number; len: number }> = ({ spec, offset, len }) => {
  const { t } = useTime(offset);
  const g = theme.graphics;
  const fmt = useFormatTheme();
  const H = fmt.layout.flow.viewH; // the card's drawing height in this format
  const W = VIEW.w;
  const cars = spec.style === "cars";
  const tokens = spec.input ?? [];
  const s = stackState(spec.ops, t);

  // Lane: bottom of the stack on the left, open end (top) on the right.
  const laneY = tokens.length ? H * 0.68 : H * 0.5;
  const laneH = Math.min(cars ? 170 : 150, H * (cars ? 0.38 : 0.32));
  const laneLeft = cars ? 150 : 60;
  const laneRight = cars ? 830 : 940;
  const gap = cars ? 28 : 16;
  const cap = Math.max(s.capacity, 3);
  const itemW = Math.min(cars ? 200 : 190, (laneRight - laneLeft - gap * (cap + 1)) / cap);
  const itemH = cars ? laneH * 0.6 : laneH * 0.72;
  const slotX = (k: number) => laneLeft + gap + k * (itemW + gap) + itemW / 2;
  const offstage = W + itemW; // enter from / leave to beyond the right edge (the street)

  const lastPop = Math.max(-Infinity, ...s.items.map((it) => it.poppedAt ?? -Infinity));
  const stuck = s.blocked && s.blocked.at > lastPop ? s.blocked : undefined;

  const xOf = (it: StackItem) => {
    let x = lerp(offstage, slotX(it.slot), ease(t, it.pushedAt, ENTER, Easing.out(Easing.cubic)));
    if (it.poppedAt !== undefined) x = lerp(x, offstage, ease(t, it.poppedAt, EXIT, Easing.in(Easing.cubic)));
    if (s.blocked) {
      // The stuck item lurches toward the open end, hits the one in front, and shudders to a stop;
      // the one it hit jolts.
      const d = t - s.blocked.at;
      if (d >= 0 && d < 1.2) {
        const hit = 0.18, reach = gap - 2;
        if (it.slot === s.blocked.slot) x += d < hit ? reach * (d / hit) ** 2 : reach * Math.exp(-(d - hit) * 9) * Math.cos((d - hit) * 35);
        if (it.slot === s.blocked.slot + 1 && d >= hit) x += 8 * Math.exp(-(d - hit) * 10) * Math.sin((d - hit) * 50);
      }
    }
    return x;
  };
  const visible = s.items.filter((it) => it.poppedAt === undefined || t - it.poppedAt < EXIT);
  const carColours = [g.kinds.client, g.kinds.server, g.kinds.db, g.kinds.queue];
  const live = s.items.filter((it) => it.poppedAt === undefined);
  const top = live[live.length - 1];

  // Input row (e.g. brackets): read left to right, consumed tokens dim, the cursor's token lights up.
  const tokW = Math.min(96, (W - 120) / Math.max(tokens.length, 1) - 14);
  const tokX = (i: number) => W / 2 + (i - (tokens.length - 1) / 2) * (tokW + 14);
  const tokY = H * 0.18;

  return (
    <GraphicCard title={spec.title} len={len} viewH={H}>
      {cars ? (
        <g>
          <rect x={laneRight} y={0} width={W - laneRight} height={H} fill="#1A1E23" />
          {Array.from({ length: Math.ceil(H / 70) }, (_, k) => (
            <rect key={k} x={(laneRight + W) / 2 - 4} y={k * 70 + 15} width={8} height={40} rx={4} fill="#3E4C59" />
          ))}
          <rect x={laneLeft} y={laneY - laneH / 2} width={laneRight - laneLeft} height={laneH} fill="#2A3038" />
          <line x1={laneLeft} y1={laneY - laneH / 2} x2={laneRight} y2={laneY - laneH / 2} stroke={g.edge} strokeWidth={5} />
          <line x1={laneLeft} y1={laneY + laneH / 2} x2={laneRight} y2={laneY + laneH / 2} stroke={g.edge} strokeWidth={5} />
          <rect x={24} y={laneY - laneH / 2 - 34} width={laneLeft - 24} height={laneH + 68} rx={14} fill={g.node}
            stroke={g.nodeStroke} strokeWidth={5} />
          <line x1={laneLeft} y1={laneY - laneH / 2} x2={laneLeft} y2={laneY + laneH / 2} stroke={g.kinds.plain} strokeWidth={10} />
          <text x={(24 + laneLeft) / 2} y={laneY} textAnchor="middle" dominantBaseline="central" fontFamily={theme.font}
            fontWeight={800} fontSize={26} fill={g.kinds.plain} transform={`rotate(-90 ${(24 + laneLeft) / 2} ${laneY})`}>GARAGE</text>
          <text x={(laneRight + W) / 2 + 40} y={laneY} textAnchor="middle" dominantBaseline="central" fontFamily={theme.font}
            fontWeight={800} fontSize={24} fill={g.edge} transform={`rotate(90 ${(laneRight + W) / 2 + 40} ${laneY})`}>STREET</text>
        </g>
      ) : (
        <g>
          <line x1={laneLeft} y1={laneY - laneH / 2} x2={laneRight} y2={laneY - laneH / 2} stroke={g.edge} strokeWidth={6} />
          <line x1={laneLeft} y1={laneY + laneH / 2} x2={laneRight} y2={laneY + laneH / 2} stroke={g.edge} strokeWidth={6} />
          <line x1={laneLeft} y1={laneY - laneH / 2} x2={laneLeft} y2={laneY + laneH / 2} stroke={g.edge} strokeWidth={10}
            strokeLinecap="round" />
        </g>
      )}

      {visible.map((it) => {
        const x = xOf(it);
        const lit = s.highlight === it.slot && it.poppedAt === undefined;
        const isStuck = stuck?.slot === it.slot && it.poppedAt === undefined;
        if (cars) {
          return (
            <g key={it.seq} transform={`translate(${x} ${laneY})`}>
              <Car len={itemW} wid={itemH} colour={carColours[it.seq % carColours.length]} label={it.label}
                outline={isStuck ? g.blocked : lit ? "#FFFFFF" : undefined} />
            </g>
          );
        }
        const font = Math.min(46, (itemW * 0.86) / (Math.max(1, it.label.length) * 0.66), itemH * 0.5);
        return (
          <Box key={it.seq} x={x} y={laneY} w={itemW} h={itemH} label={it.label} fontSize={font}
            fill={lit ? g.active : g.node} color={lit ? g.activeText : g.nodeText}
            stroke={isStuck ? g.blocked : lit ? g.active : g.kinds.plain} />
        );
      })}

      {stuck && t - stuck.at < STUCK_LABEL ? (
        <Label x={slotX(stuck.slot)} y={laneY - laneH / 2 - (cars ? 62 : 34)} text="STUCK" size={36} color={g.blocked} />
      ) : null}

      {!cars && top && t - top.pushedAt >= ENTER ? (() => {
        const x = xOf(top), y = laneY - itemH / 2 - 22;
        return (
          <g>
            <polygon points={`${x},${y} ${x - 16},${y - 22} ${x + 16},${y - 22}`} fill={g.pointer} />
            <Label x={x} y={y - 44} text="TOP" size={28} color={g.pointer} />
          </g>
        );
      })() : null}

      {tokens.map((tok, i) => {
        const active = i === s.cursor, done = s.cursor >= 0 && i < s.cursor;
        return (
          <g key={`tok${i}`} opacity={done ? 0.35 : 1}>
            <rect x={tokX(i) - tokW / 2} y={tokY - tokW / 2} width={tokW} height={tokW} rx={12}
              fill={active ? g.active : g.node} stroke={active ? g.active : g.nodeStroke} strokeWidth={5} />
            <text x={tokX(i)} y={tokY} textAnchor="middle" dominantBaseline="central" fontFamily={g.mono} fontWeight={700}
              fontSize={tokW * 0.62} fill={active ? g.activeText : g.nodeText}>{tok}</text>
          </g>
        );
      })}
      {s.cursor >= 0 && s.cursor < tokens.length ? (
        <polygon points={`${tokX(s.cursor)},${tokY + tokW / 2 + 8} ${tokX(s.cursor) - 14},${tokY + tokW / 2 + 28} ${tokX(s.cursor) + 14},${tokY + tokW / 2 + 28}`}
          fill={g.active} />
      ) : null}
    </GraphicCard>
  );
};
