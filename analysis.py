"""Partieanalyse wie ein "Game Review": Stockfish bewertet jede Stellung, jeder Zug wird
klassifiziert, Genauigkeit und Phasen-Bewertung werden berechnet.

Klassen (Schluessel -> Anzeige im Frontend):
  brilliant  Brillant      Opfer, das trotzdem (fast) bester Zug ist
  great      Großartig     einziger guter Zug in einer kritischen Stellung
  best       Bester Zug
  excellent  Exzellent     < 2 % Gewinnchance verloren
  good       Gut           < 5 %
  book       Buchzug       Eröffnungstheorie
  inaccuracy Ungenauigkeit < 10 %
  mistake    Fehler        < 20 %
  miss       Verpasst      Gegner hat gepatzt, Chance nicht genutzt
  blunder    Patzer        >= 20 %
Die Schwellen folgen der "expected points"-Skala, die chess.com veroeffentlicht hat.
Gewinnchance und Genauigkeit nutzen die offenen Formeln von lichess.
"""
from __future__ import annotations

from collections.abc import Callable
import gzip
import io
import json
import math
import os
import statistics
import subprocess
import sys
from typing import Any

import chess
import chess.engine
import chess.pgn

import config
import i18n
MATE = 100000
PRESETS = {"fast": 12, "normal": 16, "deep": 20}      # Suchtiefe
VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}

_openings = None


def openings() -> dict:
    global _openings
    if _openings is None:
        with gzip.open(os.path.join(config.DATA_DIR, "openings.json.gz"), "rt", encoding="utf-8") as f:
            _openings = json.load(f)
    return _openings


# ---------------------------------------------------------------- Formeln
def win_percent(cp: int) -> float:
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def move_accuracy(win_before: float, win_after: float) -> float:
    """lichess: Genauigkeit eines Zugs aus dem Verlust an Gewinnchance (Sicht des Ziehenden)."""
    acc = 103.1668 * math.exp(-0.04354 * max(0.0, win_before - win_after)) - 3.1669 + 1
    return max(0.0, min(100.0, acc))


def game_accuracy(wins_white: list[float], move_accs: list[tuple[bool, float]]) -> dict[str, float | None]:
    """lichess-Verfahren: Mittel aus volatilitaetsgewichtetem und harmonischem Mittel."""
    n = len(move_accs)
    out: dict[str, float | None] = {}
    if n == 0:
        return {"white": None, "black": None}
    win = max(2, min(8, n // 10))
    weights = []
    for i in range(n):
        lo = max(0, min(i, len(wins_white) - win))
        window = wins_white[lo:lo + win]
        sd = statistics.pstdev(window) if len(window) > 1 else 0
        weights.append(max(0.5, min(12.0, sd)))
    for color, key in ((chess.WHITE, "white"), (chess.BLACK, "black")):
        items = [(a, w) for (c, a), w in zip(move_accs, weights, strict=True) if c == color]
        if not items:
            out[key] = None
            continue
        wmean = sum(a * w for a, w in items) / sum(w for _, w in items)
        hmean = len(items) / sum(1 / max(a, 1.0) for a, _ in items)
        out[key] = round((wmean + hmean) / 2, 1)
    return out


# ---------------------------------------------------------------- Heuristiken
def _value(p: chess.Piece | None) -> int:
    return VALUES[p.piece_type] if p else 0


def is_sacrifice(before: chess.Board, move: chess.Move) -> bool:
    """Grobe Opfer-Erkennung: Die gezogene Figur kann mit Materialverlust (>= 2) geschlagen werden."""
    piece = before.piece_at(move.from_square)
    if piece is None or piece.piece_type in (chess.PAWN, chess.KING):
        return False
    captured = 1 if before.is_en_passant(move) else _value(before.piece_at(move.to_square))
    moved = VALUES[move.promotion] if move.promotion else VALUES[piece.piece_type]
    after = before.copy(stack=False)
    after.push(move)
    if after.is_checkmate():
        return False
    attackers = after.attackers(not piece.color, move.to_square)
    if not attackers:
        return False
    min_att = min(_value(after.piece_at(s)) for s in attackers)
    if after.attackers(piece.color, move.to_square):
        loss = moved - captured - min_att if min_att < moved else 0
    else:
        loss = moved - captured
    return loss >= 2


def is_recapture(before: chess.Board, move: chess.Move) -> bool:
    if not before.move_stack:
        return False
    return before.is_capture(move) and before.peek().to_square == move.to_square and \
        before.peek() is not None


def phase_of(board: chess.Board, ply: int, in_book: bool) -> str:
    npm = sum(VALUES[p.piece_type] for p in board.piece_map().values()
              if p.piece_type not in (chess.PAWN, chess.KING))
    if npm <= 26 or (not board.pieces(chess.QUEEN, chess.WHITE) and not board.pieces(chess.QUEEN, chess.BLACK)
                     and npm <= 32):
        return "endgame"
    if in_book or ply < 20:
        return "opening"
    return "middlegame"


def classify(loss: float, played_is_best: bool) -> str:
    if played_is_best or loss <= 0.3:
        return "best"
    if loss < 2:
        return "excellent"
    if loss < 5:
        return "good"
    if loss < 10:
        return "inaccuracy"
    if loss < 20:
        return "mistake"
    return "blunder"


# ---------------------------------------------------------------- Engine
def _popen(path: str) -> chess.engine.SimpleEngine:
    kw: dict[str, Any] = {}
    if sys.platform == "win32":
        kw["creationflags"] = subprocess.CREATE_NO_WINDOW
    return chess.engine.SimpleEngine.popen_uci(path, **kw)


def _score_cp(score: chess.engine.PovScore) -> tuple[int, int | None]:
    w = score.white()
    return w.score(mate_score=MATE), w.mate()


def eval_position(engine, board: chess.Board, limit: chess.engine.Limit, multipv: int = 3) -> dict:
    if board.is_game_over():
        res = board.result()
        cp = {"1-0": MATE, "0-1": -MATE}.get(res, 0)
        mate = 0 if board.is_checkmate() else None
        return {"cp": cp, "mate": mate, "lines": [], "depth": 0}
    infos = engine.analyse(board, limit, multipv=multipv)
    lines = []
    for info in infos:
        pv = info.get("pv") or []
        if not pv:
            continue
        cp, mate = _score_cp(info["score"])
        b = board.copy(stack=False)
        san = []
        for m in pv[:10]:
            san.append(b.san(m))
            b.push(m)
        lines.append({"uci": pv[0].uci(), "san": san[0], "cp": cp, "mate": mate,
                      "pv_san": san, "pv_uci": [m.uci() for m in pv[:10]]})
    top = lines[0] if lines else {"cp": 0, "mate": None}
    return {"cp": top["cp"], "mate": top["mate"], "lines": lines,
            "depth": max((i.get("depth", 0) for i in infos), default=0)}


# ---------------------------------------------------------------- Hauptfunktion
def validate_pgn(pgn_text: str) -> chess.pgn.Game:
    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None or (not list(game.mainline_moves()) and "FEN" not in game.headers):
        raise ValueError(i18n.t("err.no_pgn"))
    if game.errors:
        raise ValueError(i18n.t("err.illegal_move", move=game.errors[0]))
    return game


def analyse_game(pgn_text: str, engine_path: str, preset: str = "normal", threads: int = 2,
                 hash_mb: int = 256, progress: Callable[[float], None] | None = None,
                 should_stop: Callable[[], bool] | None = None) -> dict:
    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None:
        raise ValueError(i18n.t("err.bad_pgn"))
    if game.errors:
        raise ValueError(i18n.t("err.illegal_move", move=game.errors[0]))
    board = game.board()
    moves = list(game.mainline_moves())
    depth = PRESETS.get(preset, 16)
    limit = chess.engine.Limit(depth=depth)

    engine = _popen(engine_path)
    try:
        engine.configure({k: v for k, v in {"Threads": threads, "Hash": hash_mb}.items() if k in engine.options})
        boards = [board.copy()]
        for m in moves:
            board.push(m)
            boards.append(board.copy())
        positions = []
        for i, b in enumerate(boards):
            if should_stop and should_stop():
                raise InterruptedError("abgebrochen")
            ev = eval_position(engine, b, limit)
            ev["fen"] = b.fen()
            ev["win"] = round(win_percent(ev["cp"]), 2)      # Sicht Weiss
            positions.append(ev)
            if progress:
                progress(0.95 * (i + 1) / len(boards))

        # Pruefdurchlauf: Wo die Engine einen Zug fuer gut hielt, die Stellung danach aber
        # viel schlechter ist, war die Suche instabil (Horizont) -> tiefer nachrechnen.
        deep = chess.engine.Limit(depth=depth + 6)
        redone: set[int] = set()
        for i, m in enumerate(moves):
            if len(redone) >= 16:
                break
            pb, pa = positions[i], positions[i + 1]
            sign = 1 if boards[i].turn == chess.WHITE else -1
            line = next((ln for ln in pb["lines"] if ln["uci"] == m.uci()), None)
            if line is None:
                continue
            if win_percent(sign * line["cp"]) - win_percent(sign * pa["cp"]) > 12:
                for j in (i, i + 1):
                    if j not in redone:
                        ev = eval_position(engine, boards[j], deep)
                        ev["fen"] = boards[j].fen()
                        ev["win"] = round(win_percent(ev["cp"]), 2)
                        positions[j] = ev
                        redone.add(j)
        if progress:
            progress(1.0)
    finally:
        engine.quit()

    book = openings()
    in_book = True
    opening = None
    out_moves: list[dict[str, Any]] = []
    move_accs: list[tuple[bool, float]] = []
    for i, m in enumerate(moves):
        before, after = boards[i], boards[i + 1]
        color = before.turn
        pb, pa = positions[i], positions[i + 1]
        sign = 1 if color == chess.WHITE else -1
        wb = win_percent(sign * pb["cp"])
        wa = win_percent(sign * pa["cp"])
        best = pb["lines"][0] if pb["lines"] else None
        played_is_best = best is not None and best["uci"] == m.uci()
        played_line = next((ln for ln in pb["lines"] if ln["uci"] == m.uci()), None)
        if played_is_best:
            wa_cls = wb                    # Engine-Bestzug: Horizont-Effekte nicht bestrafen
        elif played_line is not None:
            wa_cls = win_percent(sign * played_line["cp"])   # gleiche Suche -> konsistent
        else:
            wa_cls = wa
        loss = max(0.0, wb - wa_cls)

        key = after.epd()
        entry = book.get(key) if in_book else None
        if entry is None:
            in_book = False
        elif entry:
            opening = {"eco": entry[0], "name": entry[1]}

        cls = "book" if entry is not None else classify(loss, played_is_best)
        if cls in ("best", "excellent") and entry is None:
            forces_mate = pa["mate"] is not None and sign * pa["mate"] > 0
            if is_sacrifice(before, m) and wa_cls >= 45 and (wb < 97 or forces_mate):
                cls = "brilliant"
            elif (played_is_best and len(pb["lines"]) >= 2 and not is_recapture(before, m)
                  and not after.is_checkmate()):
                second = pb["lines"][1]
                w2 = win_percent(sign * second["cp"])
                if wb - w2 >= 15 and w2 < 75 and wa_cls >= 40:
                    cls = "great"
        # Matt-Regeln (lernrelevant, auch wenn die Stellung ohnehin entschieden ist)
        mate_before_mover = pb["mate"] is not None and sign * pb["mate"] > 0
        mate_after_mover = pa["mate"] is not None and sign * pa["mate"] > 0
        mated_before = pb["mate"] is not None and sign * pb["mate"] < 0
        mated_after = pa["mate"] is not None and sign * pa["mate"] < 0 and not after.is_checkmate()
        if cls not in ("book",) and not played_is_best:
            if mated_after and not mated_before:
                cls = "blunder"
            elif mate_before_mover and not mate_after_mover and not after.is_checkmate() \
                    and cls in ("best", "excellent", "good", "inaccuracy"):
                cls = "miss"
        if cls in ("inaccuracy", "mistake", "blunder") and out_moves:
            prev = out_moves[-1]
            if prev["cls"] in ("mistake", "blunder", "miss") and wb >= 60 and loss >= 10:
                cls = "miss"

        acc = move_accuracy(wb, wa_cls)
        move_accs.append((color, acc))
        out_moves.append({
            "ply": i + 1, "san": before.san(m), "uci": m.uci(),
            "color": "white" if color == chess.WHITE else "black",
            "cls": cls, "loss": round(loss, 2), "acc": round(acc, 1),
            "win_before": round(wb, 2), "win_after": round(wa_cls, 2),
            "best_san": best["san"] if best else None, "best_uci": best["uci"] if best else None,
            "phase": phase_of(after, i + 1, entry is not None),
            "opening": dict(opening) if opening else None,
            "sacrifice": cls == "brilliant",
            "allows_mate": abs(pa["mate"]) if mated_after else None,
            "missed_mate": abs(pb["mate"]) if (mate_before_mover and not mate_after_mover
                                                and not after.is_checkmate()) else None,
        })

    game_acc = game_accuracy([p["win"] for p in positions], move_accs)
    summary: dict[str, Any] = {}
    for color_key in ("white", "black"):
        mv = [x for x in out_moves if x["color"] == color_key]
        counts: dict[str, int] = {}
        for x in mv:
            counts[x["cls"]] = counts.get(x["cls"], 0) + 1
        phases: dict[str, float | None] = {}
        for ph in ("opening", "middlegame", "endgame"):
            vals = [float(x["acc"]) for x in mv if x["phase"] == ph]
            phases[ph] = round(sum(vals) / len(vals), 1) if vals else None
        summary[color_key] = {"accuracy": game_acc[color_key], "counts": counts, "phases": phases}

    return {
        "version": 1, "preset": preset, "depth": depth,
        "headers": dict(game.headers), "start_fen": boards[0].fen(),
        "opening": opening, "positions": positions, "moves": out_moves, "summary": summary,
    }
