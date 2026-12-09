import type { ReactNode } from "react";
import { t, tr } from "./i18n";
import type { Cls } from "./types";

export interface ClsMeta {
  symbol: string; // Text im Badge; "star" | "check" | "book" = Icon
  color: string;
}

export const CLS: Record<Cls, ClsMeta> = {
  brilliant: { symbol: "!!", color: "#1fb5a3" },
  great: { symbol: "!", color: "#5a8fc0" },
  best: { symbol: "star", color: "#7fb43f" },
  excellent: { symbol: "check2", color: "#8ab55a" },
  good: { symbol: "check", color: "#8fa682" },
  book: { symbol: "book", color: "#a5845e" },
  inaccuracy: { symbol: "?!", color: "#f0bf2b" },
  mistake: { symbol: "?", color: "#f58e3c" },
  miss: { symbol: "✕", color: "#ef6a5b" },
  blunder: { symbol: "??", color: "#e2392d" },
};

/** Name der Klasse in der aktuellen Sprache ("Patzer", "Blunder" …). */
export const clsLabel = (c: Cls) => t(`cls.${c}`);
/** Satz mit dem Zug als Platzhalter: "♘f3 ist ein Patzer". */
export const clsSentence = (c: Cls, san: ReactNode) => tr(`cls.${c}.s`, { san });

export const CLS_ORDER: Cls[] = [
  "brilliant", "great", "best", "excellent", "good", "book", "inaccuracy", "mistake", "miss", "blunder",
];

export const BAD: Cls[] = ["inaccuracy", "mistake", "miss", "blunder"];
export const PRACTICE: Cls[] = ["mistake", "miss", "blunder"];

export const PHASES = ["opening", "middlegame", "endgame"] as const;

export function fmtScore(cp: number, mate: number | null): string {
  if (mate !== null && mate !== undefined) {
    if (mate === 0) return "#";
    return mate > 0 ? `M${mate}` : `-M${-mate}`;
  }
  const v = cp / 100;
  return (v > 0 ? "+" : "") + v.toFixed(Math.abs(v) >= 10 ? 0 : 1);
}

export function moveNumber(ply: number, color: "white" | "black"): string {
  const n = Math.ceil(ply / 2);
  return color === "white" ? `${n}.` : `${n}…`;
}
