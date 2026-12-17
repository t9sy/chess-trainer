"""Tests fuer den Online-Match-Blocker (Fair Play / Anti-Cheat-Sperre)."""
from __future__ import annotations

import pytest

import config
import fairplay
import main as overlay_main
import players
import server


@pytest.mark.parametrize("title,expected_site", [
    ("Play Chess Online - Free Chess Games - Chess.com - Google Chrome", "Chess.com"),
    ("Play Live Chess - Chess.com — Mozilla Firefox", "Chess.com"),
    ("Live Chess - Chess.com", "Chess.com"),
    ("Daily Chess - Chess.com - Microsoft Edge", "Chess.com"),
    ("MagnusCarlsen vs Hikaru - Chess.com - Google Chrome", "Chess.com"),
    ("Online Schach spielen - Chess.com - Google Chrome", "Chess.com"),
    ("Blitz Chess • lichess.org — Mozilla Firefox", "Lichess"),
    ("Rapid Chess • lichess.org - Google Chrome", "Lichess"),
    ("Bullet Chess • lichess.org", "Lichess"),
    ("Classical Chess • lichess.org", "Lichess"),
    ("Schnellschach • lichess.org", "Lichess"),
    ("Your turn - Rapid Chess • lichess.org", "Lichess"),
    ("Crazyhouse • lichess.org", "Lichess"),
    ("Play Live Chess - Chess24 - Google Chrome", "Chess24"),
    ("PlayerA vs PlayerB - ChessTempo", "ChessTempo"),
])
def test_live_online_titles_are_blocked(title, expected_site):
    m = fairplay.classify_window(title)
    assert m is not None
    assert m.site == expected_site


@pytest.mark.parametrize("title", [
    "Play Chess Against the Computer - Chess.com - Google Chrome",
    "Play Bots - Chess.com - Google Chrome",
    "Gegen den Computer spielen - Chess.com",
    "Analysis - Chess.com - Google Chrome",
    "MagnusCarlsen vs Hikaru - Game Review - Chess.com",
    "Puzzles - Chess.com - Google Chrome",
    "Lessons - Chess.com",
    "Analysis board • lichess.org — Mozilla Firefox",
    "Study • lichess.org",
    "Puzzles • lichess.org",
    "Board editor • lichess.org",
    "Play Stockfish level 4 • lichess.org",
    "lichess.org • Free Online Chess - Google Chrome",
    "Chess.com - Play Chess Online - Free Games - Google Chrome",
    "Chess Trainer",
    "Chess Trainer – Settings",
    "Arena Chess GUI 3.5.1",
    "Lucas Chess",
    "ChessBase 17",
    "Notepad",
    "",
])
def test_offline_bot_and_analysis_titles_are_allowed(title):
    assert fairplay.classify_window(title) is None


@pytest.mark.parametrize("url,title,expected_site", [
    ("https://www.chess.com/play/online", "Chess.com - Google Chrome", "Chess.com"),
    ("https://www.chess.com/de/play/online", "Chess.com - Google Chrome", "Chess.com"),
    ("chess.com/game/live/1234567890", "Chess.com", "Chess.com"),
    ("https://www.chess.com/game/daily/99999", "Chess.com", "Chess.com"),
    ("https://www.chess.com/live#g=1234", "Chess.com", "Chess.com"),
    ("https://www.chess.com/play/arena/123", "Chess.com", "Chess.com"),
    ("https://lichess.org/AbCdEfGh", "lichess.org", "Lichess"),
    ("https://lichess.org/AbCdEfGh1234", "lichess.org", "Lichess"),
    ("https://lichess.org/AbCdEfGh/white", "lichess.org", "Lichess"),
    ("https://lichess.org/simul/abcd1234", "lichess.org", "Lichess"),
    ("https://chess24.com/en/play/chess", "Chess24", "Chess24"),
])
def test_live_online_urls_are_blocked(url, title, expected_site):
    m = fairplay.classify_window(title, url)
    assert m is not None
    assert m.site == expected_site
    assert m.source == "url"


@pytest.mark.parametrize("url,title", [
    ("https://www.chess.com/play/computer", "Play Chess Online - Chess.com"),
    ("https://www.chess.com/de/play/computer", "Chess.com"),
    ("https://www.chess.com/game/computer/12345", "Chess.com"),
    ("https://www.chess.com/analysis", "Chess.com"),
    ("https://www.chess.com/puzzles/rated", "Chess.com"),
    ("https://www.chess.com/home", "Chess.com - Play Chess Online - Free Games"),
    ("https://www.chess.com/", "Chess.com"),
    ("https://lichess.org/analysis", "lichess.org"),
    ("https://lichess.org/study/abc12345", "lichess.org"),
    ("https://lichess.org/training", "lichess.org"),
    ("https://lichess.org/editor", "lichess.org"),
    ("https://lichess.org/", "lichess.org"),
    ("https://lichess.org/AbCdEfGh1234", "Play Stockfish level 3 • lichess.org"),
    ("http://127.0.0.1:54321/", "Chess Trainer"),
])
def test_allowed_urls_are_not_blocked(url, title):
    assert fairplay.classify_window(title, url) is None


def test_check_online_match_uses_url_for_ambiguous_titles_and_skips_unrelated_windows():
    fairplay._URL_CACHE.clear()
    queried: list[int] = []

    def fake_reader(hwnd: int) -> str:
        queried.append(hwnd)
        return {
            102: "https://www.chess.com/play/online",
            202: "https://www.chess.com/play/computer",
        }.get(hwnd, "")

    board = {"left": -1500, "top": 200, "width": 640, "height": 640}
    # Fenster 101 ist kein Schach-Fenster -> darf URL-Reader nicht ausloesen
    wins_live = [
        (101, "Visual Studio Code", {"left": 0, "top": 0, "width": 1920, "height": 1080}),
        (102, "Chess.com - Google Chrome", {"left": -1920, "top": 0, "width": 1920, "height": 1080}),
    ]
    m = fairplay.check_online_match(board=board, windows=wins_live, url_reader=fake_reader)
    assert m is not None and m.site == "Chess.com" and m.source == "url"
    assert queried == [102]

    # Ambiguer Titel, aber URL ist /play/computer -> erlaubt
    queried.clear()
    wins_bot = [
        (202, "Chess.com - Google Chrome", {"left": -1920, "top": 0, "width": 1920, "height": 1080}),
    ]
    assert fairplay.check_online_match(board=board, windows=wins_bot, url_reader=fake_reader) is None
    assert queried == [202]


def test_ocr_online_match_safety_net_and_clock_detection():
    lines_with_clock = [{"text": "MagnusCarlsen (2850) 09:45", "words": [
        {"t": "MagnusCarlsen", "x": 50, "y": 8, "w": 110, "h": 14},
        {"t": "09:45", "x": 420, "y": 10, "w": 40, "h": 14},
    ]}]
    lines_no_clock = [{"text": "MagnusCarlsen (2850)", "words": [
        {"t": "MagnusCarlsen", "x": 50, "y": 8, "w": 110, "h": 14},
    ]}]
    assert players.lines_have_clock(lines_with_clock) is True
    assert players.lines_have_clock(lines_no_clock) is False

    m = fairplay.check_ocr_online_match("Chess.com", "Alice99", "Bob42", has_clocks=True)
    assert m is not None and m.site == "Chess.com" and m.source == "ocr"

    # Bot-Gegner oder fehlende Uhr oder lokale App -> nicht blockieren
    assert fairplay.check_ocr_online_match("Chess.com", "Alice99", "Coach Danny", has_clocks=True) is None
    assert fairplay.check_ocr_online_match("Lichess", "Alice99", "Stockfish level 4", has_clocks=True) is None
    assert fairplay.check_ocr_online_match("Chess.com", "Alice99", "Bob42", has_clocks=False) is None
    assert fairplay.check_ocr_online_match(None, "Alice99", "Bob42", has_clocks=True) is None


def test_block_flag_roundtrip(tmp_path):
    p = str(tmp_path / "overlay.blocked.json")
    assert fairplay.read_block(p) is None
    fairplay.record_block(fairplay.OnlineMatch("Lichess", "title", "Blitz Chess • lichess.org"), p)
    data = fairplay.read_block(p)
    assert data is not None and data["site"] == "Lichess" and data["source"] == "title"
    fairplay.clear_block(p)
    assert fairplay.read_block(p) is None


def test_live_control_blocks_overlay_regardless_of_settings(monkeypatch, tmp_path):
    block_file = str(tmp_path / "overlay.blocked.json")
    monkeypatch.setattr(config, "BLOCKED_FLAG", block_file)
    # Selbst wenn hint_mode="off" und panel_visible=False -> muss blockieren!
    cfg = dict(config.DEFAULTS, hint_mode="off", panel_visible=False, board={"left": 0, "top": 0, "width": 640, "height": 640})
    monkeypatch.setattr(config, "load", lambda: dict(cfg))
    monkeypatch.setattr(
        fairplay, "check_online_match",
        lambda board=None, **kw: fairplay.OnlineMatch("Lichess", "title", "Blitz Chess • lichess.org"),
    )

    spawned = []
    import launcher
    monkeypatch.setattr(launcher, "spawn", lambda *a, **kw: spawned.append((a, kw)))

    ctrl = server.LiveControl()
    res = ctrl.start()
    assert res["ok"] is False
    assert res["blocked"] is True
    assert res["site"] == "Lichess"
    assert spawned == []

    st = ctrl.status()
    assert st["blocked"] is not None and st["blocked"]["site"] == "Lichess"
    assert st["online_match"] == "Lichess"


def test_run_overlay_blocks_and_flashes_warning_before_app_starts(monkeypatch, tmp_path):
    block_file = str(tmp_path / "overlay.blocked.json")
    monkeypatch.setattr(config, "BLOCKED_FLAG", block_file)
    cfg = dict(config.DEFAULTS, hint_mode="off", board={"left": 100, "top": 100, "width": 640, "height": 640})
    monkeypatch.setattr(config, "load", lambda: dict(cfg))
    monkeypatch.setattr(
        fairplay, "check_online_match",
        lambda board=None, **kw: fairplay.OnlineMatch("Chess.com", "url", "https://www.chess.com/play/online"),
    )

    warnings: list[tuple[str, dict | None]] = []
    monkeypatch.setattr(fairplay, "show_blocked_warning", lambda site, board=None, **kw: warnings.append((site, board)))

    app_started = []
    monkeypatch.setattr(overlay_main, "App", lambda c: app_started.append(c))

    overlay_main.run_overlay()
    assert app_started == []
    assert warnings == [("Chess.com", cfg["board"])]
    saved = fairplay.read_block(block_file)
    assert saved is not None and saved["site"] == "Chess.com"
