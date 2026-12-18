"""Kalibrierung: Brett automatisch auf allen Monitoren erkennen; nur falls nichts gefunden
wird, den Nutzer auf einem beliebigen Monitor ein Rechteck ziehen lassen."""
from __future__ import annotations

import os
from typing import Any
import numpy as np

import config
from i18n import font, t
import winutil
from vision import Recognizer, detect_start_board_across_monitors, refine_board_rect


def capture_all_monitors() -> list[tuple[int, dict, np.ndarray]]:
    """Erstellt Screenshots aller angeschlossenen physischen Monitore.
    Gibt [(monitor_index, monitor_rect, rgb_image), ...] zurueck."""
    import mss

    mss_cls = getattr(mss, "MSS", None) or mss.mss
    with mss_cls() as sct:
        if len(sct.monitors) > 1:
            mons = list(enumerate(sct.monitors[1:], start=1))
        elif sct.monitors:
            mons = [(0, sct.monitors[0])]
        else:
            return []
        captures: list[tuple[int, dict, np.ndarray]] = []
        for idx, mon in mons:
            shot = np.asarray(sct.grab(mon))[..., [2, 1, 0]]   # BGRA -> RGB
            captures.append((idx, dict(mon), shot))
        return captures


def save_calibration(
    cfg: dict,
    mon_idx: int,
    mon: dict,
    rect: tuple[int, int, int, int],
    rec: Recognizer,
    white_bottom: bool,
    *,
    templates_path: str | None = None,
    save_cfg: bool = True,
) -> dict:
    """Speichert gelernte Templates und globale Bildschirmkoordinaten des Bretts."""
    left, top, w, h = (int(v) for v in rect)
    rec.save(templates_path or config.TEMPLATES_PATH)
    cfg["monitor"] = int(mon_idx)
    cfg["board"] = {
        "left": left + int(mon["left"]),
        "top": top + int(mon["top"]),
        "width": w,
        "height": h,
    }
    cfg["white_bottom"] = bool(white_bottom)
    if save_cfg:
        config.save(cfg)
    return cfg["board"]


def auto_calibrate(
    cfg: dict,
    captures: list[tuple[int, dict, np.ndarray]],
    *,
    templates_path: str | None = None,
    save_cfg: bool = True,
) -> bool:
    """Versucht, das Brett in Grundstellung automatisch auf einem der Monitore zu erkennen."""
    hit = detect_start_board_across_monitors(captures, float(cfg.get("fg_threshold", 30.0)))
    if hit is None:
        return False
    mon_idx, mon, rect, rec, white_bottom = hit
    save_calibration(
        cfg, mon_idx, mon, rect, rec, white_bottom,
        templates_path=templates_path, save_cfg=save_cfg,
    )
    return True


def _write_result_mode(mode: str):
    path = os.environ.get("CT_CAL_RESULT")
    if not path:
        return
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(mode)
    except OSError:
        pass


def _run_manual(
    cfg: dict,
    captures: list[tuple[int, dict, np.ndarray]],
    *,
    auto_attempted: bool = False,
) -> bool:
    """Zeigt auf jedem Monitor ein Auswahl-Overlay, damit das Brett ueberall markiert werden kann."""
    import tkinter as tk
    from PIL import Image, ImageTk

    root = tk.Tk()
    root.withdraw()

    initial_text = t("cal.auto_not_found") if auto_attempted else t("cal.step1")
    state: dict[str, Any] = {
        "start": None,
        "drag_idx": None,
        "rect": None,
        "sel_idx": None,
        "ok": False,
    }
    overlays: list[dict[str, Any]] = []

    def set_banner(ov: dict, text: str, fill: str = "yellow"):
        cv = ov["cv"]
        cv.itemconfig(ov["info"], text=text, fill=fill)
        bbox = cv.bbox(ov["info"])
        if bbox:
            x0, y0, x1, y1 = bbox
            cv.coords(ov["bg"], x0 - 16, y0 - 8, x1 + 16, y1 + 8)
            cv.tag_raise(ov["bg"])
            cv.tag_raise(ov["info"])

    def set_all_banners(text: str, fill: str = "yellow"):
        for ov in overlays:
            set_banner(ov, text, fill=fill)

    def clear_marks():
        for ov in overlays:
            ov["cv"].delete("sel")
            ov["cv"].delete("grid")

    def draw_grid(cv, left: int, top: int, w: int, h: int):
        cv.delete("grid")
        for k in range(9):
            x = left + w * k / 8
            y = top + h * k / 8
            cv.create_line(x, top, x, top + h, fill="#00ff66", width=2, tags="grid")
            cv.create_line(left, y, left + w, y, fill="#00ff66", width=2, tags="grid")

    def clamp_pt(mon: dict, x: int, y: int) -> tuple[int, int]:
        return max(0, min(int(mon["width"]) - 1, int(x))), max(0, min(int(mon["height"]) - 1, int(y)))

    def make_handlers(ov_idx: int):
        def press(e):
            ov = overlays[ov_idx]
            clear_marks()
            state["rect"] = None
            state["sel_idx"] = None
            state["drag_idx"] = ov_idx
            state["start"] = clamp_pt(ov["mon"], e.x, e.y)
            ov["win"].focus_force()

        def drag(e):
            if state["start"] is None or state["drag_idx"] != ov_idx:
                return
            ov = overlays[ov_idx]
            cv = ov["cv"]
            cv.delete("sel")
            x0, y0 = state["start"]
            x1, y1 = clamp_pt(ov["mon"], e.x, e.y)
            cv.create_rectangle(x0, y0, x1, y1, outline="red", width=2, tags="sel")

        def release(e):
            if state["start"] is None or state["drag_idx"] != ov_idx:
                return
            ov = overlays[ov_idx]
            cv = ov["cv"]
            x0, y0 = state["start"]
            x1, y1 = clamp_pt(ov["mon"], e.x, e.y)
            state["start"] = None
            state["drag_idx"] = None
            cv.delete("sel")
            left, top = min(x0, x1), min(y0, y1)
            w, h = abs(x1 - x0), abs(y1 - y0)
            if w < 80 or h < 80:
                return
            left, top, w, h = refine_board_rect(ov["shot"], left, top, w, h)
            state["rect"] = (left, top, w, h)
            state["sel_idx"] = ov_idx
            draw_grid(cv, left, top, w, h)
            set_all_banners(t("cal.step2"), fill="yellow")
            ov["win"].focus_force()

        return press, drag, release

    def confirm(_e=None):
        if state["rect"] is None or state["sel_idx"] is None:
            return
        ov = overlays[state["sel_idx"]]
        left, top, w, h = state["rect"]
        try:
            rec, white_bottom = Recognizer.from_start_position(
                ov["shot"][top:top + h, left:left + w], float(cfg["fg_threshold"]),
            )
        except ValueError as ex:
            set_banner(ov, t("common.error", msg=ex), fill="#ff6b6b")
            return
        save_calibration(cfg, ov["mon_idx"], ov["mon"], (left, top, w, h), rec, white_bottom)
        _write_result_mode("manual")
        state["ok"] = True
        root.destroy()

    def cancel(_e=None):
        root.destroy()

    for idx, (mon_idx, mon, shot) in enumerate(captures):
        w, h = int(mon["width"]), int(mon["height"])
        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        cv = tk.Canvas(win, width=w, height=h, highlightthickness=0, cursor="cross")
        cv.pack()
        photo = ImageTk.PhotoImage(Image.fromarray(shot), master=win)
        cv.create_image(0, 0, image=photo, anchor="nw")
        bg_id = cv.create_rectangle(0, 0, 0, 0, fill="#181a1e", outline="#3a3d45", width=1)
        info_id = cv.create_text(
            w // 2, 34, fill="yellow", font=font(15, "bold"),
            text=initial_text, width=max(320, w - 80), justify="center",
        )
        ov: dict[str, Any] = {
            "win": win,
            "cv": cv,
            "photo": photo,
            "bg": bg_id,
            "info": info_id,
            "mon_idx": mon_idx,
            "mon": mon,
            "shot": shot,
        }
        overlays.append(ov)
        set_banner(ov, initial_text, fill="yellow")
        winutil.set_window_rect(win, mon["left"], mon["top"], w, h, topmost=True)

        press, drag, release = make_handlers(idx)
        cv.bind("<ButtonPress-1>", press)
        cv.bind("<B1-Motion>", drag)
        cv.bind("<ButtonRelease-1>", release)
        win.bind("<Return>", confirm)
        win.bind("<KP_Enter>", confirm)
        win.bind("<Escape>", cancel)
        win.protocol("WM_DELETE_WINDOW", cancel)

    root.bind("<Return>", confirm)
    root.bind("<KP_Enter>", confirm)
    root.bind("<Escape>", cancel)

    # Fokus auf den Monitor setzen, auf dem der Mauszeiger gerade steht
    focus_win = overlays[0]["win"]
    try:
        px, py = root.winfo_pointerxy()
        for ov in overlays:
            m = ov["mon"]
            if m["left"] <= px < m["left"] + m["width"] and m["top"] <= py < m["top"] + m["height"]:
                focus_win = ov["win"]
                break
    except Exception:
        pass
    focus_win.focus_force()
    root.mainloop()
    return bool(state["ok"])


def run(cfg: dict, *, auto: bool = True) -> bool:
    captures = capture_all_monitors()
    if not captures:
        return False
    if auto and auto_calibrate(cfg, captures):
        _write_result_mode("auto")
        return True
    return _run_manual(cfg, captures, auto_attempted=auto)
