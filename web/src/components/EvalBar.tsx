import { fmtScore } from "../classes";
import type { Color } from "../types";

interface Props { win: number; cp: number; mate: number | null; orientation: Color; pending?: boolean }

export function EvalBar({ win, cp, mate, orientation, pending }: Props) {
  const whitePct = Math.max(2, Math.min(98, win));
  const whiteAhead = mate !== null ? mate > 0 || (mate === 0 && cp > 0) : cp >= 0;
  const text = fmtScore(Math.abs(cp), mate !== null ? Math.abs(mate) : null).replace("+", "");
  return (
    <div className={`evalbar ${orientation === "black" ? "flipped" : ""} ${pending ? "pending" : ""}`}>
      <div className="evalbar-white" style={{ height: `${whitePct}%` }} />
      <span className={`evalbar-text ${whiteAhead ? "on-white" : "on-black"}`}>{text}</span>
    </div>
  );
}
