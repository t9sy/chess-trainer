"""Schreibt erkannte Partien als PGN in den Ordner games/.

Gespeichert wird, wenn
  - die Partie regulaer endet (Matt, Patt, ...),
  - eine neue Partie beginnt (Grundstellung erkannt / Tracker neu aufgesetzt),
  - das Programm beendet wird.
Partien mit weniger als MIN_PLIES Halbzuegen werden verworfen.
"""
from __future__ import annotations

import datetime as dt
import os

import chess
import chess.pgn

MIN_PLIES = 4


class GameRecorder:
    def __init__(self, games_dir: str):
        self.dir = games_dir
        os.makedirs(games_dir, exist_ok=True)
        self.board: chess.Board | None = None
        self.started: dt.datetime | None = None
        self.my_color: bool | None = None
        self.saved = False
        self.last_path: str | None = None

    def observe(self, board: chess.Board | None, my_color: bool | None) -> str | None:
        """Nach jedem Tracker-Update aufrufen. Gibt den Pfad zurueck, falls gerade gespeichert wurde."""
        if board is None:
            return None
        path = None
        if board is not self.board:
            path = self.flush()
            self.board, self.started, self.my_color, self.saved = board, dt.datetime.now(), my_color, False
        if not self.saved and board.is_game_over():
            path = self.flush() or path
        return path

    def flush(self) -> str | None:
        b = self.board
        if b is None or self.saved or len(b.move_stack) < MIN_PLIES:
            return None
        self.saved = True
        game = chess.pgn.Game.from_board(b)
        start = self.started or dt.datetime.now()
        h = game.headers
        h["Event"] = "Chess Trainer"
        h["Site"] = "Screen scan"          # neutrale Platzhalter, die Oberflaeche uebersetzt sie
        h["Date"] = start.strftime("%Y.%m.%d")
        h["Time"] = start.strftime("%H:%M:%S")
        names = {chess.WHITE: "White", chess.BLACK: "Black"}
        if self.my_color is not None:
            names = {self.my_color: "Me", not self.my_color: "Opponent"}
            h["Me"] = "white" if self.my_color == chess.WHITE else "black"
        h["White"], h["Black"] = names[chess.WHITE], names[chess.BLACK]
        h["Result"] = b.result() if b.is_game_over() else "*"
        name = start.strftime("%Y-%m-%d_%H-%M-%S")
        path = os.path.join(self.dir, f"{name}.pgn")
        n = 1
        while os.path.exists(path):
            n += 1
            path = os.path.join(self.dir, f"{name}_{n}.pgn")
        with open(path, "w", encoding="utf-8") as f:
            f.write(str(game) + "\n")
        self.last_path = path
        return path
