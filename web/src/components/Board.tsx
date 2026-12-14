import { useEffect, useRef, useState } from "react";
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

export interface Arrow { from: string; to?: string; brush: "green" | "blue" | "red" | "yellow" | "paleGrey" }

interface Props {
  fen: string;
  orientation: Color;
  lastMove?: [string, string] | null;
  arrows?: Arrow[];
  badge?: { square: string; cls: Cls } | null;
  movable?: boolean; // Figuren ziehen erlaubt (Erkunden / Üben / Kurse)
  askPromotion?: boolean; // Auswahlfenster bei Bauernumwandlung (z. B. Unterverwandlung in Kursen)
  snapTick?: number; // bei unveränderter FEN erhöhen, um einen abgelehnten Zug zurückzusetzen
  onMove?: (uci: string) => void;
}

const PROMO_PIECES: { role: "q" | "r" | "b" | "n"; white: string; black: string }[] = [
  { role: "q", white: "♕", black: "♛" },
  { role: "r", white: "♖", black: "♜" },
  { role: "b", white: "♗", black: "♝" },
  { role: "n", white: "♘", black: "♞" },
];

function destsFor(fen: string): Map<Key, Key[]> {
  const c = new Chess(fen);
  const dests = new Map<Key, Key[]>();
  for (const m of c.moves({ verbose: true })) {
    const arr = dests.get(m.from as Key) || [];
    if (!arr.includes(m.to as Key)) arr.push(m.to as Key);
    dests.set(m.from as Key, arr);
  }
  return dests;
}

export function Board({ fen, orientation, lastMove, arrows = [], badge, movable = false, askPromotion = false, snapTick = 0, onMove }: Props) {
  const el = useRef<HTMLDivElement>(null);
  const cg = useRef<Api | null>(null);
  const onMoveRef = useRef(onMove);
  onMoveRef.current = onMove;
  const askPromoRef = useRef(askPromotion);
  askPromoRef.current = askPromotion;
  const [pendingPromo, setPendingPromo] = useState<{ orig: Key; dest: Key; color: Color } | null>(null);
  const [resetTick, setResetTick] = useState(0);

  useEffect(() => {
    setPendingPromo(null);
  }, [fen]);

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
                const isPromo = piece?.type === "p" && (dest[1] === "8" || dest[1] === "1");
                if (isPromo && askPromoRef.current) {
                  setPendingPromo({ orig, dest, color: turn });
                  return;
                }
                const promo = isPromo ? "q" : "";
                onMoveRef.current?.(`${orig}${dest}${promo}`);
              },
            },
          }
        : { color: undefined, dests: new Map() },
    });
  }, [fen, orientation, lastMove?.[0], lastMove?.[1], movable, resetTick, snapTick]);

  useEffect(() => {
    const shapes: DrawShape[] = arrows.map((a) =>
      a.to && a.to !== a.from
        ? { orig: a.from as Key, dest: a.to as Key, brush: a.brush }
        : { orig: a.from as Key, brush: a.brush },
    );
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
      {pendingPromo && (
        <div className="promo-backdrop" onClick={() => { setPendingPromo(null); setResetTick((n) => n + 1); }}>
          <div className="promo-picker" onClick={(e) => e.stopPropagation()}>
            {PROMO_PIECES.map((p) => (
              <button
                key={p.role}
                className="promo-btn"
                onClick={() => {
                  const uci = `${pendingPromo.orig}${pendingPromo.dest}${p.role}`;
                  setPendingPromo(null);
                  onMoveRef.current?.(uci);
                }}
              >
                {pendingPromo.color === "white" ? p.white : p.black}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
