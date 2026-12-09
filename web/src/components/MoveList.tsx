import { useEffect, useRef } from "react";
import { Badge } from "./Badge";
import { fig } from "../notation";
import type { MoveInfo } from "../types";

interface Props {
  sans: string[];            // alle Züge der Partie (auch ohne Analyse)
  moves?: MoveInfo[];        // Analyse (optional)
  startPly: number;          // 0 = Weiß beginnt, 1 = Schwarz beginnt (FEN-Partien)
  ply: number;
  onSelect: (ply: number) => void;
}

export function MoveList({ sans, moves, startPly, ply, onSelect }: Props) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = box.current?.querySelector(".mv.active") as HTMLElement | null;
    if (el && box.current) {
      const b = box.current.getBoundingClientRect();
      const r = el.getBoundingClientRect();
      if (r.top < b.top || r.bottom > b.bottom) el.scrollIntoView({ block: "center" });
    }
  }, [ply]);

  const rows: { num: number; w?: number; b?: number }[] = [];
  sans.forEach((_, i) => {
    const abs = i + startPly; // 0-basiert, gerade = Weiß
    const num = Math.floor(abs / 2) + 1;
    if (abs % 2 === 0) rows.push({ num, w: i + 1 });
    else {
      if (!rows.length || rows[rows.length - 1].num !== num) rows.push({ num });
      rows[rows.length - 1].b = i + 1;
    }
  });

  const cell = (p?: number) => {
    if (p === undefined) return <span className="mv empty" />;
    const m = moves?.[p - 1];
    return (
      <button className={`mv ${ply === p ? "active" : ""} ${m ? "cls-" + m.cls : ""}`} onClick={() => onSelect(p)}>
        {m && <Badge cls={m.cls} size={16} />}
        <span className="san">{fig(sans[p - 1])}</span>
      </button>
    );
  };

  return (
    <div className="movelist" ref={box}>
      {rows.map((r) => (
        <div className="mrow" key={r.num}>
          <span className="mnum">{r.num}.</span>
          {cell(r.w)}
          {cell(r.b)}
        </div>
      ))}
    </div>
  );
}
