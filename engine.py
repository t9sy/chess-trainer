"""Stockfish-Anbindung ueber UCI (python-chess).

Zwei Instanzen:
  - full: volle Staerke -> Bewertung, Varianten, Zugbewertung
  - weak: nur bei Elo-/Skill-Begrenzung -> der Zug, den ein Spieler dieser Staerke
          spielen wuerde (Stockfish schwaecht nur 'bestmove', nicht die Analyse ab)
"""
from __future__ import annotations

from dataclasses import dataclass
import subprocess
import sys
from typing import Any

import chess
import chess.engine

MATE = 100000


@dataclass
class Line:
    move: chess.Move
    score_text: str        # "+1.25" / "#3" (aus Sicht von Weiss)
    pv_san: str


@dataclass
class Analysis:
    fen: str
    turn: bool
    lines: list[Line]
    depth: int
    cp_white: int                           # Bewertung in Centipawns aus Sicht Weiss
    suggestion: chess.Move | None = None    # nur bei begrenzter Staerke
    suggestion_san: str = ""
    strength_text: str = ""

    def cp_for(self, color: bool) -> int:
        return self.cp_white if color == chess.WHITE else -self.cp_white


def _fmt(score: chess.engine.PovScore) -> str:
    s = score.white()
    if s.is_mate():
        m = s.mate() or 0
        return f"#{m}" if m > 0 else f"#-{-m}"
    return f"{(s.score() or 0) / 100:+.2f}"


def _popen(path: str) -> chess.engine.SimpleEngine:
    kwargs: dict[str, Any] = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    return chess.engine.SimpleEngine.popen_uci(path, **kwargs)


def _set(engine, opts: dict):
    engine.configure({k: v for k, v in opts.items() if k in engine.options})


class Engine:
    def __init__(self, cfg: dict):
        self.path = cfg["stockfish_path"]
        self.full = _popen(self.path)
        self.weak: chess.engine.SimpleEngine | None = None
        self.cfg: dict[str, Any] = {}
        self.apply(cfg)

    @property
    def elo_range(self) -> tuple[int, int]:
        o = self.full.options.get("UCI_Elo")
        return (int(o.min or 1320), int(o.max or 3190)) if o else (1320, 3190)

    def apply(self, cfg: dict):
        old = self.cfg
        self.cfg = dict(cfg)
        if (old.get("threads"), old.get("hash_mb")) != (cfg["threads"], cfg["hash_mb"]):
            _set(self.full, {"Threads": cfg["threads"], "Hash": cfg["hash_mb"]})

        mode = cfg["strength_mode"]
        if mode == "max":
            if self.weak:
                self.weak.quit()
                self.weak = None
            return
        if self.weak is None:
            self.weak = _popen(self.path)
            _set(self.weak, {"Threads": 1, "Hash": 16})
        if mode == "elo":
            lo, hi = self.elo_range
            _set(self.weak, {"Skill Level": 20, "UCI_LimitStrength": True,
                             "UCI_Elo": max(lo, min(hi, int(cfg["elo"])))})
        else:
            _set(self.weak, {"UCI_LimitStrength": False, "Skill Level": int(cfg["skill"])})

    def _limit(self) -> chess.engine.Limit:
        d = int(self.cfg.get("depth") or 0)
        return chess.engine.Limit(time=self.cfg["think_time"], depth=d if d > 0 else None)

    def analyse(self, board: chess.Board) -> Analysis:
        multipv = max(1, int(self.cfg["multipv"]))
        infos = self.full.analyse(board, self._limit(), multipv=multipv)
        lines, depth = [], 0
        for info in infos:
            pv = info.get("pv")
            if not pv:
                continue
            depth = max(depth, info.get("depth", 0))
            lines.append(Line(pv[0], _fmt(info["score"]), board.variation_san(pv[:8])))
        cp = infos[0]["score"].white().score(mate_score=MATE) if infos else 0
        a = Analysis(board.fen(), board.turn, lines, depth, cp)

        if self.weak is not None:
            res = self.weak.play(board, chess.engine.Limit(time=min(self.cfg["think_time"], 0.5)))
            if res.move:
                a.suggestion = res.move
                a.suggestion_san = board.san(res.move)
                a.strength_text = (f"Elo {self.cfg['elo']}" if self.cfg["strength_mode"] == "elo"
                                   else f"Skill {self.cfg['skill']}")
        return a

    def close(self):
        for e in (self.full, self.weak):
            try:
                if e:
                    e.quit()
            except Exception:
                pass
