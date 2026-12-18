"""Flashing on-screen anti-cheat warning popup for the online match blocker."""
from __future__ import annotations

from i18n import font, t
import logutil
import winutil

logger = logutil.get_logger(__name__)


def show_blocked_warning(site: str, board: dict | None = None, duration_ms: int = 5500) -> None:
    """Displays a flashing topmost warning banner when an online match blocks the overlay."""
    try:
        import tkinter as tk
    except Exception:
        return

    try:
        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg="#ff3b30")

        outer = tk.Frame(root, bg="#ff3b30", padx=4, pady=4)
        outer.pack(fill="both", expand=True)
        inner = tk.Frame(outer, bg="#1d1113", padx=24, pady=18)
        inner.pack(fill="both", expand=True)

        header = tk.Label(
            inner,
            text="⚠  " + t("fp.warning_title"),
            bg="#1d1113",
            fg="#ff5c5c",
            font=font(15, "bold"),
            justify="center",
        )
        header.pack(pady=(0, 8))

        body = tk.Label(
            inner,
            text=t("fp.warning_body", site=site),
            bg="#1d1113",
            fg="#f4f4f6",
            font=font(11),
            wraplength=480,
            justify="center",
        )
        body.pack(pady=(0, 14))

        btn = tk.Button(
            inner,
            text=t("fp.dismiss"),
            command=root.destroy,
            relief="flat",
            bg="#ff3b30",
            fg="white",
            activebackground="#d92626",
            activeforeground="white",
            font=font(10, "bold"),
            padx=18,
            pady=5,
            cursor="hand2",
        )
        btn.pack()

        root.update_idletasks()
        w = max(500, root.winfo_reqwidth())
        h = max(170, root.winfo_reqheight())

        monitors = None
        try:
            import mss
            mss_cls = getattr(mss, "MSS", None) or mss.mss
            with mss_cls() as sct:
                monitors = list(sct.monitors)
        except Exception:
            pass

        mon = winutil.monitor_for_rect(board, monitors) if (board and monitors) else (
            monitors[1] if (monitors and len(monitors) > 1) else (monitors[0] if monitors else None)
        )
        if mon:
            px = int(mon["left"]) + (int(mon["width"]) - w) // 2
            py = int(mon["top"]) + max(40, (int(mon["height"]) - h) // 3)
        else:
            px = max(40, (root.winfo_screenwidth() - w) // 2)
            py = max(40, (root.winfo_screenheight() - h) // 3)
        winutil.set_window_rect(root, px, py, w, h, topmost=True)

        flashes = {"n": 0}
        palette = [
            ("#ff3b30", "#2b1014", "#ff6b6b"),
            ("#ff9500", "#1a1113", "#ffd166"),
        ]

        def pulse() -> None:
            border_c, bg_c, head_c = palette[flashes["n"] % len(palette)]
            flashes["n"] += 1
            try:
                root.configure(bg=border_c)
                outer.configure(bg=border_c)
                inner.configure(bg=bg_c)
                header.configure(bg=bg_c, fg=head_c)
                body.configure(bg=bg_c)
            except tk.TclError:
                return
            root.after(280, pulse)

        root.bind("<Escape>", lambda _e: root.destroy())
        root.bind("<Return>", lambda _e: root.destroy())
        inner.bind("<Button-1>", lambda _e: root.destroy())
        root.after(280, pulse)
        root.after(duration_ms, root.destroy)
        root.focus_force()
        root.mainloop()
    except Exception:
        logger.debug("Could not display blocked warning dialog", exc_info=True)
