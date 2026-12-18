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
import threading

import chess
import chess.pgn

MIN_PLIES = 4
GAME_OVER_CONFIRM = 2


class GameRecorder:
    def __init__(self, games_dir: str):
        self.dir = games_dir
        os.makedirs(games_dir, exist_ok=True)
        self._lock = threading.Lock()
        self.board: chess.Board | None = None
        self.started: dt.datetime | None = None
        self.my_color: bool | None = None
        self.white_name: str | None = None
        self.black_name: str | None = None
        self.site: str | None = None
        self.saved = False
        self.path: str | None = None
        self.last_path: str | None = None
        self._written_state: tuple | None = None
        self._game_over_ticks = 0

    def observe(self, board: chess.Board | None, my_color: bool | None) -> str | None:
        """Nach jedem Tracker-Update aufrufen. Gibt den Pfad zurueck, falls gerade gespeichert wurde."""
        if board is None:
            return None
        with self._lock:
            path = None
            if board is not self.board:
                path = self._flush_locked()
                self.board = board
                self.started = dt.datetime.now()
                self.my_color = my_color
                self.white_name = None
                self.black_name = None
                self.site = None
                self.saved = False
                self.path = None
                self._written_state = None
                self._game_over_ticks = 0
            else:
                self.my_color = my_color

            if board.is_game_over():
                self._game_over_ticks += 1
                if self._game_over_ticks >= GAME_OVER_CONFIRM:
                    path = self._flush_locked() or path
            else:
                self._game_over_ticks = 0
            return path

    def set_metadata(self, board: chess.Board | None, white: str | None = None,
                     black: str | None = None, site: str | None = None) -> str | None:
        """Uebernimmt erkannte Spielernamen/Seite fuer die laufende Partie (auch nachtraeglich)."""
        if board is None:
            return None
        with self._lock:
            if board is not self.board:
                return None
            changed = False
            if white and not self.white_name:
                self.white_name = white
                changed = True
            if black and not self.black_name:
                self.black_name = black
                changed = True
            if site and not self.site:
                self.site = site
                changed = True
            if changed and self.path is not None:
                return self._flush_locked()
            return None

    def needs_players(self, board: chess.Board | None) -> bool:
        with self._lock:
            if board is None or board is not self.board:
                return False
            return not (self.white_name and self.black_name)

    def flush(self) -> str | None:
        with self._lock:
            return self._flush_locked()

    def _flush_locked(self) -> str | None:
        b = self.board
        if b is None or len(b.move_stack) < MIN_PLIES:
            return None

        names = {chess.WHITE: "White", chess.BLACK: "Black"}
        if self.my_color is not None:
            names = {self.my_color: "Me", not self.my_color: "Opponent"}
        white = self.white_name or names[chess.WHITE]
        black = self.black_name or names[chess.BLACK]
        site = self.site or "Screen scan"          # neutrale Platzhalter, die Oberflaeche uebersetzt sie
        result = b.result() if b.is_game_over() else "*"
        state = (tuple(m.uci() for m in b.move_stack), result, white, black, site, self.my_color)
        if self.path is not None and state == self._written_state:
            return None

        game = chess.pgn.Game.from_board(b)
        start = self.started or dt.datetime.now()
        h = game.headers
        h["Event"] = "Chess Trainer"
        h["Site"] = site
        h["Date"] = start.strftime("%Y.%m.%d")
        h["Time"] = start.strftime("%H:%M:%S")
        if self.my_color is not None:
            h["Me"] = "white" if self.my_color == chess.WHITE else "black"
        h["White"], h["Black"] = white, black
        h["Result"] = result

        if self.path is None:
            name = start.strftime("%Y-%m-%d_%H-%M-%S")
            path = os.path.join(self.dir, f"{name}.pgn")
            n = 1
            while os.path.exists(path):
                n += 1
                path = os.path.join(self.dir, f"{name}_{n}.pgn")
            self.path = path

        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(str(game) + "\n")
        os.replace(tmp, self.path)
        self.saved = True
        self._written_state = state
        self.last_path = self.path
        return self.path
