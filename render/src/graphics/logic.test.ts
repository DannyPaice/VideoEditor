import { describe, expect, it } from "vitest";
import { arrayState, bstState, chipsState, codeState, flowState, layoutBst, layoutFlow, searchPath, SEARCH_STEP, stackState, togglesState, chipsFocus, codeFocus } from "./logic";

const ins = (value: number, at: number) => ({ op: "insert" as const, value, at });

describe("bst", () => {
  it("lays out by in-order rank and depth", () => {
    const { pos, edges } = layoutBst([8, 3, 10, 1, 6], 600, 0, 100);
    const xs = [1, 3, 6, 8, 10].map((v) => pos.get(v)!.x);
    expect([...xs].sort((a, b) => a - b)).toEqual(xs); // in-order => left to right
    expect(pos.get(8)!.y).toBe(0);
    expect(pos.get(6)!.y).toBe(200);
    expect(edges).toContainEqual([3, 6]);
  });

  it("replays inserts up to t and remembers the previous set for tweening", () => {
    const s = bstState([ins(8, 0), ins(3, 1), ins(10, 2)], 1.5);
    expect(s.values).toEqual([8, 3]);
    expect(s.before).toEqual([8]);
    expect(s.latestStructuralAt).toBe(1);
  });

  it("walks the search path one node per step and marks found", () => {
    const ops = [ins(8, 0), ins(3, 0.1), ins(6, 0.2), { op: "search" as const, value: 6, at: 1 }];
    expect(searchPath([8, 3, 6], 6)).toEqual([8, 3, 6]);
    expect(bstState(ops, 1).visiting).toEqual([8]);
    expect(bstState(ops, 1 + SEARCH_STEP).visiting).toEqual([8, 3]);
    const end = bstState(ops, 1 + 3 * SEARCH_STEP);
    expect(end.visiting).toEqual([8, 3, 6]);
    expect(end.found).toBe(6);
  });

  it("does not mark found when the value is absent", () => {
    const ops = [ins(8, 0), ins(3, 0.1), { op: "search" as const, value: 5, at: 1 }];
    expect(bstState(ops, 5).found).toBeUndefined();
  });
});

describe("array", () => {
  it("applies swaps in order and keeps marks/pointers", () => {
    const s = arrayState(3, [
      { op: "swap", i: 0, j: 2, at: 1, label: "" },
      { op: "mark", i: 2, at: 2, label: "" },
      { op: "pointer", i: 1, label: "mid", at: 3 },
      { op: "compare", i: 0, j: 1, at: 4, label: "" },
    ], 4);
    expect(s.order).toEqual([2, 1, 0]);
    expect(s.marked.has(2)).toBe(true);
    expect(s.pointers.get("mid")).toBe(1);
    expect(s.comparing).toEqual([0, 1]);
  });

  it("ignores out-of-range indices", () => {
    expect(arrayState(2, [{ op: "swap", i: 0, j: 9, at: 0, label: "" }], 1).order).toEqual([0, 1]);
  });
});

describe("code", () => {
  const lines = ["def f():", "    return 1"];
  it("hides typed lines until their op, then reveals progressively", () => {
    const ops = [{ op: "type" as const, lines: [1, 2], at: 1 }];
    expect(codeState(lines, ops, 0.5).visibleChars.get(1)).toBeUndefined();
    expect(codeState(lines, ops, 1.1).visibleChars.get(1)).toBe(4);
    expect(codeState(lines, ops, 5).visibleChars.get(2)).toBe(12);
  });
  it("shows everything with no type ops and tracks the latest highlight", () => {
    const s = codeState(lines, [{ op: "highlight", lines: [2], at: 0 }], 1);
    expect(s.visibleChars.get(1)).toBe(8);
    expect(s.highlighted).toEqual([2]);
  });
});

describe("flow", () => {
  const nodes = [
    { id: "c", label: "Client", kind: "client" as const },
    { id: "a", label: "API", kind: "server" as const },
    { id: "d", label: "DB", kind: "db" as const },
  ];
  const edges = [{ source: "c", target: "a", label: "" }, { source: "a", target: "d", label: "" }];
  it("puts BFS depth in columns", () => {
    const pos = layoutFlow(nodes, edges, 900, 600);
    expect(pos.get("c")!.x).toBeLessThan(pos.get("a")!.x);
    expect(pos.get("a")!.x).toBeLessThan(pos.get("d")!.x);
  });
  it("puts BFS depth in rows top-down and spreads a fan-out across the width", () => {
    const fan = [
      { id: "u", label: "You", kind: "client" as const },
      { id: "o", label: "Orchestrator", kind: "server" as const },
      { id: "a", label: "Agent 1", kind: "plain" as const },
      { id: "b", label: "Agent 2", kind: "plain" as const },
      { id: "c", label: "Agent 3", kind: "plain" as const },
    ];
    const fanEdges = ["a", "b", "c"].map((t) => ({ source: "o", target: t, label: "" }));
    const pos = layoutFlow(fan, [{ source: "u", target: "o", label: "" }, ...fanEdges], 1000, 480, "tb");
    expect(pos.get("u")!).toEqual({ x: 500, y: 80 });
    expect(pos.get("o")!).toEqual({ x: 500, y: 240 });
    expect(["a", "b", "c"].map((id) => pos.get(id)!.y)).toEqual([400, 400, 400]);
    expect(pos.get("a")!.x).toBeLessThan(pos.get("b")!.x);
    expect(pos.get("b")!.x).toBe(500);
  });
  it("defaults to left-to-right", () => {
    expect(layoutFlow(nodes, edges, 900, 600)).toEqual(layoutFlow(nodes, edges, 900, 600, "lr"));
  });
  it("reveals only named nodes when reveal ops exist", () => {
    const s = flowState(nodes, [{ op: "reveal", ids: ["c"], at: 1 }], 2);
    expect([...s.visible]).toEqual(["c"]);
  });
});

describe("stack", () => {
  const push = (label: string, at: number) => ({ op: "push" as const, label, at });
  const pop = (at: number) => ({ op: "pop" as const, at });
  const ops = [push("A", 1), push("B", 2), push("C", 3), pop(4), push("D", 5)];
  it("is last in, first out: pop removes the newest live item", () => {
    const s = stackState(ops, 4.5);
    expect(s.depth).toBe(2);
    expect(s.items.find((it) => it.label === "C")!.poppedAt).toBe(4);
    expect(s.items.filter((it) => it.poppedAt === undefined).map((it) => it.label)).toEqual(["A", "B"]);
  });
  it("reuses the freed slot and sizes for the deepest point of the whole graphic", () => {
    const early = stackState(ops, 1.5);
    expect(early.capacity).toBe(3); // known up front, so slots never resize mid-graphic
    expect(stackState(ops, 6).items.find((it) => it.label === "D")!.slot).toBe(2);
  });
  it("hides future pushes and pops", () => {
    const s = stackState(ops, 3.5);
    expect(s.items.map((it) => it.label)).toEqual(["A", "B", "C"]);
    expect(s.items.every((it) => it.poppedAt === undefined)).toBe(true);
  });
  it("ignores pops on an empty stack and blocked on a slot that isn't there", () => {
    const s = stackState([pop(1), push("A", 2), { op: "blocked" as const, i: 3, at: 3 }], 4);
    expect(s.depth).toBe(1);
    expect(s.blocked).toBeUndefined();
  });
  it("tracks blocked, highlight and cursor", () => {
    const s = stackState([push("A", 1), push("B", 2), { op: "blocked" as const, i: 0, at: 3 },
      { op: "highlight" as const, i: 1, at: 4 }, { op: "cursor" as const, i: 2, at: 5 }], 6);
    expect(s.blocked).toEqual({ slot: 0, at: 3 });
    expect(s.highlight).toBe(1);
    expect(s.cursor).toBe(2);
    expect(stackState([push("A", 1), { op: "highlight" as const, i: 0, at: 2 }, pop(3)], 4).highlight).toBe(-1);
  });
});

describe("chips", () => {
  const ops = [
    { op: "reveal" as const, i: 1, at: 2 },
    { op: "reveal" as const, i: 2, at: 4 },
    { op: "pulse" as const, i: 1, at: 5 },
  ];
  it("shows rows without a reveal from the start and the rest on their reveal", () => {
    const s = chipsState(3, ops, 3);
    expect(s.revealAt).toEqual([-Infinity, 2, Infinity]);
    expect(chipsState(3, ops, 4).revealAt[2]).toBe(4);
  });
  it("tracks the latest pulse per row", () => {
    expect(chipsState(3, ops, 4.9).pulseAt[1]).toBeUndefined();
    expect(chipsState(3, ops, 6).pulseAt[1]).toBe(5);
  });
});

describe("toggles", () => {
  const items = [{ highlight: false }, { highlight: true }, {}];
  it("switches items on and off at their op times", () => {
    const ops = [
      { op: "on" as const, i: 0, at: 1 },
      { op: "on" as const, i: 2, at: 2 },
      { op: "off" as const, i: 0, at: 3 },
    ];
    expect(togglesState(items, ops, 0.5).on).toEqual([false, false, false]);
    const s = togglesState(items, ops, 2.5);
    expect(s.on).toEqual([true, false, true]);
    expect(s.changedAt).toEqual([1, -Infinity, 2]);
    expect(togglesState(items, ops, 3).on[0]).toBe(false);
  });
  it("starts from the item flagged highlight and follows highlight ops; ignores bad indices", () => {
    expect(togglesState(items, [], 0).highlight).toBe(1);
    const ops = [{ op: "highlight" as const, i: 2, at: 1 }, { op: "on" as const, i: 9, at: 1 }];
    const s = togglesState(items, ops, 2);
    expect(s.highlight).toBe(2);
    expect(s.on).toEqual([false, false, false]);
  });
});

describe("focus", () => {
  const ops = [
    { op: "type" as const, lines: [1], at: 1 },
    { op: "type" as const, lines: [2, 3], at: 3 },
    { op: "highlight" as const, lines: [1], at: 6 },
    { op: "highlight" as const, lines: [], at: 8 },
  ];
  it("follows the latest step and lights everything on an empty highlight", () => {
    expect([0.5, 1.5, 3.5, 6.5, 8.5].map((t) => codeFocus(ops, t, 2))).toEqual([[], [1], [2, 3], [1], []]);
  });
  it("releases after the final step so a finished prompt is fully lit", () => {
    const typed = ops.slice(0, 2);
    expect(codeFocus(typed, 4.9, 2)).toEqual([2, 3]);
    expect(codeFocus(typed, 5.1, 2)).toEqual([]);
  });
  it("picks the chip row last revealed or pulsed", () => {
    const chips = [{ op: "reveal" as const, i: 0, at: 1 }, { op: "reveal" as const, i: 1, at: 2 }, { op: "pulse" as const, i: 0, at: 4 }];
    expect([0, 1.5, 2.5, 4.5, 7].map((t) => chipsFocus(2, chips, t, 2))).toEqual([-1, 0, 1, 0, -1]);
  });
});
