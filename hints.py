"""Reine Logik ohne GUI: Zugbewertung und Entscheidung, welche Pfeile wann sichtbar sind."""
from __future__ import annotations

import math
from dataclasses import dataclass

import chess

GRADES = [  # (min. Verlust an Gewinnchance in %, Text-Schluessel, Farbe)
    (30, "blunder", "#e5484d"),
    (20, "mistake", "#f2994a"),
    (10, "inaccuracy", "#f2c94c"),
    (0, "good", "#9bd17c"),
]
BEST = ("best", "#15c34a")


def win_percent(cp: int) -> float:
    """Gewinnchance (0-100) aus Centipawns, gleiche Formel wie lichess."""
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


@dataclass
class Grade:
    move_san: str
    best_san: str
    best_move: chess.Move
    played_move: chess.Move
    loss: float           # verlorene Gewinnchance in Prozentpunkten
    key: str              # "best" | "good" | "inaccuracy" | "mistake" | "blunder"
    color: str

    @property
    def label(self) -> str:
        import i18n
        return i18n.t(f"grade.{self.key}")


def grade_move(cp_before_mover: int, cp_after_mover: int, played: chess.Move, best: chess.Move,
               played_san: str, best_san: str) -> Grade:
    """cp_* jeweils aus Sicht der Seite, die gezogen hat."""
    loss = max(0.0, win_percent(cp_before_mover) - win_percent(cp_after_mover))
    if played == best:
        label, color = BEST
    else:
        label, color = next((t, c) for thr, t, c in GRADES if loss >= thr)
    return Grade(played_san, best_san, best, played, loss, label, color)


def is_my_turn(turn: bool, my_side: str, white_bottom: bool) -> bool:
    if my_side == "both":
        return True
    if my_side == "bottom":
        return turn == (chess.WHITE if white_bottom else chess.BLACK)
    return turn == (chess.WHITE if my_side == "white" else chess.BLACK)


def arrows_to_show(cfg: dict, analysis, grade: Grade | None, white_bottom: bool,
                   revealed: bool) -> list[tuple[chess.Move, int]]:
    """Liste aus (Zug, Farbindex). Farbindex 0 = bester Zug.
    analysis: aktuelle Analyse (kann None sein); grade: Bewertung des letzten eigenen Zugs."""
    mode = cfg["hint_mode"]
    if mode == "off" or analysis is None:
        return []
    mine = is_my_turn(analysis.turn, cfg["my_side"], white_bottom)

    if mode == "after_move":
        # Auf eigenem Zug nichts zeigen; nach eigenem Zug: was waere besser gewesen
        if grade is not None and not mine and grade.played_move != grade.best_move:
            return [(grade.best_move, 0)]
        return []

    if not mine:
        return []
    if mode == "hotkey" and not revealed:
        return []
    if analysis.suggestion is not None:             # begrenzte Spielstaerke: ein Vorschlag
        return [(analysis.suggestion, 0)]
    return [(ln.move, i) for i, ln in enumerate(analysis.lines)]
