// Pure state machines for the catalog graphics: (spec, time) -> what to draw. No React here,
// so layouts and op replay are unit-testable (logic.test.ts) and rendering stays deterministic.
import type { ArrayOp, BstOp, ChipsOp, CodeOp, FlowEdge, FlowNode, FlowOp, StackOp, TogglesOp } from "../edl.types";

export const SEARCH_STEP = 0.35; // seconds per node visited during a search / traverse

const byTime = <T extends { at: number }>(ops: T[]) => [...ops].sort((a, b) => a.at - b.at);
export const applied = <T extends { at: number }>(ops: T[], t: number) => byTime(ops).filter((o) => o.at <= t);

// ---------- BST ----------

type Tree = { value: number; left?: Tree; right?: Tree };

const insert = (root: Tree | undefined, v: number): Tree => {
  if (!root) return { value: v };
  if (v === root.value) return root;
  return v < root.value ? { ...root, left: insert(root.left, v) } : { ...root, right: insert(root.right, v) };
};

const build = (values: number[]) => values.reduce<Tree | undefined>((r, v) => insert(r, v), undefined);

export type Pos = { x: number; y: number };

// x = in-order rank (spread across width), y = depth. Classic, never overlaps.
export const layoutBst = (values: number[], width: number, top = 70, levelGap = 120) => {
  const pos = new Map<number, Pos>();
  const edges: [number, number][] = [];
  const order: { v: number; d: number }[] = [];
  const walk = (n: Tree | undefined, d: number) => {
    if (!n) return;
    walk(n.left, d + 1);
    order.push({ v: n.value, d });
    walk(n.right, d + 1);
    if (n.left) edges.push([n.value, n.left.value]);
    if (n.right) edges.push([n.value, n.right.value]);
  };
  walk(build(values), 0);
  order.forEach(({ v, d }, i) => pos.set(v, { x: ((i + 1) / (order.length + 1)) * width, y: top + d * levelGap }));
  return { pos, edges, maxDepth: Math.max(0, ...order.map((o) => o.d)) };
};

export const searchPath = (values: number[], target: number): number[] => {
  const path: number[] = [];
  let n = build(values);
  while (n) {
    path.push(n.value);
    if (target === n.value) break;
    n = target < n.value ? n.left : n.right;
  }
  return path;
};

export type BstState = {
  before: number[]; // values present before the latest structural op (for layout tweening)
  values: number[];
  latestStructuralAt: number;
  visiting: number[]; // search path nodes visited so far
  found?: number;
  highlighted: Set<number>;
};

export const bstState = (ops: BstOp[], t: number): BstState => {
  let values: number[] = [];
  let before: number[] = [];
  let latestStructuralAt = -Infinity;
  let search: BstOp | undefined;
  const highlighted = new Set<number>();
  for (const o of applied(ops, t)) {
    if (o.op === "insert" && !values.includes(o.value)) {
      before = values;
      values = [...values, o.value];
      latestStructuralAt = o.at;
      search = undefined;
    } else if (o.op === "remove") {
      before = values;
      values = values.filter((v) => v !== o.value);
      latestStructuralAt = o.at;
      highlighted.delete(o.value);
      search = undefined;
    } else if (o.op === "search") {
      search = o;
    } else if (o.op === "highlight") {
      highlighted.add(o.value);
    }
  }
  let visiting: number[] = [];
  let found: number | undefined;
  if (search) {
    const path = searchPath(values, search.value);
    const steps = Math.floor((t - search.at) / SEARCH_STEP) + 1;
    visiting = path.slice(0, Math.max(1, steps));
    if (steps >= path.length && path[path.length - 1] === search.value) found = search.value;
  }
  return { before, values, latestStructuralAt, visiting, found, highlighted };
};

// ---------- Array ----------

export type ArrayState = {
  order: number[]; // order[pos] = item id (original index)
  prevOrder: number[]; // before the latest swap, for tweening
  swapAt: number;
  comparing: number[]; // positions
  marked: Set<number>; // positions
  pointers: Map<string, number>; // label -> position
  splits: Set<number>; // gap after position
};

export const arrayState = (n: number, ops: ArrayOp[], t: number): ArrayState => {
  let order = Array.from({ length: n }, (_, i) => i);
  let prevOrder = order;
  let swapAt = -Infinity;
  let comparing: number[] = [];
  const marked = new Set<number>();
  const pointers = new Map<string, number>();
  const splits = new Set<number>();
  const ok = (i: number) => i >= 0 && i < n;
  for (const o of applied(ops, t)) {
    comparing = [];
    if (o.op === "swap" && ok(o.i) && o.j != null && ok(o.j)) {
      prevOrder = order;
      order = [...order];
      [order[o.i], order[o.j]] = [order[o.j], order[o.i]];
      swapAt = o.at;
    } else if (o.op === "compare" && ok(o.i)) {
      comparing = o.j != null && ok(o.j) ? [o.i, o.j] : [o.i];
    } else if (o.op === "mark" && ok(o.i)) {
      for (let k = o.i; k <= (o.j ?? o.i); k++) if (ok(k)) marked.add(k);
    } else if (o.op === "pointer") {
      if (ok(o.i)) pointers.set(o.label || "i", o.i);
      else pointers.delete(o.label || "i");
    } else if (o.op === "split" && ok(o.i)) {
      splits.has(o.i) ? splits.delete(o.i) : splits.add(o.i);
    }
  }
  return { order, prevOrder, swapAt, comparing, marked, pointers, splits };
};

// ---------- Code ----------

export const TYPE_CHARS_PER_SEC = 40;
export const MAX_TYPE_SECONDS = 2.5; // long snippets type faster so they never crawl

export type CodeState = { visibleChars: Map<number, number>; highlighted: number[] };

// Lines named in a "type" op stay hidden until it fires; with no type ops, all code is visible.
export const codeState = (lines: string[], ops: CodeOp[], t: number): CodeState => {
  const typeOps = ops.filter((o) => o.op === "type");
  const visibleChars = new Map<number, number>();
  if (!typeOps.length) lines.forEach((l, i) => visibleChars.set(i + 1, l.length));
  for (const o of typeOps) {
    if (t < o.at) continue;
    const total = o.lines.reduce((n, ln) => n + Math.max(lines[ln - 1]?.length ?? 0, 1), 0);
    let budget = (t - o.at) * Math.max(TYPE_CHARS_PER_SEC, total / MAX_TYPE_SECONDS);
    for (const ln of [...o.lines].sort((a, b) => a - b)) {
      const len = lines[ln - 1]?.length ?? 0;
      const shown = Math.max(0, Math.min(len, budget));
      visibleChars.set(ln, Math.floor(shown));
      budget -= Math.max(len, 1);
    }
  }
  const hl = applied(ops.filter((o) => o.op === "highlight"), t).pop();
  return { visibleChars, highlighted: hl?.lines ?? [] };
};

/**
 * Lines being talked about: those of the latest step (typing or highlight), or none (everything lit) before the
 * first step, after a highlight of no lines, and `release` seconds after the final step.
 */
export const codeFocus = (ops: CodeOp[], t: number, release: number): number[] => {
  const latest = applied(ops, t).pop();
  if (!latest) return [];
  const isLast = !ops.some((o) => o.at > latest.at);
  return isLast && t > latest.at + release ? [] : latest.lines;
};

// ---------- Flow ----------

// Layered by BFS depth from the first node (unreachable nodes go in layer 0): layers are columns
// left-to-right ("lr") or rows top-down ("tb"), with each layer's nodes spread evenly across it.
export const layoutFlow = (
  nodes: FlowNode[], edges: FlowEdge[], width: number, height: number, direction: "lr" | "tb" = "lr",
) => {
  const depth = new Map<string, number>();
  if (nodes.length) {
    depth.set(nodes[0].id, 0);
    const queue = [nodes[0].id];
    while (queue.length) {
      const id = queue.shift()!;
      for (const e of edges) {
        const next = e.source === id ? e.target : e.target === id ? e.source : undefined;
        if (next && !depth.has(next)) {
          depth.set(next, depth.get(id)! + 1);
          queue.push(next);
        }
      }
    }
  }
  nodes.forEach((n) => depth.has(n.id) || depth.set(n.id, 0));
  const cols = new Map<number, string[]>();
  nodes.forEach((n) => cols.set(depth.get(n.id)!, [...(cols.get(depth.get(n.id)!) ?? []), n.id]));
  const nCols = Math.max(...cols.keys(), 0) + 1;
  const pos = new Map<string, Pos>();
  cols.forEach((ids, c) =>
    ids.forEach((id, r) => {
      const along = (c + 0.5) / nCols, across = (r + 0.5) / ids.length;
      pos.set(id, direction === "tb" ? { x: across * width, y: along * height } : { x: along * width, y: across * height });
    }),
  );
  return pos;
};

export type FlowState = {
  visible: Set<string>; // node ids
  revealAt: Map<string, number>;
  pulses: Map<string, number>; // id -> time of latest pulse
  traverse?: { path: string[]; at: number };
};

export const flowState = (nodes: FlowNode[], ops: FlowOp[], t: number): FlowState => {
  const hasReveal = ops.some((o) => o.op === "reveal");
  const visible = new Set<string>(hasReveal ? [] : nodes.map((n) => n.id));
  const revealAt = new Map<string, number>();
  const pulses = new Map<string, number>();
  let traverse: FlowState["traverse"];
  for (const o of applied(ops, t)) {
    if (o.op === "reveal") o.ids.forEach((id) => (visible.add(id), revealAt.set(id, o.at)));
    if (o.op === "pulse") o.ids.forEach((id) => pulses.set(id, o.at));
    if (o.op === "traverse") traverse = { path: o.ids, at: o.at };
  }
  return { visible, revealAt, pulses, traverse };
};

// ---------- Stack ----------

export type StackItem = {
  label: string;
  slot: number; // position from the bottom; fixed while live, since only the top ever leaves
  seq: number; // push order across the whole graphic (stable colours)
  pushedAt: number;
  poppedAt?: number;
};

export type StackState = {
  items: StackItem[]; // everything pushed so far, including popped items (they animate out)
  depth: number; // live items
  capacity: number; // deepest the stack gets over the whole graphic, so slot sizes never change
  highlight: number; // slot, -1 for none
  cursor: number; // input token, -1 for none
  blocked?: { slot: number; at: number };
};

const replayStack = (ops: StackOp[]) => {
  const items: StackItem[] = [];
  const live: StackItem[] = [];
  let capacity = 0;
  const events: { at: number; o: StackOp; item?: StackItem }[] = [];
  for (const o of byTime(ops)) {
    if (o.op === "push") {
      const item: StackItem = { label: o.label ?? "", slot: live.length, seq: items.length, pushedAt: o.at };
      items.push(item);
      live.push(item);
      capacity = Math.max(capacity, live.length);
      events.push({ at: o.at, o, item });
    } else if (o.op === "pop") {
      const item = live.pop(); // popping an empty stack is a no-op
      if (item) item.poppedAt = o.at;
      events.push({ at: o.at, o, item });
    } else {
      events.push({ at: o.at, o });
    }
  }
  return { items, capacity, events };
};

export const stackState = (ops: StackOp[], t: number): StackState => {
  const { items, capacity, events } = replayStack(ops);
  let depth = 0, highlight = -1, cursor = -1;
  let blocked: StackState["blocked"];
  for (const { at, o } of events) {
    if (at > t) break;
    if (o.op === "push") depth++;
    else if (o.op === "pop") depth = Math.max(0, depth - 1);
    else if (o.op === "highlight") highlight = o.i ?? -1;
    else if (o.op === "cursor") cursor = o.i ?? -1;
    else if (o.op === "blocked" && o.i != null && o.i >= 0 && o.i < depth) blocked = { slot: o.i, at };
  }
  return {
    items: items
      .filter((it) => it.pushedAt <= t)
      .map((it) => (it.poppedAt !== undefined && it.poppedAt > t ? { ...it, poppedAt: undefined } : it)),
    depth,
    capacity,
    highlight: highlight < depth ? highlight : -1,
    cursor,
    blocked,
  };
};

// ---------- Chips ----------

export type ChipsState = {
  revealAt: number[]; // per row; -Infinity = on screen from the start, Infinity = not yet revealed
  pulseAt: (number | undefined)[]; // per row: latest pulse so far
};

/** Rows with no reveal op are on screen from the start; the rest appear on their first reveal. */
export const chipsState = (rows: number, ops: ChipsOp[], t: number): ChipsState => {
  const revealAt = Array.from({ length: rows }, (_, i) => {
    const r = ops.filter((o) => o.op === "reveal" && o.i === i).map((o) => o.at);
    if (!r.length) return -Infinity;
    const first = Math.min(...r);
    return first <= t ? first : Infinity;
  });
  const pulseAt: (number | undefined)[] = Array.from({ length: rows }, () => undefined);
  for (const o of applied(ops, t)) if (o.op === "pulse" && o.i >= 0 && o.i < rows) pulseAt[o.i] = o.at;
  return { revealAt, pulseAt };
};

/** The chip row last revealed or pulsed, or -1 (all equal) before any step and `release` seconds after the last. */
export const chipsFocus = (rows: number, ops: ChipsOp[], t: number, release: number): number => {
  const latest = applied(ops.filter((o) => o.i >= 0 && o.i < rows), t).pop();
  if (!latest) return -1;
  const isLast = !ops.some((o) => o.at > latest.at);
  return isLast && t > latest.at + release ? -1 : latest.i;
};

// ---------- Toggles ----------

export type TogglesState = {
  on: boolean[];
  changedAt: number[]; // per item: time of its latest switch, -Infinity if never switched
  highlight: number; // item index, -1 for none
};

export const togglesState = (items: { highlight?: boolean }[], ops: TogglesOp[], t: number): TogglesState => {
  const on = items.map(() => false);
  const changedAt = items.map(() => -Infinity);
  let highlight = items.findIndex((it) => it.highlight);
  for (const o of applied(ops, t)) {
    if (o.i < 0 || o.i >= items.length) continue;
    if (o.op === "highlight") highlight = o.i;
    else if ((o.op === "on") !== on[o.i]) {
      on[o.i] = o.op === "on";
      changedAt[o.i] = o.at;
    }
  }
  return { on, changedAt, highlight };
};
