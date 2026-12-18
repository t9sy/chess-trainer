"""Synchronisiert Partien oeffentlicher Lichess- und Chess.com-Konten (nur stdlib + python-chess)."""
from __future__ import annotations

from collections.abc import Callable
import datetime as dt
import hashlib
import io
import json
import re
import urllib.error
import urllib.parse
import urllib.request

import chess.pgn

import config

USER_AGENT = f"ChessTrainer/{config.VERSION} (+https://github.com/t9sy/chess-trainer)"
USERNAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
SAFE_ID_RE = re.compile(r"[^A-Za-z0-9_-]+")
ALLOWED_API_HOSTS = frozenset({"api.chess.com", "lichess.org"})


def clean_username(raw: str | None) -> str:
    """Bereinigt einen Benutzernamen (Leerzeichen/@ entfernen) oder gibt '' zurueck."""
    if not raw or not isinstance(raw, str):
        return ""
    s = raw.strip().lstrip("@").strip()
    if not s:
        return ""
    if not USERNAME_RE.match(s):
        raise ValueError(f"Invalid username: {raw}")
    return s


def _validate_https_url(url: str, allowed_hosts: frozenset[str] = ALLOWED_API_HOSTS) -> str:
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in allowed_hosts:
        raise ValueError(f"Disallowed API URL: {url}")
    return url


def _http_get(url: str, accept: str = "application/json", timeout: float = 25.0) -> bytes:
    safe_url = _validate_https_url(url)
    req = urllib.request.Request(  # noqa: S310 - validated https + host allowlist
        safe_url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": accept,
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        return resp.read()


def _normalize_pgn(
    raw_pgn: str,
    site: str,
    username: str,
    fallback_ts: float | None = None,
) -> str | None:
    """Prueft eine PGN-Partie, setzt Site/Me/Datum/Zeit und gibt sauberes PGN (oder None) zurueck."""
    if not raw_pgn or not raw_pgn.strip():
        return None
    game = chess.pgn.read_game(io.StringIO(raw_pgn))
    if game is None:
        return None
    variant = (game.headers.get("Variant") or "").strip().lower()
    if variant and variant not in ("standard", "chess"):
        return None
    if next(iter(game.mainline_moves()), None) is None:
        return None  # abgebrochene 0-Zug-Partie

    h = game.headers
    h["Site"] = site
    u_low = username.lower()
    if (h.get("White") or "").strip().lower() == u_low:
        h["Me"] = "white"
    elif (h.get("Black") or "").strip().lower() == u_low:
        h["Me"] = "black"

    if (not h.get("Date") or h["Date"].startswith("?")) and h.get("UTCDate"):
        h["Date"] = h["UTCDate"]
    if not h.get("Time"):
        if h.get("UTCTime"):
            h["Time"] = h["UTCTime"]
        elif h.get("EndTime"):
            h["Time"] = h["EndTime"]
    if fallback_ts is not None:
        ts_dt = dt.datetime.fromtimestamp(fallback_ts, tz=dt.UTC)
        if not h.get("Date") or h["Date"].startswith("?"):
            h["Date"] = ts_dt.strftime("%Y.%m.%d")
        if not h.get("Time"):
            h["Time"] = ts_dt.strftime("%H:%M:%S")

    exporter = chess.pgn.StringExporter(headers=True, variations=False, comments=False)
    return game.accept(exporter) + "\n"


def _chesscom_game_id(game_obj: dict, raw_pgn: str) -> str:
    url = str(game_obj.get("url") or "")
    m = re.search(r"/game/([a-zA-Z]+)/(\d+)", url)
    if m:
        return f"chesscom_{m.group(1).lower()}_{m.group(2)}"
    digest = hashlib.sha1((url or raw_pgn).encode("utf-8", errors="ignore")).hexdigest()[:12]
    return f"chesscom_{digest}"


def fetch_chesscom(
    username: str,
    limit: int = 50,
    fetcher: Callable[[str, str], bytes] | None = None,
) -> list[tuple[str, str]]:
    """Laedt die neuesten Standard-Partien eines Chess.com-Kontos als [(gid, pgn), ...]."""
    user = clean_username(username)
    if not user:
        return []
    limit = max(1, min(500, int(limit)))
    get = fetcher or (lambda url, acc: _http_get(url, accept=acc))

    archives_url = f"https://api.chess.com/pub/player/{urllib.parse.quote(user.lower())}/games/archives"
    try:
        raw = get(archives_url, "application/json")
    except urllib.error.HTTPError as ex:
        if ex.code == 404:
            raise ValueError(f"Chess.com user not found: {user}") from ex
        raise RuntimeError(f"Chess.com HTTP {ex.code}") from ex

    archives = json.loads(raw.decode("utf-8")).get("archives") or []
    out: list[tuple[str, str]] = []
    for arch_url in reversed(archives):
        if len(out) >= limit:
            break
        if not isinstance(arch_url, str):
            continue
        try:
            _validate_https_url(arch_url, frozenset({"api.chess.com"}))
            arch_raw = get(arch_url, "application/json")
        except (ValueError, urllib.error.HTTPError):
            continue
        games = json.loads(arch_raw.decode("utf-8")).get("games") or []
        for g in reversed(games):
            if len(out) >= limit:
                break
            if (g.get("rules") or "chess").lower() != "chess":
                continue
            raw_pgn = g.get("pgn") or ""
            end_ts = g.get("end_time")
            clean = _normalize_pgn(
                raw_pgn,
                "Chess.com",
                user,
                fallback_ts=float(end_ts) if isinstance(end_ts, (int, float)) else None,
            )
            if clean is None:
                continue
            out.append((_chesscom_game_id(g, raw_pgn), clean))
    return out


def fetch_lichess(
    username: str,
    limit: int = 50,
    fetcher: Callable[[str, str], bytes] | None = None,
) -> list[tuple[str, str]]:
    """Laedt die neuesten Standard-Partien eines Lichess-Kontos als [(gid, pgn), ...]."""
    user = clean_username(username)
    if not user:
        return []
    limit = max(1, min(500, int(limit)))
    get = fetcher or (lambda url, acc: _http_get(url, accept=acc))

    url = (
        f"https://lichess.org/api/games/user/{urllib.parse.quote(user)}"
        f"?max={limit}&pgnInJson=true&clocks=false&evals=false&opening=false"
    )
    try:
        raw = get(url, "application/x-ndjson")
    except urllib.error.HTTPError as ex:
        if ex.code == 404:
            raise ValueError(f"Lichess user not found: {user}") from ex
        raise RuntimeError(f"Lichess HTTP {ex.code}") from ex

    out: list[tuple[str, str]] = []
    for line in raw.decode("utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if (obj.get("variant") or "standard").lower() != "standard":
            continue
        raw_pgn = obj.get("pgn") or ""
        created = obj.get("createdAt")
        clean = _normalize_pgn(
            raw_pgn,
            "Lichess",
            user,
            fallback_ts=(float(created) / 1000.0) if isinstance(created, (int, float)) else None,
        )
        if clean is None:
            continue
        lid = SAFE_ID_RE.sub("", str(obj.get("id") or ""))
        if not lid:
            lid = hashlib.sha1(raw_pgn.encode("utf-8", errors="ignore")).hexdigest()[:12]
        out.append((f"lichess_{lid}", clean))
    return out
