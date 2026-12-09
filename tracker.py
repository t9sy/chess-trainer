"""Verfolgt die Partie: macht aus erkannten Stellungen ein vollstaendiges chess.Board
(wer am Zug ist, Rochaderechte, en passant), indem neue Stellungen ueber legale
Zuege aus der vorherigen Stellung erklaert werden."""
from __future__ import annotations

import chess


def _placement_board(placement: dict[int, chess.Piece], turn: bool) -> chess.Board:
    b = chess.Board(None)
    for sq, p in placement.items():
        b.set_piece_at(sq, p)
    b.turn = turn
    # Rochaderechte aus Stellung ableiten (Koenig/Turm auf Ausgangsfeld)
    rights = ""
    if b.piece_at(chess.E1) == chess.Piece(chess.KING, chess.WHITE):
        if b.piece_at(chess.H1) == chess.Piece(chess.ROOK, chess.WHITE): rights += "K"
        if b.piece_at(chess.A1) == chess.Piece(chess.ROOK, chess.WHITE): rights += "Q"
    if b.piece_at(chess.E8) == chess.Piece(chess.KING, chess.BLACK):
        if b.piece_at(chess.H8) == chess.Piece(chess.ROOK, chess.BLACK): rights += "k"
        if b.piece_at(chess.A8) == chess.Piece(chess.ROOK, chess.BLACK): rights += "q"
    b.set_castling_fen(rights or "-")
    return b


def plausible(placement: dict[int, chess.Piece]) -> bool:
    kings = [p.color for p in placement.values() if p.piece_type == chess.KING]
    pawns_bad = any(p.piece_type == chess.PAWN and chess.square_rank(s) in (0, 7) for s, p in placement.items())
    return sorted(kings) == [False, True] and not pawns_bad and len(placement) <= 32


class GameTracker:
    def __init__(self):
        self.board: chess.Board | None = None

    def reset(self):
        self.board = None

    def flip_turn(self):
        if self.board is not None:
            b = self.board.copy(stack=False)
            b.turn = not b.turn
            b.ep_square = None
            self.board = b

    def update(self, placement: dict[int, chess.Piece]) -> chess.Board | None:
        if not plausible(placement):
            return self.board   # z.B. Figur wird gerade gezogen -> ignorieren

        if self.board is not None:
            if self.board.piece_map() == placement:
                return self.board
            # 1 oder 2 Zuege seit letztem Bild (schneller Gegner / Premove)
            for m1 in self.board.legal_moves:
                self.board.push(m1)
                if self.board.piece_map() == placement:
                    return self.board
                for m2 in self.board.legal_moves:
                    self.board.push(m2)
                    if self.board.piece_map() == placement:
                        return self.board
                    self.board.pop()
                self.board.pop()

        # Unerklaerbarer Sprung -> neu aufsetzen
        if placement == chess.Board().piece_map():
            self.board = chess.Board()
            return self.board

        turn = chess.WHITE
        if self.board is not None:
            # Farbe der Figur, die auf einem geaenderten Feld neu steht, hat gezogen
            old = self.board.piece_map()
            movers = [p.color for s, p in placement.items() if old.get(s) != p]
            if movers:
                turn = not max(set(movers), key=movers.count)
        b = _placement_board(placement, turn)
        if not b.is_valid():
            b.turn = not turn            # Seite, die nicht am Zug ist, darf nicht im Schach stehen
            if not b.is_valid():
                return self.board
        self.board = b
        return self.board
