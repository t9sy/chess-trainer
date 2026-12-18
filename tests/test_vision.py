"""Dedicated unit tests for vision.py (template learning, persistence, recognition, grid snapping)."""
from __future__ import annotations

import chess
import pytest

from tests.test_autodetect import _render_desktop
import vision


def test_visual_square_mapping_roundtrip():
    for white_bottom in (True, False):
        seen = set()
        for sq in chess.SQUARES:
            r, c = vision.square_to_visual(sq, white_bottom)
            assert 0 <= r < 8 and 0 <= c < 8
            seen.add((r, c))
            assert vision.visual_to_square(r, c, white_bottom) == sq
        assert len(seen) == 64


def test_recognizer_save_load_and_midgame_recognition(tmp_path):
    start_shot = _render_desktop(640, 640, (0, 0, 640), white_bottom=True, clutter=False)
    rec, wb = vision.Recognizer.from_start_position(start_shot)
    assert wb is True

    tmpl_path = str(tmp_path / "templates.npz")
    rec.save(tmpl_path)
    loaded = vision.Recognizer.load(tmpl_path)

    # Recognizes rotated board (black at bottom) and mid-game position
    mid = chess.Board()
    for san in ("e4", "e5", "Nf3", "Nc6", "Bb5", "a6"):
        mid.push_san(san)
    mid_shot = _render_desktop(640, 640, (0, 0, 640), board_pos=mid, white_bottom=False, clutter=False)
    detected = loaded.recognize(mid_shot, white_bottom=False)
    assert detected == mid.piece_map()


def test_recognizer_rejects_empty_board():
    empty_shot = _render_desktop(640, 640, (0, 0, 640), with_pieces=False, clutter=False)
    with pytest.raises(ValueError):
        vision.Recognizer.from_start_position(empty_shot)


def test_refine_board_rect_snaps_imprecise_selection():
    screen = _render_desktop(1280, 800, (300, 120, 512), clutter=False)
    nl, nt, nw, nh = vision.refine_board_rect(screen, 307, 114, 504, 520, search=12)
    assert abs(nl - 300) <= 2
    assert abs(nt - 120) <= 2
    assert abs(nw - 512) <= 3
    assert abs(nh - 512) <= 3
