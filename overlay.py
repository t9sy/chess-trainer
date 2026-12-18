"""Transparentes Overlay ueber dem Brett (Pfeile/Felder) + Info-Panel (Bewertung, Varianten, Zugbewertung)."""
from __future__ import annotations

import math
import time
import tkinter as tk
from typing import Literal

import chess

import hints
import hotkeys
import i18n
from i18n import fig, font, t
import winutil
from vision import square_to_visual

KEY = "#ff00fe"          # wird transparent geschaltet
PBG, PFG, MUTED = "#1e1f22", "#e6e7ea", "#8a8f98"


class Overlay:
    def __init__(self, root: tk.Tk, cfg: dict, on_settings, on_analysis=None):
        self.root = root
        self.cfg = cfg
        b = cfg["board"]
        self.l, self.t, self.w, self.h = b["left"], b["top"], b["width"], b["height"]
        self.visible = True

        # Zustand fuer Anzeige
        self.analysis = None
        self.grade: hints.Grade | None = None
        self.white_bottom = cfg["white_bottom"]
        self.revealed_fen = None       # F7 gedrueckt fuer diese Stellung
        self.shown_at = 0.0            # Zeitpunkt, ab dem die aktuelle Stellung gilt
        self._timer: str | None = None

        # --- Pfeil-Fenster ---
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.configure(bg=KEY)
        self.win.attributes("-topmost", True)
        try:
            self.win.attributes("-transparentcolor", KEY)
        except tk.TclError:
            pass   # nur Windows
        self.win.attributes("-alpha", cfg["overlay_alpha"])
        self.cv = tk.Canvas(self.win, width=self.w, height=self.h, bg=KEY, highlightthickness=0)
        self.cv.pack()
        winutil.set_window_rect(self.win, self.l, self.t, self.w, self.h, topmost=True, noactivate=True)
        winutil.make_click_through(self.win)
        self.capture_safe = winutil.exclude_from_capture(self.win)

        # --- Info-Panel ---
        p = self.panel = tk.Toplevel(root)
        p.overrideredirect(True)
        p.attributes("-topmost", True)
        p.attributes("-alpha", 0.94)
        p.configure(bg=PBG)
        monitors = None
        try:
            import mss
            _mss = getattr(mss, "MSS", None) or mss.mss
            with _mss() as sct:
                monitors = list(sct.monitors)
        except Exception:
            pass
        px, py = winutil.panel_position(b, monitors)
        winutil.set_window_rect(p, px, py, topmost=True, noactivate=True)
        head = tk.Frame(p, bg=PBG)
        head.pack(fill="x", padx=8, pady=(6, 0))
        self.title = tk.Label(head, text="♞ Chess Trainer", bg=PBG, fg=MUTED, font=font(9))
        self.title.pack(side="left")
        gear = tk.Label(head, text="⚙", bg=PBG, fg=PFG, font=("Segoe UI", 13), cursor="hand2")
        gear.pack(side="right")
        gear.bind("<Button-1>", lambda e: on_settings())
        if on_analysis:
            stats = tk.Label(head, text="📊", bg=PBG, fg=PFG, font=("Segoe UI", 12), cursor="hand2")
            stats.pack(side="right", padx=(0, 4))
            stats.bind("<Button-1>", lambda e: on_analysis())
        self.mode_lbl = tk.Label(head, text="", bg=PBG, fg=MUTED, font=font(8))
        self.mode_lbl.pack(side="right", padx=6)

        # Rechts-nach-links-Sprachen: Texte rechtsbuendig
        side: Literal["e", "w"] = "e" if i18n.is_rtl() else "w"
        just: Literal["right", "left"] = "right" if i18n.is_rtl() else "left"
        self.eval_lbl = tk.Label(p, text=t("ov.waiting"), bg=PBG, fg=PFG, font=font(20, "bold"))
        self.eval_lbl.pack(anchor=side, padx=8)
        self.sugg_lbl = tk.Label(p, text="", bg=PBG, fg="#7fd6a0", font=font(11, "bold"), justify=just)
        self.sugg_lbl.pack(anchor=side, padx=8)
        self.grade_lbl = tk.Label(p, text="", bg=PBG, fg=PFG, font=font(11, "bold"), justify=just)
        self.grade_lbl.pack(anchor=side, padx=8)
        self.lines_lbl = tk.Label(p, text="", bg=PBG, fg="#d0d3d8", justify="left", font=("Consolas", 10),
                                  wraplength=380)
        self.lines_lbl.pack(anchor="w", padx=8, pady=(2, 2))
        self.status_lbl = tk.Label(p, text="", bg=PBG, fg=MUTED, justify=just, font=font(8), wraplength=420)
        self.status_lbl.pack(anchor=side, padx=8, pady=(0, 6))
        for wdg in (p, head, self.title, self.eval_lbl, self.lines_lbl):
            wdg.bind("<ButtonPress-1>", self._start_move)
            wdg.bind("<B1-Motion>", self._move)
        p.update_idletasks()
        winutil.exclude_from_capture(p)
        self.apply_settings(cfg)

    # ---------- Panel verschieben ----------
    def _start_move(self, e):
        self._drag = (e.x_root - self.panel.winfo_x(), e.y_root - self.panel.winfo_y())

    def _move(self, e):
        dx, dy = self._drag
        winutil.set_window_rect(self.panel, e.x_root - dx, e.y_root - dy, topmost=True, noactivate=True)

    # ---------- Sichtbarkeit ----------
    def _panel_should_show(self):
        return self.visible and self.cfg["panel_visible"]

    def toggle(self):
        self.visible = not self.visible
        self._sync_visibility()

    def _sync_visibility(self):
        for w, show in ((self.win, self.visible), (self.panel, self._panel_should_show())):
            if show:
                w.deiconify()
                w.attributes("-topmost", True)
            else:
                w.withdraw()
        if self.visible:
            winutil.set_window_rect(self.win, self.l, self.t, self.w, self.h, topmost=True, noactivate=True)

    def hide_for_capture(self, hide: bool):
        """Nur noetig, falls Windows den Capture-Ausschluss nicht kann (aelter als Win10 2004)."""
        if self.capture_safe or not self.visible:
            return
        (self.win.withdraw if hide else self.win.deiconify)()

    # ---------- Einstellungen ----------
    def apply_settings(self, cfg: dict):
        self.cfg = cfg
        self.win.attributes("-alpha", cfg["overlay_alpha"])
        mode = cfg["hint_mode"]
        if mode == "always":
            mode_txt = ""
        elif mode == "hotkey":
            rev_key = hotkeys.format_key(cfg.get("hotkeys", {}).get("reveal"))
            mode_txt = t("ov.mode.hotkey_key", key=rev_key) if rev_key else t("ov.mode.hotkey_none")
        else:
            mode_txt = t(f"ov.mode.{mode}")
        if cfg["strength_mode"] == "elo":
            mode_txt = f"Elo {cfg['elo']}  " + mode_txt
        elif cfg["strength_mode"] == "skill":
            mode_txt = f"Skill {cfg['skill']}  " + mode_txt
        self.mode_lbl.config(text=mode_txt.strip())
        self._sync_visibility()
        self.redraw()

    # ---------- Daten rein ----------
    def set_state(self, analysis, grade, white_bottom: bool):
        new_pos = analysis is None or self.analysis is None or analysis.fen != self.analysis.fen
        self.analysis, self.white_bottom = analysis, white_bottom
        if grade is not None or new_pos:
            self.grade = grade
        if new_pos:
            self.shown_at = time.time()
        self.redraw()

    def reveal(self):
        if self.analysis is not None:
            self.revealed_fen = self.analysis.fen
            self.redraw()

    def status(self, text: str):
        self.status_lbl.config(text=text)

    # ---------- Zeichnen ----------
    def _center(self, sq: int):
        r, c = square_to_visual(sq, self.white_bottom)
        cw, ch = self.w / 8, self.h / 8
        return c * cw + cw / 2, r * ch + ch / 2

    def _square_box(self, sq: int, color: str, width: float):
        r, c = square_to_visual(sq, self.white_bottom)
        cw, ch = self.w / 8, self.h / 8
        inset = width / 2 + 1
        self.cv.create_rectangle(c * cw + inset, r * ch + inset, (c + 1) * cw - inset, (r + 1) * ch - inset,
                                 outline=color, width=width)

    def _arrow(self, move: chess.Move, color: str, width: float):
        x0, y0 = self._center(move.from_square)
        x1, y1 = self._center(move.to_square)
        ang = math.atan2(y1 - y0, x1 - x0)
        head = width * 2.6
        xe, ye = x1 - math.cos(ang) * head * 0.8, y1 - math.sin(ang) * head * 0.8
        self.cv.create_line(x0, y0, xe, ye, fill=color, width=width, capstyle="round")
        pts = [x1, y1,
               x1 - head * math.cos(ang - 0.45), y1 - head * math.sin(ang - 0.45),
               x1 - head * math.cos(ang + 0.45), y1 - head * math.sin(ang + 0.45)]
        self.cv.create_polygon(pts, fill=color, outline=color)
        if move.promotion:
            self.cv.create_text(x1, y1, text=chess.piece_symbol(move.promotion).upper(),
                                fill="white", font=("Segoe UI", max(8, int(width * 1.6)), "bold"))

    def redraw(self):
        if self._timer:
            self.root.after_cancel(self._timer)
            self._timer = None
        self.cv.delete("all")
        cfg, a = self.cfg, self.analysis
        revealed = a is not None and self.revealed_fen == a.fen
        arrows = hints.arrows_to_show(cfg, a, self.grade, self.white_bottom, revealed)

        # Verzoegerung (nur Modus "immer")
        waiting = 0.0
        if arrows and cfg["hint_mode"] == "always" and cfg["hint_delay"] > 0:
            waiting = cfg["hint_delay"] - (time.time() - self.shown_at)
            if waiting > 0:
                self._timer = self.root.after(int(min(waiting, 1.0) * 1000) + 20, self.redraw)
                arrows = []

        base = min(self.w, self.h) / 8 / 6 * cfg["arrow_width"]
        style = cfg["arrow_style"]
        colors = cfg["arrow_colors"]
        for move, idx in reversed(arrows):    # bester Zug zuletzt -> liegt oben
            col = colors[idx % len(colors)]
            wdt = base * (1.0 if idx == 0 else 0.65)
            if style in ("squares", "both"):
                self._square_box(move.from_square, col, max(2.0, wdt * 0.6))
                self._square_box(move.to_square, col, max(2.0, wdt * 0.6))
            if style in ("arrows", "both"):
                self._arrow(move, col, wdt)

        self._update_panel(a, arrows, waiting)

    def _update_panel(self, a, arrows, waiting):
        cfg = self.cfg
        if a is None:
            for lbl in (self.sugg_lbl, self.lines_lbl, self.grade_lbl):
                lbl.config(text="")
            return
        ev = a.lines[0].score_text if (a.lines and cfg["show_eval"]) else ""
        to_move = t("ov.to_move.white" if a.turn else "ov.to_move.black")
        self.eval_lbl.config(text=f"{ev}   {to_move}".strip())

        mine = hints.is_my_turn(a.turn, cfg["my_side"], self.white_bottom)
        sugg = ""
        if waiting > 0:
            sugg = t("ov.hint_in", n=math.ceil(waiting))
        elif cfg["hint_mode"] == "hotkey" and mine and not arrows:
            rev_key = hotkeys.format_key(cfg.get("hotkeys", {}).get("reveal"))
            sugg = t("ov.press_key", key=rev_key) if rev_key else t("ov.no_hint_key")
        elif a.suggestion is not None and arrows and cfg["hint_mode"] != "after_move":
            sugg = t("ov.suggestion", strength=a.strength_text, move=fig(a.suggestion_san))
        self.sugg_lbl.config(text=sugg)

        g = self.grade
        if g is not None and cfg["show_grade"]:
            txt = t("ov.your_move", move=fig(g.move_san), label=g.label)
            if g.played_move != g.best_move:
                txt += "\n" + t("ov.better", move=fig(g.best_san), n=f"{g.loss:.0f}")
            self.grade_lbl.config(text=txt, fg=g.color)
        else:
            self.grade_lbl.config(text="")

        # Varianten nicht verraten, solange der Hinweis noch verborgen sein soll
        hide_lines = mine and cfg["hint_mode"] in ("after_move", "hotkey") and not arrows
        hide_lines = hide_lines or waiting > 0
        if cfg["show_lines"] and a.lines and not hide_lines:
            self.lines_lbl.config(text="\n".join(
                f"{i + 1}. [{ln.score_text:>6}]  {fig(ln.pv_san)}" for i, ln in enumerate(a.lines)))
        else:
            self.lines_lbl.config(text="")
