import chess

import hints


def test_win_percent_symmetric():
    assert abs(hints.win_percent(0) - 50) < 1e-9
    assert abs(hints.win_percent(300) + hints.win_percent(-300) - 100) < 1e-9
    assert hints.win_percent(1000) > 95


def test_grades():
    best = chess.Move.from_uci("e2e4")
    other = chess.Move.from_uci("a2a3")
    assert hints.grade_move(30, 30, best, best, "e4", "e4").key == "best"
    assert hints.grade_move(30, 10, other, best, "a3", "e4").key == "good"
    assert hints.grade_move(300, -300, other, best, "a3", "e4").key == "blunder"


def test_my_turn():
    assert hints.is_my_turn(chess.WHITE, "bottom", white_bottom=True)
    assert not hints.is_my_turn(chess.BLACK, "bottom", white_bottom=True)
    assert hints.is_my_turn(chess.BLACK, "black", white_bottom=True)
    assert hints.is_my_turn(chess.BLACK, "both", white_bottom=True)
