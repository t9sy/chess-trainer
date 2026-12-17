"""Chess Trainer: scans a chess board on screen and displays Stockfish suggestions as an overlay.

  python main.py --calibrate   Calibrate board (starting position must be visible)
  python main.py               Start the overlay

Analyze saved games:  python analyzer.py

Default hotkeys:  F6 Settings | F7 Show hint | F8 Overlay on/off | F9 Switch side to move |
                  F10 Flip board | F11 Reset game | F12 Quit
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
import fairplay
import hotkeys
import i18n
from i18n import t
import players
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
        self._hotkey_listener = None
        self._last_depth: int | None = None
        self._cfg_mtime = self._read_cfg_mtime()
        self._last_mtime_check = time.time()

        # Entkoppelter Engine-Thread: Stockfish blockiert nie den Bildschirm-Scan
        self._eng_cond = threading.Condition()
        self._eng_job: tuple[chess.Board, bool] | None = None
        self._eng_reconfig: dict | None = None
        self._eng_reset_prev = False
        self._ocr_busy = False
        self._blocked_match: fairplay.OnlineMatch | None = None

        self.root = tk.Tk()
        self.root.withdraw()
        from_app = os.environ.get("CT_FROM_APP") == "1"
        self.overlay = Overlay(self.root, cfg, on_settings=self.open_settings,
                               on_analysis=None if from_app else self.open_analysis)
        if not self.overlay.capture_safe:
            self.overlay.status(t("ov.no_capture"))

        self._engine_thread = threading.Thread(target=self.engine_worker, daemon=True)
        self._engine_thread.start()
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

    @staticmethod
    def _read_cfg_mtime() -> float:
        try:
            return os.path.getmtime(config.CONFIG_PATH)
        except OSError:
            return 0.0

    def _status_text(self, depth: int) -> str:
        return f"{t('common.depth', n=depth)}  ·  {hotkeys.summary(self.cfg.get('hotkeys'))}"

    def _is_recording_hotkey(self) -> bool:
        return self.settings_win is not None and self.settings_win.is_recording()

    def apply_settings(self, new: dict):
        engine_changed = any(new[k] != self.cfg.get(k) for k in config.ENGINE_KEYS)
        lang_changed = new.get("language") != self.cfg.get("language")
        hk_changed = hotkeys.normalize_map(new.get("hotkeys")) != hotkeys.normalize_map(self.cfg.get("hotkeys"))
        if lang_changed:
            i18n.set_language(new.get("language"))
        self.cfg = dict(new)            # neue Referenz -> Worker-Thread sieht nie ein halbes Dict
        self.cfg["hotkeys"] = hotkeys.normalize_map(new.get("hotkeys"))
        self._cfg_mtime = self._read_cfg_mtime()
        self.overlay.apply_settings(self.cfg)
        if hk_changed:
            self.start_hotkeys()
        if (hk_changed or lang_changed) and self._last_depth is not None:
            self.overlay.status(self._status_text(self._last_depth))
        if engine_changed:
            self.cmd.put(("reconfigure", dict(self.cfg)))

    # ---------- Hotkeys ----------
    def _stop_hotkeys(self):
        if self._hotkey_listener is not None:
            try:
                self._hotkey_listener.stop()
            except Exception:
                pass
            self._hotkey_listener = None

    def start_hotkeys(self):
        self._stop_hotkeys()
        try:
            from pynput import keyboard
        except ImportError:
            self.overlay.status(t("ov.no_hotkeys"))
            return

        def guard(fn):
            def _run():
                if not self._is_recording_hotkey():
                    fn()
            return _run

        actions = {
            "settings": guard(lambda: self.q.put(("settings",))),
            "reveal": guard(lambda: self.q.put(("reveal",))),
            "toggle": guard(lambda: self.q.put(("toggle",))),
            "flip_turn": guard(lambda: self.cmd.put(("flip_turn",))),
            "flip_board": guard(lambda: self.cmd.put(("flip_board",))),
            "reset": guard(lambda: self.cmd.put(("reset",))),
            "quit": guard(lambda: self.q.put(("quit",))),
        }
        hk_map = hotkeys.normalize_map(self.cfg.get("hotkeys"))
        bindings: dict[str, object] = {}
        for act, fn in actions.items():
            spec = hk_map.get(act, "")
            if not spec:
                continue
            try:
                keyboard.HotKey.parse(spec)
                bindings[spec] = fn
            except Exception:
                pass
        if not bindings:
            return
        hk = keyboard.GlobalHotKeys(bindings)
        hk.daemon = True
        hk.start()
        self._hotkey_listener = hk

    # ---------- Engine-Thread (laeuft unabhaengig vom Scan) ----------
    def _queue_analysis(self, board: chess.Board | None, white_bottom: bool, reset_prev: bool = False):
        with self._eng_cond:
            self._eng_job = (board.copy(), white_bottom) if board is not None else None
            if reset_prev:
                self._eng_reset_prev = True
            self._eng_cond.notify()

    def _queue_reconfigure(self, cfg: dict):
        with self._eng_cond:
            self._eng_reconfig = cfg
            self._eng_reset_prev = True
            self._eng_cond.notify()

    def engine_worker(self):
        import hints
        prev = None            # (fen, Analysis) der zuletzt analysierten Stellung
        try:
            while self.running:
                with self._eng_cond:
                    while self.running and self._eng_job is None and self._eng_reconfig is None:
                        self._eng_cond.wait(timeout=0.5)
                    if not self.running:
                        break
                    reconfig = self._eng_reconfig
                    self._eng_reconfig = None
                    job = self._eng_job
                    self._eng_job = None
                    if self._eng_reset_prev:
                        prev = None
                        self._eng_reset_prev = False

                if reconfig is not None:
                    try:
                        self.engine.apply(reconfig)
                    except Exception as ex:
                        self.q.put(("status", t("ov.engine_error", err=ex)))

                if job is None:
                    continue
                board, white_bottom = job
                analysis, grade = None, None
                try:
                    analysis = self.engine.analyse(board)
                except Exception as ex:
                    self.q.put(("status", t("ov.engine_error", err=ex)))
                # Letzten Zug bewerten, falls er von "meiner" Seite kam und direkt aus prev folgt
                before, move = previous_position(board)
                if (analysis and prev and before is not None and before.fen() == prev[0]
                        and prev[1].lines
                        and hints.is_my_turn(before.turn, self.cfg["my_side"], white_bottom)):
                    pa = prev[1]
                    best = pa.lines[0].move
                    grade = hints.grade_move(pa.cp_for(before.turn), analysis.cp_for(before.turn),
                                             move, best, before.san(move), before.san(best))
                prev = (board.fen(), analysis) if analysis else None
                if not self.running:
                    break
                # Wenn inzwischen schon eine neuere Stellung wartet, veraltete Pfeile ueberspringen
                with self._eng_cond:
                    stale = self._eng_job is not None
                if not stale:
                    self.q.put(("analysis", analysis, grade, white_bottom))
                    if analysis:
                        self.q.put(("depth_status", analysis.depth))
        finally:
            self.engine.close()

    # ---------- Spielernamen asynchron lesen ----------
    def _start_name_ocr(self, board: chess.Board, top_rgb, bot_rgb, white_bottom: bool, site: str | None):
        if site:
            self.recorder.set_metadata(board, site=site)
        if top_rgb is None and bot_rgb is None:
            return
        self._ocr_busy = True

        def run():
            try:
                white_name, black_name, has_clocks = players.read_players_with_clocks(top_rgb, bot_rgb, white_bottom)
                self.recorder.set_metadata(board, white=white_name, black=black_name, site=site)
                ocr_match = fairplay.check_ocr_online_match(site, white_name, black_name, has_clocks=has_clocks)
                if ocr_match is not None and self.running:
                    self.running = False
                    self.q.put(("blocked", ocr_match))
            except Exception:
                pass
            finally:
                self._ocr_busy = False

        threading.Thread(target=run, daemon=True).start()

    # ---------- Hintergrund: Scannen ----------
    def worker(self):
        import hints
        b = self.cfg["board"]
        region = {"left": b["left"], "top": b["top"], "width": b["width"], "height": b["height"]}
        cx, cy = b["left"] + b["width"] // 2, b["top"] + b["height"] // 2
        start_map = chess.Board().piece_map()
        last_fen = None
        ocr_board = None
        ocr_attempts = 0
        with MSS() as sct:
            bounds = winutil.monitor_for_rect(b, sct.monitors)
            top_rect, bot_rect = players.strip_rects(b, bounds)
            while self.running:
                t0 = time.time()
                if os.path.exists(config.STOP_FLAG):      # "Overlay stoppen" in der App
                    try:
                        os.remove(config.STOP_FLAG)
                    except OSError:
                        pass
                    self.q.put(("quit",))
                    return

                # Online-Match-Blocker: unabhaengig von allen Einstellungen pruefen
                online_match = fairplay.check_online_match(board=b)
                if online_match is not None:
                    self.running = False
                    self.q.put(("blocked", online_match))
                    return
                while not self.cmd.empty():
                    c = self.cmd.get()
                    if c[0] == "flip_turn":
                        self.tracker.flip_turn()
                    elif c[0] == "flip_board":
                        self.recorder.flush()
                        self.white_bottom = not self.white_bottom
                        self.tracker.reset()
                    elif c[0] == "reset":
                        self.recorder.flush()
                        self.tracker.reset()
                    elif c[0] == "reconfigure":
                        self._queue_reconfigure(c[1])
                    last_fen = None
                    self._queue_analysis(None, self.white_bottom, reset_prev=True)

                prev_board = self.tracker.board
                need_strips = (
                    not self._ocr_busy
                    and prev_board is not None
                    and (
                        (ocr_board is not prev_board and len(prev_board.move_stack) >= 1)
                        or (ocr_board is prev_board and ocr_attempts == 1
                            and len(prev_board.move_stack) >= 4
                            and self.recorder.needs_players(prev_board))
                    )
                )

                if not self.overlay.capture_safe:
                    self.capture_ok.clear()
                    self.q.put(("hide",))
                    self.capture_ok.wait(0.5)
                img = np.asarray(sct.grab(region))[..., [2, 1, 0]]
                top_rgb = np.asarray(sct.grab(top_rect))[..., [2, 1, 0]] if (need_strips and top_rect) else None
                bot_rgb = np.asarray(sct.grab(bot_rect))[..., [2, 1, 0]] if (need_strips and bot_rect) else None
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
                my_color = None
                if self.cfg["my_side"] != "both":
                    my_color = next(c for c in (chess.WHITE, chess.BLACK)
                                    if hints.is_my_turn(c, self.cfg["my_side"], self.white_bottom))
                saved = self.recorder.observe(board, my_color)
                if saved:
                    self.q.put(("status", t("ov.saved", name=os.path.basename(saved))))

                if board is not None and need_strips and board is prev_board:
                    if ocr_board is not board:
                        ocr_board = board
                        ocr_attempts = 0
                    ocr_attempts += 1
                    site = winutil.detect_site(winutil.window_title_at(cx, cy))
                    self._start_name_ocr(board, top_rgb, bot_rgb, self.white_bottom, site)

                if board is not None and board.fen() != last_fen:
                    last_fen = board.fen()
                    if board.is_game_over():
                        self._queue_analysis(None, self.white_bottom)
                        self.q.put(("analysis", None, None, self.white_bottom))
                        self.q.put(("status", t("ov.game_over", result=board.result())))
                    else:
                        self._queue_analysis(board, self.white_bottom)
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
                elif kind == "depth_status":
                    self._last_depth = msg[1]
                    self.overlay.status(self._status_text(msg[1]))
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
                elif kind == "blocked":
                    self._blocked_match = msg[1]
                    fairplay.record_block(msg[1])
                    self.quit()
                    return
                elif kind == "quit":
                    self.quit()
                    return
        except queue.Empty:
            pass
        now = time.time()
        if now - self._last_mtime_check >= 1.0:
            self._last_mtime_check = now
            mt = self._read_cfg_mtime()
            if mt != self._cfg_mtime and not (self.settings_win is not None and self.settings_win.exists()):
                self._cfg_mtime = mt
                try:
                    self.apply_settings(config.load())
                except Exception:
                    pass
        self.root.after(30, self.poll)

    def quit(self):
        self.running = False
        self._stop_hotkeys()
        with self._eng_cond:
            self._eng_cond.notify_all()
        try:
            self.recorder.flush()
        except Exception:
            pass
        self._engine_thread.join(timeout=2.0)
        self.root.destroy()

    def run(self):
        self.root.mainloop()
        if self._blocked_match is not None:
            fairplay.show_blocked_warning(self._blocked_match.site, board=self.cfg.get("board"))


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
    fairplay.clear_block()
    match = fairplay.check_online_match(board=cfg.get("board"))
    if match is not None:
        fairplay.record_block(match)
        print(t("fp.warning_body", site=match.site))
        fairplay.show_blocked_warning(match.site, board=cfg.get("board"))
        return
    if not cfg["board"] or not os.path.exists(config.TEMPLATES_PATH):
        return _error_box(t("err.not_calibrated"))
    if not os.path.exists(cfg["stockfish_path"]):
        return _error_box(t("err.no_stockfish", path=cfg["stockfish_path"]))
    App(cfg).run()


def main():
    ap = argparse.ArgumentParser(description="Stockfish training overlay")
    ap.add_argument("--calibrate", action="store_true", help="Recalibrate board (automatic or manual)")
    ap.add_argument("--manual", action="store_true", help="Skip automatic board detection")
    args = ap.parse_args()
    cfg = config.load()

    if args.calibrate or not cfg["board"] or not os.path.exists(config.TEMPLATES_PATH):
        import calibrate
        print("Calibration: searching for a starting-position board across all monitors ...")
        time.sleep(1.5)
        if not calibrate.run(cfg, auto=not args.manual):
            print("Calibration canceled.")
            return
        print(f"Saved. White at bottom: {cfg['white_bottom']}")
        if args.calibrate:
            return

    fairplay.clear_block()
    match = fairplay.check_online_match(board=cfg.get("board"))
    if match is not None:
        fairplay.record_block(match)
        print(t("fp.warning_body", site=match.site))
        fairplay.show_blocked_warning(match.site, board=cfg.get("board"))
        return

    if not os.path.exists(cfg["stockfish_path"]):
        print(f"Stockfish not found: {cfg['stockfish_path']}\n"
              "-> Download Stockfish from https://stockfishchess.org/download/ into the 'stockfish' folder "
              "or update 'stockfish_path' in config.json.")
        sys.exit(1)
    App(cfg).run()


if __name__ == "__main__":
    main()
