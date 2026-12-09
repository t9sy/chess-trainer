"""Kalibrierung: Brett auf dem Bildschirm markieren und Figuren aus der Grundstellung lernen."""
import tkinter as tk

import mss

MSS = getattr(mss, "MSS", None) or mss.mss
import numpy as np
from PIL import Image, ImageTk

import config
from i18n import font, t
from vision import Recognizer, refine_board_rect


def run(cfg: dict) -> bool:
    with MSS() as sct:
        mon = sct.monitors[cfg["monitor"]]
        shot = np.asarray(sct.grab(mon))[..., [2, 1, 0]]   # BGRA -> RGB

    root = tk.Tk()
    root.overrideredirect(True)
    root.geometry(f"{mon['width']}x{mon['height']}+{mon['left']}+{mon['top']}")
    root.attributes("-topmost", True)
    cv = tk.Canvas(root, width=mon["width"], height=mon["height"], highlightthickness=0, cursor="cross")
    cv.pack()
    photo = ImageTk.PhotoImage(Image.fromarray(shot))
    cv.create_image(0, 0, image=photo, anchor="nw")
    info = cv.create_text(mon["width"] // 2, 30, fill="yellow", font=font(16, "bold"),
                          text=t("cal.step1"))

    state = {"start": None, "rect": None, "result": None, "ok": False}

    def draw_grid(l, t, w, h):
        cv.delete("grid")
        for k in range(9):
            x = l + w * k / 8
            y = t + h * k / 8
            cv.create_line(x, t, x, t + h, fill="#00ff66", width=2, tags="grid")
            cv.create_line(l, y, l + w, y, fill="#00ff66", width=2, tags="grid")

    def press(e):
        state["start"] = (e.x, e.y)
        cv.delete("grid")

    def drag(e):
        if not state["start"]:
            return
        cv.delete("sel")
        x0, y0 = state["start"]
        cv.create_rectangle(x0, y0, e.x, e.y, outline="red", width=2, tags="sel")

    def release(e):
        if not state["start"]:
            return
        x0, y0 = state["start"]
        l, t = min(x0, e.x), min(y0, e.y)
        w, h = abs(e.x - x0), abs(e.y - y0)
        cv.delete("sel")
        if w < 80 or h < 80:
            return
        l, t, w, h = refine_board_rect(shot, l, t, w, h)
        state["rect"] = (l, t, w, h)
        draw_grid(l, t, w, h)
        cv.itemconfig(info, text=t("cal.step2"))

    def confirm(_e=None):
        if not state["rect"]:
            return
        l, t, w, h = state["rect"]
        try:
            rec, white_bottom = Recognizer.from_start_position(shot[t:t + h, l:l + w], cfg["fg_threshold"])
        except ValueError as ex:
            cv.itemconfig(info, text=t("common.error", msg=ex), fill="red")
            return
        rec.save(config.TEMPLATES_PATH)
        cfg["board"] = {"left": l + mon["left"], "top": t + mon["top"], "width": w, "height": h}
        cfg["white_bottom"] = white_bottom
        config.save(cfg)
        state["ok"] = True
        root.destroy()

    cv.bind("<ButtonPress-1>", press)
    cv.bind("<B1-Motion>", drag)
    cv.bind("<ButtonRelease-1>", release)
    root.bind("<Return>", confirm)
    root.bind("<Escape>", lambda e: root.destroy())
    root.focus_force()
    root.mainloop()
    return state["ok"]
