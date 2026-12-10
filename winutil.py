"""Windows-spezifische Helfer: DPI, Klick-Durchlaessigkeit, Ausschluss aus Screenshots, Fenstertitel."""
from __future__ import annotations

import ctypes
import os
import sys

IS_WIN = sys.platform == "win32"

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
WDA_EXCLUDEFROMCAPTURE = 0x00000011


def make_dpi_aware():
    """Damit Tk-Koordinaten = echte Bildschirmpixel (wichtig bei 125%/150% Skalierung)."""
    if not IS_WIN:
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def hwnd_of(tk_window) -> int:
    tk_window.update_idletasks()
    return ctypes.windll.user32.GetParent(tk_window.winfo_id()) or tk_window.winfo_id()


def make_click_through(tk_window):
    if not IS_WIN:
        return
    u = ctypes.windll.user32
    h = hwnd_of(tk_window)
    style = u.GetWindowLongW(h, GWL_EXSTYLE)
    u.SetWindowLongW(h, GWL_EXSTYLE,
                     style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)


def exclude_from_capture(tk_window) -> bool:
    """Overlay unsichtbar fuer Screenshots machen (Windows 10 2004+),
    sonst wuerden unsere eigenen Pfeile die Erkennung stoeren."""
    if not IS_WIN:
        return False
    try:
        return bool(ctypes.windll.user32.SetWindowDisplayAffinity(hwnd_of(tk_window), WDA_EXCLUDEFROMCAPTURE))
    except Exception:
        return False


def window_title_at(x: int, y: int) -> str:
    """Titel des obersten fremden sichtbaren Fensters an Bildschirmkoordinate (x, y)."""
    if not IS_WIN:
        return ""
    try:
        from ctypes import wintypes

        u = ctypes.windll.user32
        my_pid = os.getpid()
        found = [""]

        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                        ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

        enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(hwnd, _lparam):
            if not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
                return True
            pid = wintypes.DWORD()
            u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == my_pid:
                return True
            rc = RECT()
            if not u.GetWindowRect(hwnd, ctypes.byref(rc)):
                return True
            if rc.left <= x < rc.right and rc.top <= y < rc.bottom:
                length = u.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    u.GetWindowTextW(hwnd, buf, length + 1)
                    title = buf.value.strip()
                    if title:
                        found[0] = title
                        return False
            return True

        u.EnumWindows(enum_proc(cb), 0)
        return found[0]
    except Exception:
        return ""


def detect_site(window_title: str) -> str | None:
    """Erkennt bekannte Schach-Seiten anhand des Browser-Fenstertitels."""
    low = (window_title or "").lower()
    if "chess.com" in low:
        return "Chess.com"
    if "lichess" in low:
        return "Lichess"
    return None
