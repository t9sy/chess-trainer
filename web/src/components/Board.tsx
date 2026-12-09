import { useEffect, useRef } from "react";
import { Chessground } from "chessground";
import type { Api } from "chessground/api";
import type { DrawShape } from "chessground/draw";
import type { Key } from "chessground/types";
import { Chess, type Square } from "chess.js";
import "chessground/assets/chessground.base.css";
import "chessground/assets/chessground.brown.css";
import "chessground/assets/chessground.cburnett.css";
import { Badge } from "./Badge";
import type { Cls, Color } from "../types";

export interface Arrow { from: string; to: string; brush: "green" | "blue" | "red" | "yellow" | "paleGrey" }

interface Props {
  fen: string;
  orientation: Color;
  lastMove?: [string, string] | null;
  arrows?: Arrow[];
  badge?: { square: string; cls: Cls } | null;
  movable?: boolean; // Figuren ziehen erlaubt (Erkunden / Üben)
  onMove?: (uci: string) => void;
}

function destsFor(fen: string): Map<Key, Key[]> {
  const c = new Chess(fen);
  const dests = new Map<Key, Key[]>();
  for (const m of c.moves({ verbose: true })) {
    const arr = dests.get(m.from as Key) || [];
    arr.push(m.to as Key);
    dests.set(m.from as Key, arr);
  }
  return dests;
}

export function Board({ fen, orientation, lastMove, arrows = [], badge, movable = false, onMove }: Props) {
  const el = useRef<HTMLDivElement>(null);
  const cg = useRef<Api | null>(null);
  const onMoveRef = useRef(onMove);
  onMoveRef.current = onMove;

  useEffect(() => {
    if (!el.current) return;
    cg.current = Chessground(el.current, {
      coordinates: true,
      animation: { enabled: true, duration: 180 },
      highlight: { lastMove: true, check: true },
      draggable: { showGhost: true },
      drawable: { enabled: true, visible: true },
      premovable: { enabled: false },
    });
    return () => cg.current?.destroy();
  }, []);

  useEffect(() => {
    const api = cg.current;
    if (!api) return;
    const chess = new Chess(fen);
    const turn: Color = chess.turn() === "w" ? "white" : "black";
    api.set({
      fen,
      orientation,
      turnColor: turn,
      check: chess.inCheck() ? turn : false,
      lastMove: lastMove ? (lastMove as Key[]) : undefined,
      movable: movable
        ? {
            free: false,
            color: turn,
            dests: destsFor(fen),
            showDests: true,
            events: {
              after: (orig: Key, dest: Key) => {
                const piece = chess.get(orig as Square);
                const promo = piece?.type === "p" && (dest[1] === "8" || dest[1] === "1") ? "q" : "";
                onMoveRef.current?.(`${orig}${dest}${promo}`);
              },
            },
          }
        : { color: undefined, dests: new Map() },
    });
  }, [fen, orientation, lastMove?.[0], lastMove?.[1], movable]);

  useEffect(() => {
    const shapes: DrawShape[] = arrows.map((a) => ({ orig: a.from as Key, dest: a.to as Key, brush: a.brush }));
    cg.current?.setAutoShapes(shapes);
  }, [JSON.stringify(arrows)]);

  // Badge-Position (oben rechts im Zielfeld)
  let badgeStyle: React.CSSProperties | null = null;
  if (badge) {
    const f = badge.square.charCodeAt(0) - 97;
    const r = parseInt(badge.square[1], 10) - 1;
    const col = orientation === "white" ? f : 7 - f;
    const row = orientation === "white" ? 7 - r : r;
    // am rechten/oberen Rand nach innen schieben, damit das Badge nicht übersteht
    const dx = col === 7 ? 31 : 20;
    const dy = row === 0 ? 1 : -9;
    badgeStyle = { left: `calc(${(col + 1) * 12.5}% - ${dx}px)`, top: `calc(${row * 12.5}% + ${dy}px)` };
  }

  return (
    <div className="board-wrap">
      <div ref={el} className="cg-board" />
      {badge && badgeStyle && (
        <div className="board-badge" style={badgeStyle} key={badge.square + badge.cls}>
          <Badge cls={badge.cls} size={30} />
        </div>
      )}
    </div>
  );
}
