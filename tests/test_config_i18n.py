"""Unit tests for config resilience, HTTPS URL allowlisting, logging, launcher, and validation."""
from __future__ import annotations

import os
import pytest

import accounts
import config
import launcher
import logutil
import validation
from validation import ValidationError


def test_config_load_recovers_from_corrupt_or_non_dict_json(tmp_path, monkeypatch):
    cfg_file = tmp_path / "config.json"
    monkeypatch.setattr(config, "CONFIG_PATH", str(cfg_file))

    cfg_file.write_text("{corrupt-json!!", encoding="utf-8")
    loaded = config.load()
    assert loaded["think_time"] == config.DEFAULTS["think_time"]

    cfg_file.write_text("[1, 2, 3]", encoding="utf-8")
    loaded2 = config.load()
    assert loaded2["multipv"] == config.DEFAULTS["multipv"]


def test_config_save_commonpath_does_not_mangle_sibling_directory(tmp_path, monkeypatch):
    user_dir = tmp_path / "Chess"
    user_dir.mkdir()
    sibling_dir = tmp_path / "ChessEngine"
    sibling_dir.mkdir()
    ext_sf = sibling_dir / "stockfish.exe"
    ext_sf.write_bytes(b"sf")
    in_sf = user_dir / "stockfish" / "stockfish.exe"
    in_sf.parent.mkdir()
    in_sf.write_bytes(b"sf")

    cfg_file = user_dir / "config.json"
    monkeypatch.setattr(config, "USER_DIR", str(user_dir))
    monkeypatch.setattr(config, "RES_DIR", str(user_dir))
    monkeypatch.setattr(config, "CONFIG_PATH", str(cfg_file))

    cfg = config.load()
    cfg["stockfish_path"] = str(ext_sf)
    config.save(cfg)
    assert os.path.abspath(config.load()["stockfish_path"]) == os.path.abspath(str(ext_sf))

    cfg["stockfish_path"] = str(in_sf)
    config.save(cfg)
    assert '"stockfish/stockfish.exe"' in cfg_file.read_text(encoding="utf-8")


def test_accounts_https_url_allowlist():
    assert accounts._validate_https_url("https://api.chess.com/pub/player/hikaru/games/archives").startswith("https://")
    assert accounts._validate_https_url("https://lichess.org/api/games/user/DrNykterstein").startswith("https://")

    for bad in (
        "http://api.chess.com/pub/player/hikaru",
        "file:///etc/passwd",
        "https://evil.example.com/api.chess.com",
        "ftp://lichess.org/api",
    ):
        with pytest.raises(ValueError):
            accounts._validate_https_url(bad)


def test_validation_content_length_and_json_boundaries():
    assert validation.parse_content_length(None) == 0
    assert validation.parse_content_length("128") == 128
    with pytest.raises(ValidationError):
        validation.parse_content_length("-5")
    with pytest.raises(ValidationError):
        validation.parse_content_length("abc")
    with pytest.raises(ValidationError):
        validation.parse_content_length(str(validation.MAX_BODY_BYTES + 1))

    assert validation.parse_json_object(b"") == {}
    with pytest.raises(ValidationError):
        validation.parse_json_object(b"\xff\xfe")
    with pytest.raises(ValidationError):
        validation.parse_json_object(b'"just-a-string"')


def test_logutil_and_launcher_command(monkeypatch):
    logger = logutil.get_logger("unit_test")
    logger.info("structured log smoke test")
    assert logger.name == "chess_trainer.unit_test"

    monkeypatch.setattr(config, "FROZEN", False)
    cmd = launcher.command("overlay")
    assert cmd[-1] == "--overlay" and any("app.py" in part for part in cmd)

    monkeypatch.setattr(config, "FROZEN", True)
    cmd_frozen = launcher.command("calibrate")
    assert cmd_frozen[-1] == "--calibrate" and len(cmd_frozen) == 2


def test_cross_platform_window_parsers_and_main_helpers(monkeypatch):
    import subprocess
    import chess
    import main as overlay_main
    import winutil

    # main.rotate and main.previous_position
    b = chess.Board()
    assert overlay_main.previous_position(b) == (None, None)
    b.push_san("e4")
    prev, mv = overlay_main.previous_position(b)
    assert prev is not None and mv == chess.Move.from_uci("e2e4")
    rot = overlay_main.rotate({chess.A1: chess.Piece(chess.ROOK, chess.WHITE)})
    assert rot == {chess.H8: chess.Piece(chess.ROOK, chess.WHITE)}

    # Linux wmctrl parser
    wmctrl_out = "0x02400003  0 100  200  1280 720  host Rapid Chess • lichess.org — Firefox\n"
    monkeypatch.setattr(
        subprocess, "run",
        lambda *a, **kw: subprocess.CompletedProcess(a[0], 0, stdout=wmctrl_out, stderr=""),
    )
    wins_lin = winutil._visible_windows_linux()
    assert len(wins_lin) == 1
    assert wins_lin[0][1] == "Rapid Chess • lichess.org — Firefox"
    assert wins_lin[0][2]["width"] == 1280

    # macOS osascript parser
    monkeypatch.setattr(
        subprocess, "run",
        lambda *a, **kw: subprocess.CompletedProcess(a[0], 0, stdout="Blitz Chess • lichess.org\n", stderr=""),
    )
    wins_mac = winutil._visible_windows_macos()
    assert len(wins_mac) == 1 and wins_mac[0][1] == "Blitz Chess • lichess.org"
