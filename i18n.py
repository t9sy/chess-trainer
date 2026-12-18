"""Uebersetzungen fuer Overlay, Einstellungen, Kalibrierung und Server.

Die Texte liegen in locales/<code>.json und werden auch von der Web-Oberflaeche benutzt.
Fehlt ein Text in einer Sprache, wird die Rueckfallsprache (z. B. en-GB -> en-US) und dann Englisch genommen.
"""
from __future__ import annotations

import json
import locale
import os
import sys

import config

LOCALES_DIR = os.path.join(config.RES_DIR, "locales")

# Code, Name in der eigenen Sprache, Rueckfallsprache
LANGUAGES = [
    ("de", "Deutsch", "en-US"),
    ("en-US", "English (US)", None),
    ("en-GB", "English (UK)", "en-US"),
    ("fr", "Français", "en-US"),
    ("cs", "Čeština", "en-US"),
    ("pl", "Polski", "en-US"),
    ("ru", "Русский", "en-US"),
    ("ja", "日本語", "en-US"),
    ("zh-CN", "中文（简体）", "en-US"),
    ("ar-MA", "الدارجة المغربية", "fr"),
]
CODES = [c for c, _, _ in LANGUAGES]
RTL = {"ar-MA"}

_cache: dict[str, dict] = {}
_lang = "en-US"
_table: dict = {}


def _load_file(code: str) -> dict:
    if code not in _cache:
        try:
            with open(os.path.join(LOCALES_DIR, f"{code}.json"), encoding="utf-8") as f:
                _cache[code] = json.load(f)
        except (OSError, ValueError):
            _cache[code] = {}
    return _cache[code]


def _chain(code: str) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    cur: str | None = code
    while cur and cur not in seen:
        seen.add(cur)
        out.append(cur)
        cur = next((fb for c, _, fb in LANGUAGES if c == cur), None)
    if "en-US" not in out:
        out.append("en-US")
    return out


def table(code: str) -> dict:
    """Alle Texte einer Sprache, Luecken aus den Rueckfallsprachen aufgefuellt."""
    merged: dict = {}
    for c in reversed(_chain(code)):
        merged.update({k: v for k, v in _load_file(c).items() if not k.startswith("_")})
    return merged


def _system_language() -> str:
    names = []
    if sys.platform == "win32":
        try:
            import ctypes
            lcid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            names.append(locale.windows_locale.get(lcid, ""))
        except Exception:
            pass
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        if os.environ.get(var):
            names.append(os.environ[var])
    try:
        names.append(locale.getlocale()[0] or "")
    except Exception:
        pass
    for n in names:
        code = match(n)
        if code:
            return code
    return "en-US"


def match(name: str) -> str | None:
    """'de_AT.UTF-8' -> 'de', 'en_AU' -> 'en-GB', 'zh_TW' -> 'zh-CN' ..."""
    if not name:
        return None
    n = name.split(".")[0].replace("_", "-").lower()
    if n in ("c", "posix"):
        return None
    lang, _, region = n.partition("-")
    if lang == "en":
        return "en-US" if region in ("", "us", "ph") else "en-GB"
    if lang == "zh":
        return "zh-CN"
    if lang == "ar":
        return "ar-MA"
    for c in CODES:
        if c.lower() == lang:
            return c
    return None


def resolve(setting: str | None) -> str:
    if setting in CODES:
        return setting
    return _system_language()


def set_language(setting: str | None) -> str:
    global _lang, _table
    _lang = resolve(setting)
    _table = table(_lang)
    return _lang


def current() -> str:
    return _lang


def is_rtl() -> bool:
    return _lang in RTL


def t(key: str, /, **kw) -> str:
    s = _table.get(key)
    if isinstance(s, dict):          # Pluralformen werden nur im Web gebraucht
        s = s.get("other") or next(iter(s.values()))
    if s is None:
        s = key
    if kw:
        try:
            s = s.format(**kw)
        except (KeyError, IndexError, ValueError):
            pass
    return s


_FIG = {"K": "♔", "Q": "♕", "R": "♖", "B": "♗", "N": "♘"}


def fig(san: str) -> str:
    """SAN mit Figurensymbolen (sprachunabhaengig): 'Nf3' -> '♘f3', auch in Varianten '1. e4 e5 2. Nf3'."""
    import re
    s = re.sub(r"(?<![A-Za-z])([KQRBN])(?=[a-h1-8x])", lambda m: _FIG[m.group(1)], san)
    return re.sub(r"=([QRBN])", lambda m: "=" + _FIG[m.group(1)], s)


def font_family() -> str:
    """Schrift, die die aktuelle Sprache unter Windows sauber darstellt."""
    return {"ja": "Yu Gothic UI", "zh-CN": "Microsoft YaHei UI"}.get(_lang, "Segoe UI")


def font(size: int, *style: str):
    return (font_family(), size, *style)


set_language(config.load().get("language", "auto"))
