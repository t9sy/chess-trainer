"""Chess Trainer: scannt das Brett auf dem Bildschirm und zeigt Stockfish-Vorschlaege als Overlay.

  python main.py --calibrate   Brett markieren (Grundstellung muss sichtbar sein)
  python main.py               Overlay starten

Analyse gespeicherter Partien:  python analyzer.py

Hotkeys:  F6 Einstellungen | F7 Hinweis zeigen | F8 Overlay an/aus | F9 Zugrecht wechseln |
          F10 Brett drehen | F11 Partie zuruecksetzen | F12 Beenden
"""
import argparse
import os
import queue
import sys
import threading
import time
import tkinter as tk

import chess
import mss

MSS = getattr(mss, "MSS", None) or mss.mss
import numpy as np

import config
import i18n
from i18n import t
import winutil

winutil.make_dpi_aware()   # vor allem anderen, was Fenster/Screenshots anfasst


def rotate(placement):
    return {chess.square(7 - chess.square_file(s), 7 - chess.square_rank(s)): p for s, p in placement.items()}


def previous_position(board: chess.Board):
    """(Stellung vor dem letzten Zug, letzter Zug) oder (None, None)."""
    if not board.move_stack:
        return None, None
    b = board.copy()
    m = b.pop()
    return b, m


class App:
    def __init__(self, cfg):
        from engine import Engine
        from overlay import Overlay
        from tracker import GameTracker
        from vision import Recognizer

        self.cfg = cfg
        self.rec = Recognizer.load(config.TEMPLATES_PATH)
        self.engine = Engine(cfg)
        self.tracker = GameTracker()
        from recorder import GameRecorder
        self.recorder = GameRecorder(config.GAMES_DIR)
        self.white_bottom = cfg["white_bottom"]
        self.q: queue.Queue = queue.Queue()     # Worker -> Tk
        self.cmd: queue.Queue = queue.Queue()   # Tk/Hotkeys -> Worker
        self.running = True
        self.capture_ok = threading.Event()
        self.capture_ok.set()
        self.settings_win = None

        self.root = tk.Tk()
        self.root.withdraw()
        from_app = os.environ.get("CT_FROM_APP") == "1"
        self.overlay = Overlay(self.root, cfg, on_settings=self.open_settings,
                               on_analysis=None if from_app else self.open_analysis)
        if not self.overlay.capture_safe:
            self.overlay.status(t("ov.no_capture"))

        threading.Thread(target=self.worker, daemon=True).start()
        self.start_hotkeys()
        self.root.after(30, self.poll)

    # ---------- Einstellungen ----------
    def open_settings(self):
        from settings import SettingsWindow
        if self.settings_win is not None and self.settings_win.exists():
            self.settings_win.lift()
            return
        self.settings_win = SettingsWindow(self.root, self.cfg, self.apply_settings, self.engine.elo_range)

    def open_analysis(self):
        import launcher
        self.recorder.flush()   # laufende Partie mitnehmen
        launcher.spawn("ui")

    def apply_settings(self, new: dict):
        engine_changed = any(new[k] != self.cfg.get(k) for k in config.ENGINE_KEYS)
        if new.get("language") != self.cfg.get("language"):
            i18n.set_language(new.get("language"))
        self.cfg = dict(new)            # neue Referenz -> Worker-Thread sieht nie ein halbes Dict
        self.overlay.apply_settings(self.cfg)
        if engine_changed:
            self.cmd.put(("reconfigure", dict(new)))

    # ---------- Hotkeys ----------
    def start_hotkeys(self):
        try:
            from pynput import keyboard
        except ImportError:
            self.overlay.status(t("ov.no_hotkeys"))
            return
        hk = keyboard.GlobalHotKeys({
            "<f6>": lambda: self.q.put(("settings",)),
            "<f7>": lambda: self.q.put(("reveal",)),
            "<f8>": lambda: self.q.put(("toggle",)),
            "<f9>": lambda: self.cmd.put(("flip_turn",)),
            "<f10>": lambda: self.cmd.put(("flip_board",)),
            "<f11>": lambda: self.cmd.put(("reset",)),
            "<f12>": lambda: self.q.put(("quit",)),
        })
        hk.daemon = True
        hk.start()

    # ---------- Hintergrund: Scannen + Analysieren ----------
    def worker(self):
        import hints
        b = self.cfg["board"]
        region = {"left": b["left"], "top": b["top"], "width": b["width"], "height": b["height"]}
        start_map = chess.Board().piece_map()
        last_fen = None
        prev = None            # (fen, Analysis) der zuletzt analysierten Stellung
        with MSS() as sct:
            while self.running:
                t0 = time.time()
                if os.path.exists(config.STOP_FLAG):      # "Overlay stoppen" in der App
                    try:
                        os.remove(config.STOP_FLAG)
                    except OSError:
                        pass
                    self.q.put(("quit",))
                while not self.cmd.empty():
                    c = self.cmd.get()
                    if c[0] == "flip_turn":
                        self.tracker.flip_turn()
                    elif c[0] == "flip_board":
                        self.white_bottom = not self.white_bottom
                        self.tracker.reset()
                    elif c[0] == "reset":
                        self.tracker.reset()
                    elif c[0] == "reconfigure":
                        try:
                            self.engine.apply(c[1])
                        except Exception as ex:
                            self.q.put(("status", t("ov.engine_error", err=ex)))
                    last_fen, prev = None, None

                if not self.overlay.capture_safe:
                    self.capture_ok.clear()
                    self.q.put(("hide",))
                    self.capture_ok.wait(0.5)
                img = np.asarray(sct.grab(region))[..., [2, 1, 0]]
                if not self.overlay.capture_safe:
                    self.q.put(("unhide",))

                rec = self.rec
                rec.fg_threshold = float(self.cfg["fg_threshold"])
                placement = rec.recognize(img, self.white_bottom)
                if rotate(placement) == start_map and placement != start_map:
                    self.white_bottom = not self.white_bottom
                    placement = rotate(placement)
                    self.tracker.reset()

                board = self.tracker.update(placement)
                import hints as _h
                my_color = None
                if self.cfg["my_side"] != "both":
                    my_color = next(c for c in (chess.WHITE, chess.BLACK)
                                    if _h.is_my_turn(c, self.cfg["my_side"], self.white_bottom))
                saved = self.recorder.observe(board, my_color)
                if saved:
                    self.q.put(("status", t("ov.saved", name=os.path.basename(saved))))
                if board is not None and board.fen() != last_fen:
                    last_fen = board.fen()
                    analysis, grade = None, None
                    if board.is_game_over():
                        self.q.put(("status", t("ov.game_over", result=board.result())))
                    else:
                        try:
                            analysis = self.engine.analyse(board)
                        except Exception as ex:
                            self.q.put(("status", t("ov.engine_error", err=ex)))
                    # Letzten Zug bewerten, falls er von "meiner" Seite kam und direkt aus prev folgt
                    before, move = previous_position(board)
                    if (analysis and prev and before is not None and before.fen() == prev[0]
                            and prev[1].lines
                            and hints.is_my_turn(before.turn, self.cfg["my_side"], self.white_bottom)):
                        pa = prev[1]
                        best = pa.lines[0].move
                        grade = hints.grade_move(pa.cp_for(before.turn), analysis.cp_for(before.turn),
                                                 move, best, before.san(move), before.san(best))
                    prev = (board.fen(), analysis) if analysis else None
                    self.q.put(("analysis", analysis, grade, self.white_bottom))
                    if analysis:
                        self.q.put(("status", t("ov.status", n=analysis.depth)))
                time.sleep(max(0.0, self.cfg["scan_interval"] - (time.time() - t0)))

    # ---------- Tk-Thread ----------
    def poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "analysis":
                    self.overlay.set_state(msg[1], msg[2], msg[3])
                elif kind == "status":
                    self.overlay.status(msg[1])
                elif kind == "toggle":
                    self.overlay.toggle()
                elif kind == "reveal":
                    self.overlay.reveal()
                elif kind == "settings":
                    self.open_settings()
                elif kind == "hide":
                    self.overlay.hide_for_capture(True)
                    self.root.update()
                    self.capture_ok.set()
                elif kind == "unhide":
                    self.overlay.hide_for_capture(False)
                elif kind == "quit":
                    self.quit()
                    return
        except queue.Empty:
            pass
        self.root.after(30, self.poll)

    def quit(self):
        self.running = False
        try:
            self.recorder.flush()
        except Exception:
            pass
        self.engine.close()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def _error_box(msg: str):
    print(msg)
    try:
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror("Chess Trainer", msg)
        r.destroy()
    except Exception:
        pass


def run_overlay():
    """Overlay starten (von der App oder app.py --overlay)."""
    cfg = config.load()
    try:
        os.remove(config.STOP_FLAG)
    except OSError:
        pass
    if not cfg["board"] or not os.path.exists(config.TEMPLATES_PATH):
        return _error_box(t("err.not_calibrated"))
    if not os.path.exists(cfg["stockfish_path"]):
        return _error_box(t("err.no_stockfish", path=cfg["stockfish_path"]))
    App(cfg).run()


def main():
    ap = argparse.ArgumentParser(description="Stockfish-Trainingsoverlay")
    ap.add_argument("--calibrate", action="store_true", help="Brett neu markieren")
    args = ap.parse_args()
    cfg = config.load()

    if args.calibrate or not cfg["board"] or not os.path.exists(config.TEMPLATES_PATH):
        import calibrate
        print("Kalibrierung: Grundstellung auf dem Bildschirm anzeigen und Brett markieren...")
        time.sleep(1.5)
        if not calibrate.run(cfg):
            print("Kalibrierung abgebrochen.")
            return
        print(f"Gespeichert. Weiss unten: {cfg['white_bottom']}")
        if args.calibrate:
            return

    if not os.path.exists(cfg["stockfish_path"]):
        print(f"Stockfish nicht gefunden: {cfg['stockfish_path']}\n"
              "-> stockfish.exe von https://stockfishchess.org/download/ in den Ordner 'stockfish' legen "
              "oder 'stockfish_path' in config.json anpassen.")
        sys.exit(1)
    App(cfg).run()


if __name__ == "__main__":
    main()
