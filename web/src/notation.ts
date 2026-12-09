import { Chess } from "chess.js";

const FIG: Record<string, string> = { K: "♔", Q: "♕", R: "♖", B: "♗", N: "♘" };

/** SAN mit Figurensymbolen: Nf3 -> ♘f3 */
export function fig(san: string): string {
  return san.replace(/^[KQRBN]/, (c) => FIG[c]).replace(/=([QRBN])/, (_, c) => "=" + FIG[c]);
}

/** Wendet UCI-Züge auf eine FEN an. Gibt FEN + SAN-Liste zurück. */
export function playUci(fen: string, ucis: string[]): { fen: string; sans: string[] } {
  const c = new Chess(fen);
  const sans: string[] = [];
  for (const u of ucis) {
    try {
      const m = c.move({ from: u.slice(0, 2), to: u.slice(2, 4), promotion: u[4] || undefined });
      sans.push(m.san);
    } catch {
      break;
    }
  }
  return { fen: c.fen(), sans };
}

export interface ParsedGame {
  startFen: string;
  fens: string[];   // fens[0] = Start, fens[i] = nach Zug i
  sans: string[];
  ucis: string[];
  headers: Record<string, string>;
}

export function parsePgn(pgn: string): ParsedGame {
  const c = new Chess();
  c.loadPgn(pgn);
  const headers = c.getHeaders() as Record<string, string>;
  const hist = c.history({ verbose: true });
  const startFen = headers.FEN || (hist.length ? hist[0].before : c.fen());
  const fens = [startFen, ...hist.map((m) => m.after)];
  return {
    startFen,
    fens,
    sans: hist.map((m) => m.san),
    ucis: hist.map((m) => m.from + m.to + (m.promotion || "")),
    headers,
  };
}
