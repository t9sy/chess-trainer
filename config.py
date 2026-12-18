import json
import os
import shutil
import sys
from typing import Any

# Als exe (PyInstaller) liegen mitgelieferte Dateien in einem temporaeren Ordner (_MEIPASS),
# eigene Daten (Einstellungen, Kalibrierung, Partien) in %APPDATA%\ChessTrainer.
VERSION = "1.2.2"
FROZEN = bool(getattr(sys, "frozen", False))
HERE = os.path.dirname(os.path.abspath(__file__))
RES_DIR = getattr(sys, "_MEIPASS", HERE)
if os.environ.get("CHESS_TRAINER_DATA_DIR"):
    USER_DIR = os.path.abspath(os.environ["CHESS_TRAINER_DATA_DIR"])
elif FROZEN:
    USER_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "ChessTrainer")
else:
    USER_DIR = HERE
os.makedirs(USER_DIR, exist_ok=True)

CONFIG_PATH = os.path.join(USER_DIR, "config.json")
TEMPLATES_PATH = os.path.join(USER_DIR, "templates.npz")
GAMES_DIR = os.path.join(USER_DIR, "games")
COURSES_PROGRESS_PATH = os.path.join(USER_DIR, "courses_progress.json")
LOG_PATH = os.path.join(USER_DIR, "log.txt")
STOP_FLAG = os.path.join(USER_DIR, "overlay.stop")
BLOCKED_FLAG = os.path.join(USER_DIR, "overlay.blocked.json")
DATA_DIR = os.path.join(RES_DIR, "data")
WEB_DIR = os.path.join(RES_DIR, "web", "dist")
STOCKFISH_DEFAULT = "stockfish/stockfish.exe" if sys.platform == "win32" else "stockfish/stockfish"

DEFAULTS: dict[str, Any] = {
    # --- Engine ---
    "stockfish_path": STOCKFISH_DEFAULT,
    "strength_mode": "max",     # "max" | "elo" | "skill"
    "elo": 1500,                # 1320-3190 (Stockfish UCI_Elo)
    "skill": 10,                # 0-20 (Stockfish Skill Level)
    "think_time": 0.8,          # Sekunden pro Stellung
    "depth": 0,                 # maximale Suchtiefe, 0 = nur Zeitlimit
    "multipv": 3,               # Kandidatenzuege (nur bei voller Staerke)
    "threads": 2,
    "hash_mb": 128,

    # --- Hinweise ---
    "hint_mode": "always",      # "always" | "after_move" | "hotkey" | "off"
    "my_side": "bottom",        # "bottom" | "white" | "black" | "both"
    "hint_delay": 0.0,          # Sekunden Bedenkzeit, bevor der Pfeil erscheint
    "show_eval": True,
    "show_lines": True,
    "show_grade": True,

    # --- Darstellung ---
    "arrow_style": "arrows",    # "arrows" | "squares" | "both"
    "arrow_colors": ["#15c34a", "#2f8cff", "#f0a020"],
    "arrow_width": 1.0,         # Faktor
    "overlay_alpha": 0.75,
    "panel_visible": True,

    # --- Allgemein ---
    "monitor": 1,               # 1 = Hauptbildschirm
    "board": None,              # {"left", "top", "width", "height"}
    "white_bottom": True,
    "scan_interval": 0.25,
    "fg_threshold": 30,
    "language": "auto",         # "auto" = Systemsprache, sonst z. B. "de", "en-GB", "ja"
    "lichess_user": "",
    "chesscom_user": "",
    "sync_limit": 50,
    "auto_analyze": True,
    "hotkeys": {
        "settings": "<f6>",
        "reveal": "<f7>",
        "toggle": "<f8>",
        "flip_turn": "<f9>",
        "flip_board": "<f10>",
        "reset": "<f11>",
        "quit": "<f12>",
    },
}

# Werte, deren Aenderung die Engine betrifft
ENGINE_KEYS = ("strength_mode", "elo", "skill", "think_time", "depth", "multipv", "threads", "hash_mb")


def load() -> dict:
    import hotkeys
    cfg = dict(DEFAULTS)
    cfg["arrow_colors"] = list(DEFAULTS["arrow_colors"])
    cfg["hotkeys"] = dict(DEFAULTS["hotkeys"])
    stored: dict = {}
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                stored = raw
        except (OSError, ValueError):
            stored = {}
        cfg.update({k: v for k, v in stored.items() if k in DEFAULTS and k != "hotkeys"})
    cfg["hotkeys"] = hotkeys.normalize_map(stored.get("hotkeys") if isinstance(stored, dict) else None)
    cfg["stockfish_path"] = resolve_stockfish(str(cfg["stockfish_path"]))
    return cfg


def resolve_stockfish(p: str) -> str:
    """Eigener Pfad > STOCKFISH-Env > Datei neben den Nutzerdaten > mitgelieferte Engine > PATH."""
    candidates = [p] if os.path.isabs(p) else [os.path.join(USER_DIR, p), os.path.join(RES_DIR, p)]
    env_sf = os.environ.get("STOCKFISH")
    if env_sf and p == STOCKFISH_DEFAULT:
        candidates.insert(0, env_sf)
    candidates.append(os.path.join(RES_DIR, STOCKFISH_DEFAULT))
    for c in candidates:
        if os.path.isfile(c):
            if sys.platform != "win32" and not os.access(c, os.X_OK):
                try:
                    os.chmod(c, os.stat(c).st_mode | 0o755)
                except OSError:
                    pass
            return c
    return shutil.which("stockfish") or candidates[0]


def _is_within(path: str, base: str) -> bool:
    try:
        ap, ab = os.path.abspath(path), os.path.abspath(base)
        return os.path.commonpath([ap, ab]) == ab
    except ValueError:
        return False


def save(cfg: dict):
    import hotkeys
    out = {k: cfg[k] for k in DEFAULTS if k in cfg}
    if "hotkeys" in out:
        out["hotkeys"] = hotkeys.normalize_map(out["hotkeys"])
    sf = str(out["stockfish_path"])
    for base in (RES_DIR, USER_DIR):   # nie temporaere exe-Pfade speichern
        if _is_within(sf, base):
            out["stockfish_path"] = os.path.relpath(os.path.abspath(sf), os.path.abspath(base)).replace(os.sep, "/")
            break
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    os.replace(tmp, CONFIG_PATH)
