"""Tests fuer Spielername- und Seiten-Erkennung (players.py + winutil.detect_site)."""
import sys

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

import players
import winutil


def _line(words: list[tuple[str, float, float, float, float]]) -> dict:
    return {
        "text": " ".join(t for t, *_ in words),
        "words": [{"t": t, "x": x, "y": y, "w": w, "h": h} for t, x, y, w, h in words],
    }


def test_detect_site():
    assert winutil.detect_site("Play Chess Online - Free Chess Games - Chess.com - Google Chrome") == "Chess.com"
    assert winutil.detect_site("Rapid Chess • lichess.org — Mozilla Firefox") == "Lichess"
    assert winutil.detect_site("Notepad") is None
    assert winutil.detect_site("") is None


def test_strip_rects_normal_and_clamped():
    board = {"left": 362, "top": 92, "width": 872, "height": 872}
    bounds = {"left": 0, "top": 0, "width": 1920, "height": 1080}
    top_r, bot_r = players.strip_rects(board, bounds)
    assert top_r is not None and bot_r is not None
    assert top_r["top"] + top_r["height"] == 92
    assert bot_r["top"] == 92 + 872
    assert top_r["width"] == bot_r["width"] < 872

    # Multi-Monitor mit negativen Koordinaten
    neg_board = {"left": -1000, "top": 50, "width": 600, "height": 600}
    neg_bounds = {"left": -1920, "top": 0, "width": 3840, "height": 1080}
    nt, nb = players.strip_rects(neg_board, neg_bounds)
    assert nt is not None and nt["left"] == -1000
    assert nb is not None and nb["top"] == 650


def test_parse_player_name_chesscom_variants():
    # Titel + Name + Rating + Uhr
    lines = [_line([
        ("GM", 52, 8, 22, 14),
        ("MagnusCarlsen", 80, 8, 110, 14),
        ("(2850)", 198, 8, 44, 14),
        ("09:45", 420, 12, 40, 14),
    ])]
    assert players.parse_player_name(lines, strip_h=56) == "MagnusCarlsen"

    # Bot-Name mit Leerzeichen + Rating + Materialvorteil in zweiter Zeile
    lines2 = [
        _line([("Coach", 50, 6, 42, 14), ("Danny", 96, 6, 44, 14), ("(1500)", 148, 6, 44, 14)]),
        _line([("+3", 50, 28, 18, 12)]),
    ]
    assert players.parse_player_name(lines2, strip_h=56, prefer_bottom=True) == "Coach Danny"

    # Rating klebt direkt am Namen
    lines3 = [_line([("t9sy_chess(1240)", 50, 8, 120, 14)])]
    assert players.parse_player_name(lines3, strip_h=56) == "t9sy_chess"

    # Avatar-Artefakt links wird verworfen, Name rechts uebernommen
    lines4 = [_line([("O", 12, 10, 10, 14), ("Hikaru", 54, 10, 50, 14), ("(3210)", 110, 10, 42, 14)])]
    assert players.parse_player_name(lines4, strip_h=56) == "Hikaru"

    # Browser-URL oben im oberen Streifen wird ignoriert, Spielername naeher am Brett gewinnt
    lines5 = [
        _line([("chess.com/play/online", 50, 2, 160, 12)]),
        _line([("PlayerOne", 50, 30, 80, 14), ("(1100)", 136, 30, 40, 14)]),
    ]
    assert players.parse_player_name(lines5, strip_h=56, prefer_bottom=True) == "PlayerOne"

    # Platzhalter "Opponent" / nur Uhr / nur Material -> None
    assert players.parse_player_name([_line([("Opponent", 50, 8, 70, 14)])], strip_h=56) is None
    assert players.parse_player_name([_line([("10:00", 50, 8, 45, 14)])], strip_h=56) is None
    assert players.parse_player_name([_line([("+5", 50, 8, 20, 14)])], strip_h=56) is None


@pytest.mark.skipif(sys.platform != "win32", reason="Windows OCR nur unter Windows verfuegbar")
def test_windows_ocr_end_to_end():
    def render_bar(name: str, rating: str, dark: bool) -> np.ndarray:
        bg = (48, 46, 43) if dark else (241, 241, 241)
        fg = (255, 255, 255) if dark else (49, 46, 43)
        img = Image.new("RGB", (500, 52), bg)
        d = ImageDraw.Draw(img)
        fnt: ImageFont.FreeTypeFont | ImageFont.ImageFont
        try:
            fnt = ImageFont.truetype("segoeuib.ttf", 16)
        except Exception:
            fnt = ImageFont.load_default()
        d.rectangle([4, 4, 44, 44], fill=(80, 110, 140))
        d.text((54, 8), f"{name} ({rating})", fill=fg, font=fnt)
        d.text((430, 14), "09:59", fill=fg, font=fnt)
        return np.asarray(img)

    top = render_bar("Kasparov99", "1650", dark=True)
    bot = render_bar("t9sy_test", "1420", dark=True)
    white, black = players.read_players(top, bot, white_bottom=True)
    assert white == "t9sy_test"
    assert black == "Kasparov99"

    # Gedrehtes Brett (Schwarz unten): oben = Weiss, unten = Schwarz
    white2, black2 = players.read_players(top, bot, white_bottom=False)
    assert white2 == "Kasparov99"
    assert black2 == "t9sy_test"
