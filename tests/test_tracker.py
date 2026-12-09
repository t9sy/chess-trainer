"""Der Tracker rekonstruiert Züge allein aus aufeinanderfolgenden Stellungsbildern."""
import chess

from tracker import GameTracker


def test_follows_game_with_castling_and_capture():
    sans = "e4 e5 Nf3 Nc6 Bc4 Bc5 O-O Nf6 d3 d6 Bg5 h6 Bxf6 Qxf6".split()
    ref = chess.Board()
    tr = GameTracker()
    tr.update(ref.piece_map())
    for san in sans:
        ref.push_san(san)
        b = tr.update(ref.piece_map())
        assert b is not None
        assert b.board_fen() == ref.board_fen()
        assert b.turn == ref.turn
    assert [m.uci() for m in b.move_stack] == [m.uci() for m in ref.move_stack]


def test_same_position_is_ignored():
    tr = GameTracker()
    b0 = chess.Board()
    tr.update(b0.piece_map())
    b0.push_san("d4")
    first = tr.update(b0.piece_map())
    again = tr.update(b0.piece_map())
    assert len(again.move_stack) == len(first.move_stack) == 1
