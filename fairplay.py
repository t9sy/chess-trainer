"""Online-Match-Blocker (Fair Play): erkennt laufende Online-Partien unabhaengig von
Einstellungen, blockiert bzw. beendet das Overlay sofort und zeigt eine blinkende Warnung."""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
import re
import time
from urllib.parse import urlparse

import config
from fairplay_ui import show_blocked_warning  # noqa: F401
import winutil


@dataclass(frozen=True)
class OnlineMatch:
    site: str
    source: str     # "title" | "url" | "ocr"
    detail: str


_CHESS_SITES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Chess.com", ("chess.com",)),
    ("Lichess", ("lichess.org", "lichess")),
    ("Chess24", ("chess24.com", "chess24")),
    ("Playchess", ("playchess.com", "playchess")),
    ("ChessTempo", ("chesstempo.com", "chesstempo")),
    ("ChessKid", ("chesskid.com", "chesskid")),
    ("ICC", ("chessclub.com",)),
    ("FICS", ("freechess.org",)),
    ("WorldChess", ("worldchess.com", "arena.myfide.net")),
    ("Immortal Game", ("immortal.game",)),
    ("PlayStrategy", ("playstrategy.org",)),
    ("PyChess", ("pychess.org",)),
)

_ALLOWED_TITLE_WORDS = (
    "against the computer", "play computer", "play bots", "vs computer", "vs. computer",
    "vs bot", "vs. bot", "gegen den computer", "gegen computer", "gegen bots",
    "contre l'ordinateur", "contra la computadora", "против компьютера",
    "stockfish", "ai level", "ki-stufe", "niveau ia",
    "analysis", "analyse", "analysebrett", "échiquier d'analyse",
    "game review", "partienanalyse", "partiebewertung", "board editor", "bretteditor",
    "puzzles", "puzzle", "aufgabe", "aufgaben", "taktik",
    "lessons", "lesson", "lektion", "practice", "übung", "drills", "classroom",
    "study", "studie", "étude", "training", "learn", "lernen",
    "explorer", "openings", "endgames", "coordinates", "broadcast", "übertragung",
    "chess.com tv", "lichess tv", "• tv •",
)

_CHESSCOM_LIVE_TITLES = (
    "play chess online", "play live chess", "live chess", "online chess", "daily chess",
    "online schach", "live-schach", "tägliches schach", "jouer aux échecs en ligne",
    "ajedrez en línea", "играть в шахматы онлайн",
    "your turn", "dein zug", "du bist am zug", "à votre tour", "ваш ход",
)

_LICHESS_LIVE_TITLES = (
    "ultrabullet", "bullet", "blitz", "rapid", "classical", "correspondence",
    "schnellschach", "klassisches schach", "fernschach", "rapide", "classique",
    "partie par correspondance", "блиц", "рапид", "пуля", "классика",
    "crazyhouse", "chess960", "king of the hill", "three-check", "antichess",
    "atomic", "horde", "racing kings",
    "your turn", "dein zug", "du bist am zug", "à votre tour", "ваш ход",
)

_GENERIC_LIVE_TITLES = (
    "live chess", "play online", "online chess", "bullet", "blitz",
    "rapid", "classical", "your turn", "dein zug", "du bist am zug",
)

_VS_RE = re.compile(r"\bvs\.?\b", re.IGNORECASE)
_LOCALE_PREFIX_RE = re.compile(r"^/[a-z]{2}(?:-[a-z]{2})?(?=/|$)")
_LICHESS_GAME_PATH_RE = re.compile(r"^/([A-Za-z0-9]{8}|[A-Za-z0-9]{12})(?:/(?:white|black))?/?$")
_CHESSCOM_ALLOWED_PREFIXES = (
    "/play/computer",
    "/game/computer",
    "/analysis",
    "/puzzles",
    "/lessons",
    "/practice",
    "/drills",
    "/classroom",
    "/explorer",
    "/endgames",
    "/openings",
    "/vision",
    "/library",
    "/home",
    "/member",
    "/stats",
    "/settings",
    "/news",
    "/watch",
    "/events",
    "/tv",
    "/blog",
    "/forum",
    "/clubs",
    "/learn",
)
_CHESSCOM_BLOCKED_PREFIXES = (
    "/play/online",
    "/game/live",
    "/game/daily",
    "/live",
    "/daily",
    "/play/arena",
    "/play/tournament",
    "/play/match",
    "/play/variants",
    "/variants",
)
_LICHESS_ALLOWED_PREFIXES = (
    "/analysis",
    "/editor",
    "/study",
    "/training",
    "/streak",
    "/storm",
    "/racer",
    "/practice",
    "/learn",
    "/paste",
    "/broadcast",
    "/tv",
    "/video",
    "/coach",
    "/player",
    "/inbox",
    "/account",
    "/forum",
    "/blog",
    "/streamer",
    "/team",
    "/@",
    "/features",
    "/about",
)
_GENERIC_ALLOWED_PREFIXES = (
    "/computer",
    "/bot",
    "/analysis",
    "/puzzle",
    "/study",
    "/learn",
    "/training",
    "/practice",
    "/editor",
    "/tv",
    "/watch",
    "/news",
    "/home",
)
_GENERIC_BLOCKED_PREFIXES = (
    "/play/online",
    "/play",
    "/live",
    "/game",
    "/match",
    "/online",
    "/daily",
    "/arena",
    "/tournament",
)

_BOT_NAME_RE = re.compile(
    r"\b(?:stockfish|bot|computer|engine|coach|maia\d*|leela|lc0|komodo|ai\s+level|ki-stufe)\b",
    re.IGNORECASE,
)
_EXACT_BOT_NAMES = frozenset({
    "martin", "nelson", "emory", "elani", "jimmy", "sven", "wendy",
    "antonio", "isabel", "wally", "li", "noam", "aron", "danny", "mittens",
})

_URL_CACHE: dict[tuple[int, str], tuple[float, str]] = {}
_URL_CACHE_TTL = 2.0


def _is_own_window(title: str) -> bool:
    low = (title or "").strip().lower()
    return low.startswith("chess trainer") or "127.0.0.1" in low or "localhost:" in low


def _site_from_host(host: str) -> str | None:
    h = (host or "").lower().strip()
    if not h or h in ("localhost", "127.0.0.1"):
        return None
    for site, keys in _CHESS_SITES:
        for k in keys:
            if "." in k and (h == k or h.endswith("." + k)):
                return site
    return None


def _site_from_title(title: str) -> str | None:
    low = (title or "").lower()
    if not low or _is_own_window(low):
        return None
    for site, keys in _CHESS_SITES:
        if any(k in low for k in keys):
            return site
    return None


def _has_allowed_title(low_title: str) -> bool:
    return any(w in low_title for w in _ALLOWED_TITLE_WORDS)


def _path_matches(path: str, prefixes: tuple[str, ...]) -> bool:
    return any(path == p or path.startswith(p + "/") for p in prefixes)


def classify_url(url: str, title: str = "") -> OnlineMatch | None:
    """Prueft eine Browser-URL auf ein laufendes Online-Match."""
    raw = (url or "").strip()
    if not raw:
        return None
    parsed = urlparse(raw if "://" in raw else "https://" + raw)
    site = _site_from_host(parsed.hostname or "")
    if not site:
        return None
    path = (parsed.path or "/").rstrip("/") or "/"
    low_path = path.lower()
    # Optionale Sprach-Praefixe wie /de/play/online oder /en/play/chess entfernen
    norm_path = _LOCALE_PREFIX_RE.sub("", low_path) or "/"
    low_title = (title or "").lower()

    if site == "Chess.com":
        if norm_path == "/" or _path_matches(norm_path, _CHESSCOM_ALLOWED_PREFIXES):
            return None
        if _path_matches(norm_path, _CHESSCOM_BLOCKED_PREFIXES):
            return OnlineMatch(site="Chess.com", source="url", detail=raw)
        return None

    if site == "Lichess":
        if norm_path == "/" or _path_matches(norm_path, _LICHESS_ALLOWED_PREFIXES):
            return None
        if norm_path.startswith("/simul"):
            return OnlineMatch(site="Lichess", source="url", detail=raw)
        if _LICHESS_GAME_PATH_RE.match(path):
            if any(w in low_title for w in ("stockfish", "ai level", "ki-stufe", "niveau ia", "computer", "bot")):
                return None
            return OnlineMatch(site="Lichess", source="url", detail=raw)
        return None

    if norm_path == "/" or _path_matches(norm_path, _GENERIC_ALLOWED_PREFIXES):
        return None
    if _path_matches(norm_path, _GENERIC_BLOCKED_PREFIXES):
        return OnlineMatch(site=site, source="url", detail=raw)
    return None


def classify_title(title: str) -> tuple[str | None, OnlineMatch | None]:
    """Prueft einen Fenstertitel. Gibt (erkannte_seite, sicheres_online_match) zurueck."""
    if not title or _is_own_window(title):
        return None, None
    site = _site_from_title(title)
    if not site:
        return None, None

    low = title.lower()
    if _has_allowed_title(low):
        return site, None

    if site == "Chess.com":
        # Startseite ("Chess.com - Play Chess Online - Free Games") nicht blind sperren,
        # sondern per URL pruefen lassen
        if low.startswith("chess.com -") or low.startswith("chess.com –") or low.startswith("chess.com —"):
            return site, None
        if any(k in low for k in _CHESSCOM_LIVE_TITLES) or _VS_RE.search(low):
            return site, OnlineMatch(site=site, source="title", detail=title)
        return site, None

    if site == "Lichess":
        if "free online chess" in low or "kostenloses online-schach" in low:
            return site, None
        if any(k in low for k in _LICHESS_LIVE_TITLES) or _VS_RE.search(low) or low.startswith("play "):
            return site, OnlineMatch(site=site, source="title", detail=title)
        return site, None

    if any(k in low for k in _GENERIC_LIVE_TITLES) or _VS_RE.search(low):
        return site, OnlineMatch(site=site, source="title", detail=title)
    return site, None


def classify_window(title: str, url: str = "") -> OnlineMatch | None:
    """Kombiniert Fenstertitel und (falls bekannt) URL zu einer eindeutigen Entscheidung."""
    if _is_own_window(title):
        return None
    if url:
        parsed = urlparse(url.strip() if "://" in url else "https://" + url.strip())
        if _site_from_host(parsed.hostname or ""):
            return classify_url(url, title)
    _, match = classify_title(title)
    return match


def _rect_overlaps(a: dict, b: dict) -> bool:
    ax0, ay0 = int(a["left"]), int(a["top"])
    ax1, ay1 = ax0 + int(a["width"]), ay0 + int(a["height"])
    bx0, by0 = int(b["left"]), int(b["top"])
    bx1, by1 = bx0 + int(b["width"]), by0 + int(b["height"])
    return ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1


def _cached_url(hwnd: int, title: str, url_reader) -> str:
    now = time.monotonic()
    key = (hwnd, title)
    hit = _URL_CACHE.get(key)
    if hit is not None and now - hit[0] < _URL_CACHE_TTL:
        return hit[1]
    url = ""
    try:
        url = url_reader(hwnd) or ""
    except Exception:
        url = ""
    if len(_URL_CACHE) > 64:
        _URL_CACHE.clear()
    _URL_CACHE[key] = (now, url)
    return url


def check_online_match(
    board: dict | None = None,
    *,
    windows: list[tuple[int, str, dict]] | None = None,
    url_reader=None,
    check_urls: bool = True,
) -> OnlineMatch | None:
    """Prueft sichtbare Fenster auf ein laufendes Online-Match (ueber alle Monitore)."""
    wins = list(winutil.visible_windows(skip_self=True) if windows is None else windows)
    if not wins:
        return None
    reader = (winutil.browser_url_for_hwnd if url_reader is None else url_reader) if check_urls else None

    if board:
        wins.sort(key=lambda item: (0 if _rect_overlaps(board, item[2]) else 1))

    for hwnd, title, _rect in wins:
        site, title_match = classify_title(title)
        if not site:
            continue
        if title_match is not None:
            return title_match
        if hwnd and reader is not None:
            url = _cached_url(hwnd, title, reader)
            if url:
                url_match = classify_url(url, title)
                if url_match is not None:
                    return url_match
    return None


def _looks_like_bot_name(name: str | None) -> bool:
    if not name:
        return False
    low = name.strip().lower()
    return low in _EXACT_BOT_NAMES or bool(_BOT_NAME_RE.search(low))


def check_ocr_online_match(
    site: str | None,
    white_name: str | None,
    black_name: str | None,
    has_clocks: bool = False,
) -> OnlineMatch | None:
    """Zusaetzliche Laufzeitpruefung anhand von Seite, Uhren und echten Spielernamen."""
    if not site or not has_clocks:
        return None
    if _looks_like_bot_name(white_name) or _looks_like_bot_name(black_name):
        return None
    if white_name and black_name:
        return OnlineMatch(site=site, source="ocr", detail=f"{white_name} vs {black_name}")
    return None


# ---------- Status-Datei fuer Kommunikation Overlay -> App ----------

def record_block(match: OnlineMatch, path: str | None = None):
    target = path or config.BLOCKED_FLAG
    payload = {
        "site": match.site,
        "source": match.source,
        "detail": match.detail,
        "ts": time.time(),
    }
    try:
        with open(target, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
    except OSError:
        pass


def read_block(path: str | None = None, *, max_age_s: float = 30.0) -> dict | None:
    target = path or config.BLOCKED_FLAG
    if not os.path.exists(target):
        return None
    try:
        with open(target, encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict) or not data.get("site"):
            return None
        ts = float(data.get("ts", 0))
        if max_age_s > 0 and time.time() - ts > max_age_s:
            clear_block(target)
            return None
        return data
    except Exception:
        return None


def clear_block(path: str | None = None):
    target = path or config.BLOCKED_FLAG
    try:
        os.remove(target)
    except OSError:
        pass
