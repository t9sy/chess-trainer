import pytest

import analysis

SCHOLARS_MATE = '[White "A"]\n[Black "B"]\n[Result "1-0"]\n\n1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0\n'


def test_validate_pgn_rejects_illegal_move():
    with pytest.raises(ValueError):
        analysis.validate_pgn("1. e4 e5 2. Ke3")
    with pytest.raises(ValueError):
        analysis.validate_pgn("hello")
    assert analysis.validate_pgn(SCHOLARS_MATE).headers["White"] == "A"


def test_accuracy_formula():
    assert analysis.move_accuracy(60, 60) > 99
    assert analysis.move_accuracy(60, 10) < 20


def test_opening_book_loaded():
    assert len(analysis.openings()) > 1000


def test_full_analysis(stockfish):
    res = analysis.analyse_game(SCHOLARS_MATE, stockfish, preset="fast", threads=1, hash_mb=32)
    moves = res["moves"]
    assert len(moves) == 7
    assert moves[5]["cls"] in ("blunder", "mistake")          # 3...Nf6?? lässt Matt zu
    assert moves[6]["cls"] == "best"                           # 4.Qxf7#
    assert res["summary"]["white"]["accuracy"] > res["summary"]["black"]["accuracy"]
