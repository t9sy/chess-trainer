"""Konfigurierbare Hotkeys fuer das Live-Overlay.

Kanonisches Format (kompatibel mit pynput.keyboard.GlobalHotKeys):
  - deaktiviert: ""
  - Sondertasten: "<f7>", "<space>", "<ctrl>+<shift>+<tab>" ...
  - Buchstaben/Ziffern: "h", "<alt>+h", "<ctrl>+1" ...
"""
from __future__ import annotations

import re
import sys

ACTIONS: tuple[str, ...] = (
    "settings",
    "reveal",
    "toggle",
    "flip_turn",
    "flip_board",
    "reset",
    "quit",
)

DEFAULTS: dict[str, str] = {
    "settings": "<f6>",
    "reveal": "<f7>",
    "toggle": "<f8>",
    "flip_turn": "<f9>",
    "flip_board": "<f10>",
    "reset": "<f11>",
    "quit": "<f12>",
}

MOD_ORDER: tuple[str, ...] = ("ctrl", "alt", "shift")

MOD_ALIASES: dict[str, str] = {
    "ctrl": "ctrl",
    "control": "ctrl",
    "strg": "ctrl",
    "alt": "alt",
    "option": "alt",
    "shift": "shift",
    "umschalt": "shift",
}

SPECIAL_KEYS: set[str] = (
    {f"f{i}" for i in range(1, 21)}
    | {
        "space",
        "tab",
        "enter",
        "backspace",
        "delete",
        "insert",
        "home",
        "end",
        "page_up",
        "page_down",
        "up",
        "down",
        "left",
        "right",
        "pause",
        "scroll_lock",
        "print_screen",
    }
)

KEY_ALIASES: dict[str, str] = {
    "return": "enter",
    "kp_enter": "enter",
    "spacebar": "space",
    " ": "space",
    "back_space": "backspace",
    "bksp": "backspace",
    "bs": "backspace",
    "del": "delete",
    "kp_delete": "delete",
    "ins": "insert",
    "kp_insert": "insert",
    "pgup": "page_up",
    "pageup": "page_up",
    "prior": "page_up",
    "kp_prior": "page_up",
    "pgdn": "page_down",
    "pagedown": "page_down",
    "next": "page_down",
    "kp_next": "page_down",
    "arrowup": "up",
    "kp_up": "up",
    "arrowdown": "down",
    "kp_down": "down",
    "arrowleft": "left",
    "kp_left": "left",
    "arrowright": "right",
    "kp_right": "right",
    "kp_home": "home",
    "kp_end": "end",
    "print": "print_screen",
    "prtsc": "print_screen",
    "sys_req": "print_screen",
    "scrolllock": "scroll_lock",
    "break": "pause",
}

# Erlaubte einzelne druckbare ASCII-Tasten (ohne '+', '<', '>', Leerzeichen)
ALLOWED_CHARS: set[str] = set("abcdefghijklmnopqrstuvwxyz0123456789`-=[]\\;',./")

DISPLAY_NAMES: dict[str, str] = {
    "ctrl": "Ctrl",
    "alt": "Alt",
    "shift": "Shift",
    "space": "Space",
    "tab": "Tab",
    "enter": "Enter",
    "backspace": "Backspace",
    "delete": "Del",
    "insert": "Ins",
    "home": "Home",
    "end": "End",
    "page_up": "PgUp",
    "page_down": "PgDn",
    "up": "Up",
    "down": "Down",
    "left": "Left",
    "right": "Right",
    "pause": "Pause",
    "scroll_lock": "ScrollLock",
    "print_screen": "PrtSc",
}

TK_MODIFIER_SYMS: set[str] = {
    "Control_L", "Control_R",
    "Alt_L", "Alt_R", "ISO_Level3_Shift", "Mode_switch",
    "Shift_L", "Shift_R",
    "Win_L", "Win_R", "Super_L", "Super_R", "Meta_L", "Meta_R",
    "Caps_Lock", "Num_Lock",
}

TK_PUNCT_SYMS: dict[str, str] = {
    "minus": "-",
    "equal": "=",
    "bracketleft": "[",
    "bracketright": "]",
    "backslash": "\\",
    "semicolon": ";",
    "apostrophe": "'",
    "quoteright": "'",
    "comma": ",",
    "period": ".",
    "slash": "/",
    "grave": "`",
    "KP_0": "0", "KP_1": "1", "KP_2": "2", "KP_3": "3", "KP_4": "4",
    "KP_5": "5", "KP_6": "6", "KP_7": "7", "KP_8": "8", "KP_9": "9",
    "KP_Divide": "/", "KP_Subtract": "-", "KP_Decimal": ".",
}


def normalize(raw: str | None) -> str | None:
    """Wandelt eine Tastenkombination ('<f7>', 'Alt+H', '') in das kanonische Format um (oder None bei Fehler)."""
    if raw is None:
        return None
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if s == "" or s.lower() in ("none", "off", "disabled", "-"):
        return ""

    parts = [p.strip() for p in s.split("+")]
    if any(p == "" for p in parts):
        return None

    mods: set[str] = set()
    main_key: str | None = None

    for part in parts:
        token = part[1:-1].strip().lower() if (part.startswith("<") and part.endswith(">") and len(part) > 2) else part.lower()
        if token in MOD_ALIASES:
            mods.add(MOD_ALIASES[token])
            continue
        if main_key is not None:
            return None  # mehr als eine Haupttaste

        mapped = KEY_ALIASES.get(token, token)
        if re.fullmatch(r"f([1-9]|1\d|20)", mapped):
            main_key = f"<{mapped}>"
        elif mapped in SPECIAL_KEYS:
            main_key = f"<{mapped}>"
        elif len(mapped) == 1 and mapped in ALLOWED_CHARS:
            main_key = mapped
        else:
            return None

    if main_key is None:
        return None  # nur Modifikatoren wie 'Ctrl+Shift' sind unvollstaendig

    ordered_mods = [f"<{m}>" for m in MOD_ORDER if m in mods]
    return "+".join(ordered_mods + [main_key])


def format_key(spec: str | None) -> str:
    """Formatiert '<ctrl>+<shift>+h' -> 'Ctrl+Shift+H', '<f7>' -> 'F7', '' -> ''."""
    norm = normalize(spec) if spec else ""
    if not norm:
        return ""
    out: list[str] = []
    for part in norm.split("+"):
        if part.startswith("<") and part.endswith(">"):
            inner = part[1:-1]
            if inner in DISPLAY_NAMES:
                out.append(DISPLAY_NAMES[inner])
            elif re.fullmatch(r"f\d+", inner):
                out.append(inner.upper())
            else:
                out.append(inner.capitalize())
        else:
            out.append(part.upper())
    return "+".join(out)


def normalize_map(stored: dict | None) -> dict[str, str]:
    """Erzeugt eine vollstaendige, konfliktfreie Hotkey-Zuordnung fuer alle ACTIONS."""
    out = dict(DEFAULTS)
    explicit: set[str] = set()
    if isinstance(stored, dict):
        for k in ACTIONS:
            if k in stored:
                norm = normalize(stored[k])
                if norm is not None:
                    out[k] = norm
                    explicit.add(k)

    # Konflikte aufloesen: explizit gesetzte Tasten haben Vorrang vor unveraenderten Defaults
    used: set[str] = set()
    for k in [a for a in ACTIONS if a in explicit] + [a for a in ACTIONS if a not in explicit]:
        val = out[k]
        if not val:
            continue
        if val in used:
            out[k] = ""
        else:
            used.add(val)
    return out


def assign(current: dict[str, str], action: str, new_spec: str) -> dict[str, str]:
    """Setzt den Hotkey fuer `action` und loest Doppelbelegungen automatisch auf."""
    if action not in ACTIONS:
        raise ValueError(f"Unknown hotkey action: {action}")
    norm = normalize(new_spec)
    if norm is None:
        raise ValueError(f"Invalid hotkey: {new_spec}")
    out = normalize_map(current)
    for k in ACTIONS:
        if k != action and norm and out[k] == norm:
            out[k] = ""
    out[action] = norm
    return out


def from_tk_event(event) -> str | None:
    """Konvertiert ein Tkinter-<KeyPress>-Event:
      - 'CANCEL' bei alleinigem Escape
      - None bei reinem Modifikator oder nicht unterstuetzter Taste
      - sonst kanonischer Hotkey-String
    """
    sym = getattr(event, "keysym", "") or ""
    if sym in TK_MODIFIER_SYMS:
        return None

    state = int(getattr(event, "state", 0) or 0)
    ctrl = bool(state & 0x0004)
    shift = bool(state & 0x0001)
    alt = bool(state & 0x20000) if sys.platform == "win32" else bool(state & 0x0008)

    if sym == "Escape":
        return "CANCEL" if not (ctrl or alt or shift) else None

    key_token: str | None = None
    low = sym.lower()
    if sym in TK_PUNCT_SYMS:
        key_token = TK_PUNCT_SYMS[sym]
    elif low in KEY_ALIASES:
        key_token = KEY_ALIASES[low]
    elif low in SPECIAL_KEYS or re.fullmatch(r"f([1-9]|1\d|20)", low):
        key_token = low
    elif len(low) == 1 and low in ALLOWED_CHARS:
        key_token = low
    elif sys.platform == "win32":
        kc = int(getattr(event, "keycode", 0) or 0)
        if 0x30 <= kc <= 0x39 or 0x41 <= kc <= 0x5A:
            key_token = chr(kc).lower()
        elif 0x70 <= kc <= 0x83:
            key_token = f"f{kc - 0x6F}"

    if key_token is None:
        return None

    parts: list[str] = []
    if ctrl:
        parts.append("<ctrl>")
    if alt:
        parts.append("<alt>")
    if shift:
        parts.append("<shift>")
    parts.append(key_token)
    return normalize("+".join(parts))


def summary(hk_map: dict[str, str] | None, sep: str = "  ") -> str:
    """Kompakte Statuszeile aller aktiven Hotkeys in der aktuellen Sprache."""
    import i18n
    m = normalize_map(hk_map)
    items = [f"{format_key(m[a])} {i18n.t(f'hk.short.{a}')}" for a in ACTIONS if m.get(a)]
    return sep.join(items) if items else i18n.t("hk.none_active")
