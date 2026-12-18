"""Tests for config persistence and settings synchronization (issue #6)."""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import config
import settings


def test_config_save_preserves_other_keys_on_settings_save(tmp_path, monkeypatch):
    cfg_path = tmp_path / "config.json"
    monkeypatch.setattr(config, "CONFIG_PATH", str(cfg_path))

    # Initial config saved by main/overlay
    initial = config.load()
    initial["think_time"] = 0.8
    config.save(initial)

    # Server updates account sync settings on disk while SettingsWindow has stale self.cfg
    on_disk = config.load()
    on_disk["lichess_user"] = "MagnusCarlsen"
    on_disk["chesscom_user"] = "Hikaru"
    on_disk["sync_limit"] = 100
    on_disk["auto_analyze"] = False
    config.save(on_disk)

    applied = []
    fake_win: Any = SimpleNamespace(
        _recording_action=None,
        _refresh_hotkey_ui=lambda: None,
        vars={"think_time": None, "hint_mode": None},
        saved_lbl=SimpleNamespace(config=lambda **kw: None),
        on_apply=lambda d: applied.append(dict(d)),
        collect=lambda: {
            **initial,
            "think_time": 1.5,
            "hint_mode": "hotkey",
            "arrow_colors": ["#111111", "#222222", "#333333"],
            "hotkeys": dict(initial["hotkeys"]),
        },
    )

    settings.SettingsWindow.save(fake_win)

    reloaded = config.load()
    assert reloaded["think_time"] == 1.5
    assert reloaded["hint_mode"] == "hotkey"
    assert reloaded["lichess_user"] == "MagnusCarlsen"
    assert reloaded["chesscom_user"] == "Hikaru"
    assert reloaded["sync_limit"] == 100
    assert reloaded["auto_analyze"] is False
    assert applied and applied[-1]["lichess_user"] == "MagnusCarlsen"


def test_overlay_poll_reloads_all_changed_settings(tmp_path, monkeypatch):
    import main

    cfg_path = tmp_path / "config.json"
    monkeypatch.setattr(config, "CONFIG_PATH", str(cfg_path))

    cfg = config.load()
    config.save(cfg)

    applied = []

    class FakeQueue:
        def get_nowait(self):
            raise main.queue.Empty

    fake_app: Any = SimpleNamespace(
        q=FakeQueue(),
        _last_mtime_check=0.0,
        _cfg_mtime=0.0,
        settings_win=None,
        _read_cfg_mtime=lambda: main.App._read_cfg_mtime(),
        apply_settings=lambda d: applied.append(dict(d)),
        root=SimpleNamespace(after=lambda *a: None),
        poll=lambda: None,
    )

    # Simulate external update (e.g. server.py or another process)
    updated = config.load()
    updated["lichess_user"] = "DrNykterstein"
    updated["think_time"] = 2.0
    updated["language"] = "de"
    config.save(updated)

    main.App.poll(fake_app)

    assert len(applied) == 1
    assert applied[0]["lichess_user"] == "DrNykterstein"
    assert applied[0]["think_time"] == 2.0
    assert applied[0]["language"] == "de"
