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
HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010


def make_dpi_aware():
    """Damit Tk-Koordinaten = echte Bildschirmpixel (wichtig bei 125%/150% und Multi-Monitor)."""
    if sys.platform != "win32":
        return
    try:
        # Per-Monitor V2 (-4): exakte Pixelkoordinaten auch bei gemischter Monitor-Skalierung
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def tk_geometry(left: int, top: int, width: int | None = None, height: int | None = None) -> str:
    """Erzeugt einen Tk-Geometrie-String (auch fuer negative Multi-Monitor-Koordinaten)."""
    x, y = int(round(left)), int(round(top))
    if width is not None and height is not None:
        return f"{int(round(width))}x{int(round(height))}+{x}+{y}"
    return f"+{x}+{y}"


def set_window_rect(tk_window, left: int, top: int,
                    width: int | None = None, height: int | None = None,
                    *, topmost: bool = True, noactivate: bool = False):
    """Positioniert ein Tk-Fenster exakt in virtuellen Bildschirmkoordinaten (auf jedem Monitor)."""
    x, y = int(round(left)), int(round(top))
    w = int(round(width)) if width is not None else None
    h = int(round(height)) if height is not None else None
    tk_window.geometry(tk_geometry(x, y, w, h))
    if sys.platform != "win32":
        return
    try:
        hwnd = hwnd_of(tk_window)
        flags = 0
        if w is None or h is None:
            flags |= SWP_NOSIZE
        if not topmost:
            flags |= SWP_NOZORDER
        if noactivate:
            flags |= SWP_NOACTIVATE
        insert_after = ctypes.c_void_p(HWND_TOPMOST) if topmost else ctypes.c_void_p(0)
        ctypes.windll.user32.SetWindowPos(
            ctypes.c_void_p(hwnd), insert_after, x, y, w or 0, h or 0, flags,
        )
    except Exception:
        pass


def monitor_for_rect(rect: dict, monitors: list[dict] | None) -> dict | None:
    """Gibt den physischen Monitor zurueck, auf dem rect liegt (Fallback: virtueller Desktop)."""
    if not monitors:
        return None
    phys = monitors[1:] if len(monitors) > 1 else monitors
    rx, ry = int(rect["left"]), int(rect["top"])
    w, h = int(rect["width"]), int(rect["height"])
    cx, cy = rx + w // 2, ry + h // 2
    for m in phys:
        ml, mt = int(m["left"]), int(m["top"])
        if ml <= cx < ml + int(m["width"]) and mt <= cy < mt + int(m["height"]):
            return m
    # Fallback: Monitor mit groesster Schnittflaeche
    best, best_area = monitors[0], -1
    for m in phys:
        ml, mt = int(m["left"]), int(m["top"])
        ix0, iy0 = max(rx, ml), max(ry, mt)
        ix1, iy1 = min(rx + w, ml + int(m["width"])), min(ry + h, mt + int(m["height"]))
        area = max(0, ix1 - ix0) * max(0, iy1 - iy0)
        if area > best_area:
            best_area, best = area, m
    return best


def panel_position(board: dict, monitors: list[dict] | None = None,
                   panel_w: int = 340, panel_h: int = 180, gap: int = 10) -> tuple[int, int]:
    """Berechnet eine sichtbare Startposition fuer das Info-Panel neben dem Brett."""
    bx, by = int(board["left"]), int(board["top"])
    bw = int(board["width"])
    mon = monitor_for_rect(board, monitors)
    if not mon:
        return bx + bw + gap, by
    ml, mt = int(mon["left"]), int(mon["top"])
    mr, mb = ml + int(mon["width"]), mt + int(mon["height"])
    px = bx + bw + gap
    if px + panel_w > mr:
        left_px = bx - panel_w - gap
        px = left_px if left_px >= ml else max(ml, mr - panel_w)
    py = max(mt, min(by, mb - panel_h))
    return px, py


def hwnd_of(tk_window) -> int:
    tk_window.update_idletasks()
    if sys.platform != "win32":
        return int(tk_window.winfo_id())
    return int(ctypes.windll.user32.GetParent(tk_window.winfo_id()) or tk_window.winfo_id())


def make_click_through(tk_window):
    if sys.platform != "win32":
        return
    u = ctypes.windll.user32
    h = hwnd_of(tk_window)
    style = u.GetWindowLongW(h, GWL_EXSTYLE)
    u.SetWindowLongW(h, GWL_EXSTYLE,
                     style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)


def exclude_from_capture(tk_window) -> bool:
    """Overlay unsichtbar fuer Screenshots machen (Windows 10 2004+),
    sonst wuerden unsere eigenen Pfeile die Erkennung stoeren."""
    if sys.platform != "win32":
        return False
    try:
        return bool(ctypes.windll.user32.SetWindowDisplayAffinity(hwnd_of(tk_window), WDA_EXCLUDEFROMCAPTURE))
    except Exception:
        return False


def _visible_windows_macos() -> list[tuple[int, str, dict]]:
    """Best-Effort Fensterliste unter macOS (Browser-Fenstertitel via AppleScript)."""
    try:
        import subprocess
        script = (
            'set out to ""\n'
            'tell application "System Events"\n'
            '  repeat with p in (application processes whose visible is true)\n'
            '    try\n'
            '      repeat with w in windows of p\n'
            '        set t to name of w\n'
            '        if t is not "" then set out to out & t & linefeed\n'
            '      end repeat\n'
            '    end try\n'
            '  end repeat\n'
            'end tell\n'
            'return out'
        )
        res = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=1.5)
        if res.returncode != 0:
            return []
        return [(0, ln.strip(), {"left": 0, "top": 0, "width": 0, "height": 0})
                for ln in (res.stdout or "").splitlines() if ln.strip()]
    except Exception:
        return []


def _visible_windows_linux() -> list[tuple[int, str, dict]]:
    """Best-Effort Fensterliste unter Linux (wmctrl -lG)."""
    try:
        import subprocess
        res = subprocess.run(["wmctrl", "-lG"], capture_output=True, text=True, timeout=1.5)
        if res.returncode != 0:
            return []
        out: list[tuple[int, str, dict]] = []
        for ln in (res.stdout or "").splitlines():
            parts = ln.split(None, 7)
            if len(parts) < 8:
                continue
            try:
                hwnd = int(parts[0], 16)
                wx, wy, w, h = int(parts[2]), int(parts[3]), int(parts[4]), int(parts[5])
                title = parts[7].strip()
                if title and w > 0 and h > 0:
                    out.append((hwnd, title, {"left": wx, "top": wy, "width": w, "height": h}))
            except ValueError:
                continue
        return out
    except Exception:
        return []


def visible_windows(*, skip_self: bool = True) -> list[tuple[int, str, dict]]:
    """Gibt alle sichtbaren, nicht minimierten Fenster als [(hwnd, title, rect), ...] in Z-Order zurueck."""
    if sys.platform != "win32":
        if sys.platform == "darwin":
            return _visible_windows_macos()
        if sys.platform.startswith("linux"):
            return _visible_windows_linux()
        return []
    try:
        from ctypes import wintypes

        u = ctypes.windll.user32
        my_pid = os.getpid()
        out: list[tuple[int, str, dict]] = []

        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                        ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

        enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(hwnd, _lparam):
            if not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
                return True
            if skip_self:
                pid = wintypes.DWORD()
                u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value == my_pid:
                    return True
            length = u.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            u.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.strip()
            if not title:
                return True
            rc = RECT()
            if not u.GetWindowRect(hwnd, ctypes.byref(rc)):
                return True
            w, h = rc.right - rc.left, rc.bottom - rc.top
            if w <= 0 or h <= 0:
                return True
            out.append((int(hwnd), title, {"left": int(rc.left), "top": int(rc.top), "width": int(w), "height": int(h)}))
            return True

        u.EnumWindows(enum_proc(cb), 0)
        return out
    except Exception:
        return []


def window_title_at(x: int, y: int) -> str:
    """Titel des obersten fremden sichtbaren Fensters an Bildschirmkoordinate (x, y)."""
    for _hwnd, title, rc in visible_windows(skip_self=True):
        if rc["left"] <= x < rc["left"] + rc["width"] and rc["top"] <= y < rc["top"] + rc["height"]:
            return title
    return ""


_PS_BROWSER_URL_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$hwnd = [IntPtr]([long]$env:CT_UIA_HWND)
$root = [System.Windows.Automation.AutomationElement]::FromHandle($hwnd)
if ($null -eq $root) { exit 0 }
$cond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
    [System.Windows.Automation.ControlType]::Edit
)
$edits = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
foreach ($el in $edits) {
    $pat = $null
    if ($el.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern, [ref]$pat)) {
        $val = [string]$pat.Current.Value
        if ($val -match '(?i)(^https?://|[a-z0-9-]+\.(com|org|net|io|gg|game)(/|$))') {
            [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
            Write-Output $val.Trim()
            exit 0
        }
    }
}
"""


def browser_url_for_hwnd(hwnd: int, timeout: float = 2.0) -> str:
    """Liest die aktive Adresszeilen-URL eines Browser-Fensters via Windows UI Automation."""
    if not IS_WIN or not hwnd:
        return ""
    try:
        import subprocess
        env = dict(os.environ, CT_UIA_HWND=str(int(hwnd)))
        kwargs: dict = {
            "capture_output": True,
            "text": True,
            "encoding": "utf-8",
            "timeout": timeout,
            "env": env,
        }
        if hasattr(subprocess, "CREATE_NO_WINDOW"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", _PS_BROWSER_URL_SCRIPT],
            **kwargs,
        )
        if res.returncode != 0:
            return ""
        return (res.stdout or "").strip().splitlines()[0].strip() if (res.stdout or "").strip() else ""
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
