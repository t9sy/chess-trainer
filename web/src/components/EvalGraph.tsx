import { useRef, useState } from "react";
import { CLS } from "../classes";
import type { MoveInfo, Position } from "../types";

interface Props {
  positions: Position[];
  moves: MoveInfo[];
  ply: number;
  onSelect: (ply: number) => void;
}

const W = 400;
const H = 96;

export function EvalGraph({ positions, moves, ply, onSelect }: Props) {
  const ref = useRef<SVGSVGElement>(null);
  const [hover, setHover] = useState<number | null>(null);
  const n = positions.length - 1;
  if (n < 1) return null;
  const x = (i: number) => (i / n) * W;
  const y = (win: number) => H - (win / 100) * H;

  const pts = positions.map((p, i) => `${x(i).toFixed(1)},${y(p.win).toFixed(1)}`).join(" ");
  const area = `0,${H} ${pts} ${W},${H}`;

  const plyFromEvent = (e: React.MouseEvent) => {
    const r = ref.current!.getBoundingClientRect();
    return Math.max(0, Math.min(n, Math.round(((e.clientX - r.left) / r.width) * n)));
  };

  const marks = moves.filter((m) => ["blunder", "mistake", "miss", "brilliant", "great"].includes(m.cls));
  return (
    <svg
      ref={ref}
      className="evalgraph"
      viewBox={`0 0 ${W} ${H}`}
      preserveAspectRatio="none"
      onClick={(e) => onSelect(plyFromEvent(e))}
      onMouseMove={(e) => setHover(plyFromEvent(e))}
      onMouseLeave={() => setHover(null)}
    >
      <rect x={0} y={0} width={W} height={H} className="eg-bg" />
      <polygon points={area} className="eg-white" />
      <line x1={0} x2={W} y1={H / 2} y2={H / 2} className="eg-mid" />
      {hover !== null && <line x1={x(hover)} x2={x(hover)} y1={0} y2={H} className="eg-hover" />}
      <line x1={x(ply)} x2={x(ply)} y1={0} y2={H} className="eg-cursor" />
      {marks.map((m) => (
        <circle key={m.ply} cx={x(m.ply)} cy={y(positions[m.ply].win)} r={3.2}
          fill={CLS[m.cls].color} stroke="#1a1917" strokeWidth={1} vectorEffect="non-scaling-stroke" />
      ))}
    </svg>
  );
}
