"""Tests fuer automatische Schachbrett-Erkennung und Multi-Monitor-Unterstuetzung."""
from __future__ import annotations

import chess
import numpy as np
from PIL import Image, ImageDraw

import calibrate
import config
import players
import vision
import winutil


def _draw_piece(draw: ImageDraw.ImageDraw, x0: int, y0: int, sq: int, sym: str):
    """Zeichnet eine unterscheidbare, realistische Figur-Silhouette in einem Feld."""
    is_white = sym.isupper()
    fill = (245, 245, 240) if is_white else (28, 28, 32)
    outline = (35, 35, 35) if is_white else (210, 210, 210)
    cx = x0 + sq / 2
    p = sym.lower()

    if p == "p":
        draw.ellipse([cx - sq * 0.16, y0 + sq * 0.22, cx + sq * 0.16, y0 + sq * 0.50], fill=fill, outline=outline, width=2)
        draw.polygon([
            (cx - sq * 0.24, y0 + sq * 0.84),
            (cx + sq * 0.24, y0 + sq * 0.84),
            (cx + sq * 0.12, y0 + sq * 0.46),
            (cx - sq * 0.12, y0 + sq * 0.46),
        ], fill=fill, outline=outline)
    elif p == "r":
        draw.rectangle([cx - sq * 0.28, y0 + sq * 0.20, cx + sq * 0.28, y0 + sq * 0.36], fill=fill, outline=outline, width=2)
        draw.rectangle([cx - sq * 0.20, y0 + sq * 0.34, cx + sq * 0.20, y0 + sq * 0.74], fill=fill, outline=outline, width=2)
        draw.rectangle([cx - sq * 0.30, y0 + sq * 0.72, cx + sq * 0.30, y0 + sq * 0.86], fill=fill, outline=outline, width=2)
    elif p == "n":
        draw.polygon([
            (cx - sq * 0.26, y0 + sq * 0.85),
            (cx + sq * 0.28, y0 + sq * 0.85),
            (cx + sq * 0.24, y0 + sq * 0.30),
            (cx - sq * 0.04, y0 + sq * 0.16),
            (cx - sq * 0.30, y0 + sq * 0.40),
            (cx - sq * 0.08, y0 + sq * 0.50),
        ], fill=fill, outline=outline)
    elif p == "b":
        draw.ellipse([cx - sq * 0.20, y0 + sq * 0.22, cx + sq * 0.20, y0 + sq * 0.68], fill=fill, outline=outline, width=2)
        draw.ellipse([cx - sq * 0.07, y0 + sq * 0.13, cx + sq * 0.07, y0 + sq * 0.25], fill=fill, outline=outline, width=1)
        draw.rectangle([cx - sq * 0.28, y0 + sq * 0.70, cx + sq * 0.28, y0 + sq * 0.86], fill=fill, outline=outline, width=2)
    elif p == "q":
        draw.polygon([
            (cx - sq * 0.30, y0 + sq * 0.84),
            (cx + sq * 0.30, y0 + sq * 0.84),
            (cx + sq * 0.34, y0 + sq * 0.24),
            (cx + sq * 0.12, y0 + sq * 0.48),
            (cx, y0 + sq * 0.18),
            (cx - sq * 0.12, y0 + sq * 0.48),
            (cx - sq * 0.34, y0 + sq * 0.24),
        ], fill=fill, outline=outline)
    elif p == "k":
        draw.rectangle([cx - sq * 0.06, y0 + sq * 0.12, cx + sq * 0.06, y0 + sq * 0.34], fill=fill, outline=outline, width=1)
        draw.rectangle([cx - sq * 0.16, y0 + sq * 0.18, cx + sq * 0.16, y0 + sq * 0.27], fill=fill, outline=outline, width=1)
        draw.polygon([
            (cx - sq * 0.30, y0 + sq * 0.86),
            (cx + sq * 0.30, y0 + sq * 0.86),
            (cx + sq * 0.28, y0 + sq * 0.38),
            (cx - sq * 0.28, y0 + sq * 0.38),
        ], fill=fill, outline=outline)


def _render_desktop(
    width: int = 1920,
    height: int = 1080,
    board_rect: tuple[int, int, int] | None = (420, 180, 640),
    *,
    light: tuple[int, int, int] = (238, 238, 210),
    dark: tuple[int, int, int] = (118, 150, 86),
    board_pos: chess.Board | None = None,
    white_bottom: bool = True,
    with_pieces: bool = True,
    wood_noise: int = 0,
    frame_px: int = 0,
    clutter: bool = True,
) -> np.ndarray:
    """Erzeugt einen synthetischen Desktop-Screenshot mit optionalem Schachbrett."""
    img = Image.new("RGB", (width, height), (34, 37, 42))
    draw = ImageDraw.Draw(img)

    if clutter:
        # Browser-Leiste, Seitenleiste, Buttons und Linien
        draw.rectangle([0, 0, width, 72], fill=(48, 52, 59))
        draw.rectangle([16, 18, 220, 52], fill=(68, 72, 82))
        draw.rectangle([240, 18, width - 240, 52], fill=(28, 30, 34))
        draw.rectangle([width - 360, 90, width - 24, height - 40], fill=(42, 45, 51), outline=(65, 70, 78))
        for i in range(12):
            y = 115 + i * 54
            draw.rectangle([width - 340, y, width - 44, y + 36], fill=(56, 60, 68), outline=(76, 80, 90))

    if board_rect is not None:
        bl, bt, size = board_rect
        sq = size // 8
        size = sq * 8
        if frame_px > 0:
            draw.rectangle(
                [bl - frame_px, bt - frame_px, bl + size + frame_px, bt + size + frame_px],
                fill=(70, 52, 38), outline=(25, 20, 15), width=2,
            )
        for r in range(8):
            for c in range(8):
                x0, y0 = bl + c * sq, bt + r * sq
                col = light if (r + c) % 2 == 0 else dark
                draw.rectangle([x0, y0, x0 + sq - 1, y0 + sq - 1], fill=col)

        if wood_noise > 0:
            arr = np.asarray(img).copy()
            rng = np.random.default_rng(42)
            noise = rng.integers(-wood_noise, wood_noise + 1, size=(size, size, 1), dtype=np.int16)
            region = arr[bt:bt + size, bl:bl + size].astype(np.int16) + noise
            arr[bt:bt + size, bl:bl + size] = np.clip(region, 0, 255).astype(np.uint8)
            img = Image.fromarray(arr)
            draw = ImageDraw.Draw(img)

        if with_pieces:
            pos = board_pos if board_pos is not None else chess.Board()
            for sq_idx, piece in pos.piece_map().items():
                r, c = vision.square_to_visual(sq_idx, white_bottom)
                _draw_piece(draw, bl + c * sq, bt + r * sq, sq, piece.symbol())

    return np.asarray(img)


def test_detect_start_board_white_bottom():
    shot = _render_desktop(1920, 1080, (420, 180, 640), white_bottom=True)
    hit = vision.detect_start_board(shot)
    assert hit is not None
    (left, top, w, h), rec, white_bottom, _ = hit
    assert white_bottom is True
    assert abs(left - 420) <= 3 and abs(top - 180) <= 3
    assert abs(w - 640) <= 4 and abs(h - 640) <= 4
    assert rec.recognize(shot[top:top + h, left:left + w], white_bottom) == chess.Board().piece_map()


def test_detect_start_board_black_bottom_lichess_1440p():
    shot = _render_desktop(
        2560, 1440, (680, 220, 880),
        light=(240, 217, 181), dark=(181, 136, 99),
        white_bottom=False,
    )
    hit = vision.detect_start_board(shot)
    assert hit is not None
    (left, top, w, h), rec, white_bottom, _ = hit
    assert white_bottom is False
    assert abs(left - 680) <= 4 and abs(top - 220) <= 4
    assert abs(w - 880) <= 6 and abs(h - 880) <= 6
    assert rec.recognize(shot[top:top + h, left:left + w], white_bottom) == chess.Board().piece_map()


def test_detect_start_board_textured_wood_with_frame():
    shot = _render_desktop(
        1920, 1080, (120, 140, 576),
        light=(214, 180, 138), dark=(142, 98, 62),
        wood_noise=9, frame_px=14,
    )
    hit = vision.detect_start_board(shot)
    assert hit is not None
    (left, top, w, h), _, white_bottom, _ = hit
    assert white_bottom is True
    assert abs(left - 120) <= 4 and abs(top - 140) <= 4
    assert abs(w - 576) <= 6 and abs(h - 576) <= 6


def test_no_false_positive_without_board():
    shot = _render_desktop(1920, 1080, board_rect=None, clutter=True)
    assert vision.detect_boards(shot) == []
    assert vision.detect_start_board(shot) is None


def test_midgame_and_empty_boards_rejected_for_start_calibration():
    mid = chess.Board()
    for uci in ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6", "d2d4", "d7d5"):
        mid.push_uci(uci)
    shot_mid = _render_desktop(1920, 1080, (400, 160, 640), board_pos=mid)
    assert len(vision.detect_boards(shot_mid)) >= 1
    assert vision.detect_start_board(shot_mid) is None

    shot_empty = _render_desktop(1920, 1080, (400, 160, 640), with_pieces=False)
    assert len(vision.detect_boards(shot_empty)) >= 1
    assert vision.detect_start_board(shot_empty) is None


def test_auto_calibrate_across_three_monitors_negative_left(tmp_path):
    left_mon = {"left": -1920, "top": 0, "width": 1920, "height": 1080}
    mid_mon = {"left": 0, "top": 0, "width": 1920, "height": 1080}
    right_mon = {"left": 1920, "top": 0, "width": 1920, "height": 1080}

    captures = [
        (1, mid_mon, _render_desktop(1920, 1080, board_rect=None)),
        (2, left_mon, _render_desktop(1920, 1080, (300, 200, 640), white_bottom=True)),
        (3, right_mon, _render_desktop(1920, 1080, board_rect=None)),
    ]
    cfg = dict(config.DEFAULTS)
    tmpl = str(tmp_path / "templates.npz")

    ok = calibrate.auto_calibrate(cfg, captures, templates_path=tmpl, save_cfg=False)
    assert ok is True
    assert cfg["monitor"] == 2
    assert cfg["white_bottom"] is True
    assert abs(cfg["board"]["left"] - (-1920 + 300)) <= 4
    assert abs(cfg["board"]["top"] - 200) <= 4
    assert abs(cfg["board"]["width"] - 640) <= 5
    assert (tmp_path / "templates.npz").is_file()


def test_calibrate_run_skips_manual_when_auto_succeeds_and_falls_back_otherwise(monkeypatch, tmp_path):
    mon1 = {"left": 0, "top": 0, "width": 1920, "height": 1080}
    mon2 = {"left": 1920, "top": 0, "width": 1920, "height": 1080}
    manual_calls = []

    monkeypatch.setattr(config, "TEMPLATES_PATH", str(tmp_path / "templates.npz"))
    monkeypatch.setattr(config, "save", lambda c: None)
    def fake_manual(_cfg, caps, auto_attempted: bool = False) -> bool:
        manual_calls.append((len(caps), auto_attempted))
        return True

    monkeypatch.setattr(calibrate, "_run_manual", fake_manual)

    # Fall 1: Brett auf Monitor 2 -> Auto-Erkennung greift, manuelles Overlay wird NICHT geoeffnet
    captures_hit = [
        (1, mon1, _render_desktop(1920, 1080, board_rect=None)),
        (2, mon2, _render_desktop(1920, 1080, (500, 200, 640))),
    ]
    monkeypatch.setattr(calibrate, "capture_all_monitors", lambda: captures_hit)
    cfg = dict(config.DEFAULTS)
    assert calibrate.run(cfg) is True
    assert manual_calls == []
    assert cfg["monitor"] == 2
    assert cfg["board"]["left"] >= 1920

    # Fall 2: Kein Brett sichtbar -> Fallback auf manuelle Auswahl ueber alle Monitore
    captures_miss = [
        (1, mon1, _render_desktop(1920, 1080, board_rect=None)),
        (2, mon2, _render_desktop(1920, 1080, board_rect=None)),
    ]
    monkeypatch.setattr(calibrate, "capture_all_monitors", lambda: captures_miss)
    cfg2 = dict(config.DEFAULTS)
    assert calibrate.run(cfg2) is True
    assert manual_calls == [(2, True)]


def test_detect_small_board_and_4k_board_and_two_boards():
    # Kleines Brett (280x280 auf 1080p)
    small = _render_desktop(1920, 1080, (1300, 420, 280), white_bottom=True)
    hit_s = vision.detect_start_board(small)
    assert hit_s is not None
    (left, top, w, h), _, wb, _ = hit_s
    assert wb is True and abs(left - 1300) <= 4 and abs(top - 420) <= 4 and abs(w - 280) <= 6

    # Grosses Brett auf 4K-Monitor (1600x1600 auf 3840x2160)
    uhd = _render_desktop(3840, 2160, (1120, 280, 1600), white_bottom=False)
    hit_4k = vision.detect_start_board(uhd)
    assert hit_4k is not None
    (left, top, w, h), _, wb, _ = hit_4k
    assert wb is False and abs(left - 1120) <= 6 and abs(top - 280) <= 6 and abs(w - 1600) <= 8

    # Zwei Bretter gleichzeitig: links Midgame, rechts Grundstellung -> Grundstellung wird gewaehlt
    mid = chess.Board()
    for uci in ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6"):
        mid.push_uci(uci)
    both = _render_desktop(1920, 1080, (80, 220, 480), board_pos=mid, clutter=False).copy()
    start_crop = _render_desktop(640, 640, (0, 0, 640), clutter=False)
    both[180:820, 960:1600] = start_crop
    hit_both = vision.detect_start_board(both)
    assert hit_both is not None
    (left, top, w, h), _, wb, _ = hit_both
    assert wb is True and abs(left - 960) <= 4 and abs(top - 180) <= 4 and abs(w - 640) <= 6


def test_multimonitor_geometry_panel_and_player_strips():
    monitors = [
        {"left": -1920, "top": 0, "width": 5760, "height": 1080},  # virtual
        {"left": 0, "top": 0, "width": 1920, "height": 1080},      # primary middle
        {"left": -1920, "top": 0, "width": 1920, "height": 1080},  # left
        {"left": 1920, "top": 0, "width": 1920, "height": 1080},   # right
    ]

    assert winutil.tk_geometry(-1400, 200, 640, 640) == "640x640+-1400+200"
    assert winutil.tk_geometry(-500, -100) == "+-500+-100"

    # Brett auf linkem Monitor
    left_board = {"left": -1500, "top": 200, "width": 640, "height": 640}
    m = winutil.monitor_for_rect(left_board, monitors)
    assert m == monitors[2]
    px, py = winutil.panel_position(left_board, monitors)
    assert px == -1500 + 640 + 10 and py == 200

    # Brett ganz am rechten Rand des linken Monitors -> Panel weicht nach links aus (bleibt auf demselben Monitor)
    edge_board = {"left": -700, "top": 200, "width": 640, "height": 640}
    px2, py2 = winutil.panel_position(edge_board, monitors, panel_w=340)
    assert px2 == -700 - 340 - 10
    assert px2 >= -1920 and px2 + 340 <= 0

    # Spielerleisten fuer Brett mit negativen Koordinaten
    top_r, bot_r = players.strip_rects(left_board, m)
    assert top_r is not None and top_r["left"] == -1500 and top_r["top"] < 200
    assert bot_r is not None and bot_r["left"] == -1500 and bot_r["top"] == 840

    # Auch ohne bounds werden negative Koordinaten nicht auf 0 abgeschnitten
    top_nb, bot_nb = players.strip_rects(left_board, None)
    assert top_nb is not None and top_nb["left"] == -1500
    assert bot_nb is not None and bot_nb["left"] == -1500
