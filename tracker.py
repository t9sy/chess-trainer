"""Verfolgt die Partie: macht aus erkannten Stellungen ein vollstaendiges chess.Board
(wer am Zug ist, Rochaderechte, en passant), indem neue Stellungen ueber legale
Zuege aus der vorherigen Stellung erklaert werden."""
from __future__ import annotations

import chess

_BB = tuple[int, int, int, int, int, int, int, int]
_START_MAP = chess.Board().piece_map()


def _to_bb(placement: dict[int, chess.Piece]) -> _BB:
    w = b = p = n = bi = r = q = k = 0
    for sq, pc in placement.items():
        bit = 1 << sq
        if pc.color:
            w |= bit
        else:
            b |= bit
        pt = pc.piece_type
        if pt == chess.PAWN:
            p |= bit
        elif pt == chess.KNIGHT:
            n |= bit
        elif pt == chess.BISHOP:
            bi |= bit
        elif pt == chess.ROOK:
            r |= bit
        elif pt == chess.QUEEN:
            q |= bit
        else:
            k |= bit
    return (w, b, p, n, bi, r, q, k)


def _board_bb(board: chess.Board) -> _BB:
    return (
        board.occupied_co[chess.WHITE],
        board.occupied_co[chess.BLACK],
        board.pawns,
        board.knights,
        board.bishops,
        board.rooks,
        board.queens,
        board.kings,
    )


def _diff_bb(board: chess.Board, target: _BB) -> int:
    return (
        (board.occupied_co[chess.WHITE] ^ target[0])
        | (board.occupied_co[chess.BLACK] ^ target[1])
        | (board.pawns ^ target[2])
        | (board.knights ^ target[3])
        | (board.bishops ^ target[4])
        | (board.rooks ^ target[5])
        | (board.queens ^ target[6])
        | (board.kings ^ target[7])
    )


_START_BB = _to_bb(_START_MAP)


def _is_noop_roundtrip(moves: list[chess.Move]) -> bool:
    """Verhindert kuenstliche 3-Zug-Erklaerungen (Figur zieht weg und sofort zurueck),
    die einen einzelnen Gegnerzug oder einen Animationsfehler maskieren wuerden."""
    return (
        len(moves) == 3
        and moves[0].from_square == moves[2].to_square
        and moves[0].to_square == moves[2].from_square
    )


def _find_moves(board: chess.Board, target: _BB, max_plies: int, min_plies: int = 1) -> list[chess.Move] | None:
    """Sucht die kuerzeste legale Zugfolge (min_plies..max_plies Halbzuege) zur Zielstellung."""

    def search(rem: int, path: list[chess.Move]) -> list[chess.Move] | None:
        d = _diff_bb(board, target)
        cnt = d.bit_count()
        if cnt == 0:
            if rem == 0 and not _is_noop_roundtrip(path):
                return list(path)
            return None
        if rem == 0 or cnt > rem * 4:
            return None
        if rem == 1:
            if cnt < 2:
                return None
            for m in board.generate_legal_moves(from_mask=d, to_mask=d):
                path.append(m)
                if not _is_noop_roundtrip(path):
                    board.push(m)
                    ok = _diff_bb(board, target) == 0
                    board.pop()
                    if ok:
                        return list(path)
                path.pop()
            return None
        for m in board.legal_moves:
            board.push(m)
            path.append(m)
            sub = search(rem - 1, path)
            path.pop()
            board.pop()
            if sub is not None:
                return sub
        return None

    for depth in range(min_plies, max_plies + 1):
        res = search(depth, [])
        if res is not None:
            return res
    return None


def _placement_board(placement: dict[int, chess.Piece], turn: bool) -> chess.Board:
    b = chess.Board(None)
    for sq, p in placement.items():
        b.set_piece_at(sq, p)
    b.turn = turn
    # Rochaderechte aus Stellung ableiten (Koenig/Turm auf Ausgangsfeld)
    rights = ""
    if b.piece_at(chess.E1) == chess.Piece(chess.KING, chess.WHITE):
        if b.piece_at(chess.H1) == chess.Piece(chess.ROOK, chess.WHITE):
            rights += "K"
        if b.piece_at(chess.A1) == chess.Piece(chess.ROOK, chess.WHITE):
            rights += "Q"
    if b.piece_at(chess.E8) == chess.Piece(chess.KING, chess.BLACK):
        if b.piece_at(chess.H8) == chess.Piece(chess.ROOK, chess.BLACK):
            rights += "k"
        if b.piece_at(chess.A8) == chess.Piece(chess.ROOK, chess.BLACK):
            rights += "q"
    b.set_castling_fen(rights or "-")
    return b


def plausible(placement: dict[int, chess.Piece]) -> bool:
    kings = [p.color for p in placement.values() if p.piece_type == chess.KING]
    pawns_bad = any(p.piece_type == chess.PAWN and chess.square_rank(s) in (0, 7) for s, p in placement.items())
    return sorted(kings) == [False, True] and not pawns_bad and len(placement) <= 32


class GameTracker:
    def __init__(self, reset_confirm: int = 10, start_confirm: int = 2):
        self.board: chess.Board | None = None
        self.reset_confirm = max(1, int(reset_confirm))
        self.start_confirm = max(1, int(start_confirm))
        self._history: list[_BB] = []          # Bitboards aller bisherigen Stellungen der Partie
        self._pending: tuple[_BB, int] | None = None

    def _set_board(self, board: chess.Board | None):
        self.board = board
        self._pending = None
        self._history = [_board_bb(board)] if board is not None else []

    def reset(self):
        self._set_board(None)

    def flip_turn(self):
        if self.board is not None:
            b = self.board.copy(stack=False)
            b.turn = not b.turn
            b.ep_square = None
            self._set_board(b)

    def _confirm(self, target: _BB, needed: int) -> bool:
        if self._pending is not None and self._pending[0] == target:
            count = self._pending[1] + 1
        else:
            count = 1
        self._pending = (target, count)
        return count >= needed

    def _rollback_and_explain(self, target: _BB) -> bool:
        """Korrigiert Fehlzuege aus Zieh-Animationen (z.B. Turm auf Zwischenfeld erkannt)
        oder Ruecknahmen, indem 1-2 Halbzuege zurueckgerollt und neu erklaert werden."""
        assert self.board is not None
        max_back = min(2, len(self.board.move_stack))
        for back in range(1, max_back + 1):
            probe = self.board.copy()
            for _ in range(back):
                probe.pop()
            moves = _find_moves(probe, target, max_plies=2)
            if moves is not None:
                for _ in range(back):
                    self.board.pop()
                    if len(self._history) > 1:
                        self._history.pop()
                for m in moves:
                    self.board.push(m)
                    self._history.append(_board_bb(self.board))
                self._pending = None
                return True
        return False

    def _push_moves(self, moves: list[chess.Move]):
        assert self.board is not None
        for m in moves:
            self.board.push(m)
            self._history.append(_board_bb(self.board))
        self._pending = None

    def update(self, placement: dict[int, chess.Piece]) -> chess.Board | None:
        if not plausible(placement):
            self._pending = None
            return self.board   # z.B. Figur wird gerade gezogen -> ignorieren

        target = _to_bb(placement)

        if self.board is not None:
            diff = _diff_bb(self.board, target)
            if diff == 0:
                self._pending = None
                return self.board

            # 1 oder 2 legale Zuege seit letztem Bild (normaler Zug / Premove)
            moves = _find_moves(self.board, target, max_plies=2)
            if moves is not None:
                self._push_moves(moves)
                return self.board

            # Blick in fruehere Stellungen der laufenden Partie (Zugliste zurueckblaettern):
            # Grundstellung bei laufender Partie ausnehmen, damit eine neue Partie erkannt wird.
            if len(self._history) > 1 and target in self._history[1:-1]:
                self._pending = None
                return self.board
            if len(self._history) > 1 and target == self._history[0] and target != _START_BB:
                self._pending = None
                return self.board

            # Gleit-Animation auf Zwischenfeld oder Ruecknahme -> letzte 1-2 Zuege korrigieren
            if self._rollback_and_explain(target):
                return self.board

            # 3 schnelle legale Zuege (ohne kuenstliche Hin-und-Her-Zuege)
            moves = _find_moves(self.board, target, max_plies=3, min_plies=3)
            if moves is not None:
                self._push_moves(moves)
                return self.board

            # Genau 1 Feld weicht ab -> fast immer hochgehobene Figur (Drag) oder Mauszeiger/Overlay
            if diff.bit_count() == 1:
                self._pending = None
                return self.board

            # Unerklaerbarer Sprung -> erst bestaetigen, bevor die laufende Partie abgebrochen wird
            if target == _START_BB:
                if not self._confirm(target, self.start_confirm):
                    return self.board
                self._set_board(chess.Board())
                return self.board

            # Laufende Partie nur nach mehreren stabilen Frames verlassen
            in_progress = len(self.board.move_stack) > 0 or _board_bb(self.board) == _START_BB
            needed = self.reset_confirm if in_progress else self.start_confirm
            if not self._confirm(target, needed):
                return self.board

        # Erst-Initialisierung oder bestaetigter Sprung -> neu aufsetzen
        if target == _START_BB:
            self._set_board(chess.Board())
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
        self._set_board(b)
        return self.board
