// Timing for kinetic titles: each word of the title appears when the speaker says it.
import type { Word } from "../../edl.types";

export type KineticWord = { text: string; accent: boolean; line: number; at: number; end: number };

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "");

/** `*phrase*` marks accented words and `\n` breaks lines. Words are matched in order to speech inside [from, to];
 * a word that was never said appears with the one before it. */
export const kineticWords = (content: string, spoken: Word[], from: number, to: number): KineticWord[] => {
  const inside = spoken.filter((w) => w.start >= from - 0.1 && w.start < to);
  const out: KineticWord[] = [];
  let next = 0;
  let accent = false;
  content.split("\n").forEach((line, li) => {
    for (const token of line.split(/\s+/).filter(Boolean)) {
      if (token.startsWith("*")) accent = true;
      const marked = accent;
      if (/\*[.,!?]*$/.test(token)) accent = false;
      const text = token.replace(/\*/g, "");
      const hit = inside.findIndex((w, i) => i >= next && norm(w.text) === norm(text));
      const prev = out[out.length - 1];
      if (hit >= 0) next = hit + 1;
      out.push({ text, accent: marked, line: li, at: hit >= 0 ? inside[hit].start : prev?.at ?? from,
        end: hit >= 0 ? inside[hit].end : prev?.end ?? from });
    }
  });
  return out;
};

/** Consecutive words sharing a line and a style form one row of the title. */
export const kineticRows = (words: KineticWord[]): KineticWord[][] =>
  words.reduce<KineticWord[][]>((rows, w) => {
    const row = rows[rows.length - 1];
    if (row && row[0].line === w.line && row[0].accent === w.accent) row.push(w);
    else rows.push([w]);
    return rows;
  }, []);
