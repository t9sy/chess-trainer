from types import SimpleNamespace
import chess

import hints


def test_win_percent_symmetric():
    assert abs(hints.win_percent(0) - 50) < 1e-9
    assert abs(hints.win_percent(300) + hints.win_percent(-300) - 100) < 1e-9
    assert hints.win_percent(1000) > 95


def test_grades():
    best = chess.Move.from_uci("e2e4")
    other = chess.Move.from_uci("a2a3")
    g_best = hints.grade_move(30, 30, best, best, "e4", "e4")
    assert g_best.key == "best" and g_best.label
    assert hints.grade_move(30, 10, other, best, "a3", "e4").key == "good"
    assert hints.grade_move(300, -300, other, best, "a3", "e4").key == "blunder"


def test_my_turn():
    assert hints.is_my_turn(chess.WHITE, "bottom", white_bottom=True)
    assert not hints.is_my_turn(chess.BLACK, "bottom", white_bottom=True)
    assert hints.is_my_turn(chess.BLACK, "black", white_bottom=True)
    assert hints.is_my_turn(chess.BLACK, "both", white_bottom=True)


def test_arrows_to_show_modes():
    m1 = chess.Move.from_uci("e2e4")
    m2 = chess.Move.from_uci("d2d4")
    ana = SimpleNamespace(
        turn=chess.WHITE,
        suggestion=None,
        lines=[SimpleNamespace(move=m1), SimpleNamespace(move=m2)],
    )
    grade = hints.grade_move(30, -50, m2, m1, "d4", "e4")

    assert hints.arrows_to_show({"hint_mode": "off", "my_side": "white"}, ana, None, True, False) == []
    assert hints.arrows_to_show({"hint_mode": "always", "my_side": "white"}, ana, None, True, False) == [(m1, 0), (m2, 1)]
    assert hints.arrows_to_show({"hint_mode": "always", "my_side": "black"}, ana, None, True, False) == []
    assert hints.arrows_to_show({"hint_mode": "hotkey", "my_side": "white"}, ana, None, True, False) == []
    assert hints.arrows_to_show({"hint_mode": "hotkey", "my_side": "white"}, ana, None, True, True) == [(m1, 0), (m2, 1)]

    # Limited strength suggestion
    ana_weak = SimpleNamespace(turn=chess.WHITE, suggestion=m2, lines=[SimpleNamespace(move=m1)])
    assert hints.arrows_to_show({"hint_mode": "always", "my_side": "white"}, ana_weak, None, True, False) == [(m2, 0)]

    # Training mode (after_move): only shows best move after player's own turn
    ana_opp = SimpleNamespace(turn=chess.BLACK, suggestion=None, lines=[SimpleNamespace(move=m1)])
    assert hints.arrows_to_show({"hint_mode": "after_move", "my_side": "white"}, ana, grade, True, False) == []
    assert hints.arrows_to_show({"hint_mode": "after_move", "my_side": "white"}, ana_opp, grade, True, False) == [(m1, 0)]
