"""Windows-spezifische Helfer: DPI, Klick-Durchlaessigkeit, Ausschluss aus Screenshots."""
import ctypes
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
