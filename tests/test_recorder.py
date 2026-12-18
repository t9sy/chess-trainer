"""Tests fuer GameRecorder: Speichern ohne Duplikate, Spielernamen, Site-Header."""
import os

import chess
import chess.pgn

from recorder import GameRecorder


def _play(sans: list[str]) -> chess.Board:
    b = chess.Board()
    for s in sans:
        b.push_san(s)
    return b


def test_records_single_game_with_detected_names_and_site(tmp_path):
    rec = GameRecorder(str(tmp_path))
    b = chess.Board()
    rec.observe(b, chess.BLACK)
    for san in ["e4", "e5", "Nf3", "Nc6", "Bc4"]:
        b.push_san(san)
        rec.observe(b, chess.BLACK)

    rec.set_metadata(b, white="MagnusCarlsen", black="t9sy", site="Chess.com")
    path = rec.flush()
    assert path is not None and os.path.isfile(path)

    with open(path, encoding="utf-8") as fh:
        game = chess.pgn.read_game(fh)
    assert game is not None
    assert game.headers["White"] == "MagnusCarlsen"
    assert game.headers["Black"] == "t9sy"
    assert game.headers["Site"] == "Chess.com"
    assert game.headers["Me"] == "black"
    assert len(list(game.mainline_moves())) == 5


def test_mid_game_flush_and_late_metadata_update_same_file(tmp_path):
    rec = GameRecorder(str(tmp_path))
    b = _play(["e4", "e5", "Nf3", "Nc6"])
    rec.observe(b, chess.WHITE)

    # Zwischenspeichern (z.B. Analyse-Button waehrend der Partie)
    p1 = rec.flush()
    assert p1 is not None

    # Partie geht weiter und OCR liefert Namen spaeter
    b.push_san("Bc4")
    b.push_san("Nf6")
    rec.observe(b, chess.WHITE)
    p2 = rec.set_metadata(b, white="Alice", black="Bob", site="Chess.com")
    assert p2 == p1

    # Nur EINE Datei erzeugt, mit allen 6 Halbzuegen und echten Namen
    pgns = [f for f in os.listdir(tmp_path) if f.endswith(".pgn")]
    assert len(pgns) == 1
    with open(p1, encoding="utf-8") as fh:
        game = chess.pgn.read_game(fh)
    assert game is not None
    assert game.headers["White"] == "Alice"
    assert game.headers["Black"] == "Bob"
    assert game.headers["Site"] == "Chess.com"
    assert len(list(game.mainline_moves())) == 6


def test_game_over_confirmation_and_stale_metadata_ignored(tmp_path):
    rec = GameRecorder(str(tmp_path))
    b1 = _play(["e4", "e5", "Qh5", "Nc6", "Bc4", "Nf6", "Qxf7#"])
    # 1. Tick Matt -> noch nicht automatisch geschrieben (Schutz vor Phantom-Matt)
    assert rec.observe(b1, chess.WHITE) is None
    # 2. Tick Matt -> gespeichert
    p1 = rec.observe(b1, chess.WHITE)
    assert p1 is not None

    # Neue Partie startet -> verspaetete Metadaten von b1 duerfen b2 nicht ueberschreiben
    b2 = _play(["d4", "d5", "c4", "e6"])
    rec.observe(b2, chess.WHITE)
    assert rec.set_metadata(b1, white="Wrong", black="Old") is None
    p2 = rec.flush()
    assert p2 is not None and p2 != p1
    with open(p2, encoding="utf-8") as fh:
        game = chess.pgn.read_game(fh)
    assert game is not None
    assert game.headers["White"] == "Me"
    assert game.headers["Black"] == "Opponent"
    assert game.headers["Site"] == "Screen scan"
