"""Tests fuer konfigurierbare Hotkeys (hotkeys.py + config.py)."""
from types import SimpleNamespace
import subprocess
import sys

import pytest

import config
import hotkeys
import i18n


@pytest.mark.parametrize("stmt", [
    "import hotkeys, i18n, config",
    "import config; config.load()",
    "import i18n, hotkeys",
    (
        "import sys, types; "
        "tk = types.ModuleType('tkinter'); tk.colorchooser = types.ModuleType('tkinter.colorchooser'); "
        "tk.ttk = types.ModuleType('tkinter.ttk'); tk.Tk = object; tk.Variable = object; tk.Toplevel = object; "
        "tk.Button = object; tk.Label = object; tk.Frame = object; tk.Canvas = object; "
        "tk.StringVar = object; tk.DoubleVar = object; tk.BooleanVar = object; tk.Checkbutton = object; "
        "tk.TclError = Exception; "
        "sys.modules.setdefault('tkinter', tk); "
        "sys.modules.setdefault('tkinter.colorchooser', tk.colorchooser); "
        "sys.modules.setdefault('tkinter.ttk', tk.ttk); "
        "m = types.ModuleType('mss'); m.mss = object; sys.modules.setdefault('mss', m); "
        "import config, vision, tracker, engine, hints, hotkeys, overlay, settings, calibrate, recorder, players, server, analysis, courses; "
        "assert settings.CHOICES['hint_mode']"
    ),
])
def test_fresh_interpreter_import_order(stmt):
    r = subprocess.run([sys.executable, "-c", stmt], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_all_python_files_compile():
    import glob
    import os
    import py_compile
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for path in glob.glob(os.path.join(root, "*.py")):
        py_compile.compile(path, doraise=True)


def test_server_hotkeys_and_courses_api(tmp_path, monkeypatch):
    import json
    import threading
    import urllib.request
    import server

    monkeypatch.setattr(config, "CONFIG_PATH", str(tmp_path / "config.json"))
    monkeypatch.setattr(config, "GAMES_DIR", str(tmp_path / "games"))
    monkeypatch.setattr(config, "COURSES_PROGRESS_PATH", str(tmp_path / "courses_progress.json"))

    srv = server.make_server(config.load(), port=0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        with urllib.request.urlopen(f"{base}/api/live") as resp:
            live = json.loads(resp.read().decode())
        assert live["hotkeys"]["reveal"] == "<f7>"

        req = urllib.request.Request(
            f"{base}/api/hotkeys",
            data=json.dumps({"hotkeys": {"reveal": "Alt+H", "reset": ""}}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            saved = json.loads(resp.read().decode())
        assert saved["hotkeys"]["reveal"] == "<alt>+h"
        assert saved["hotkeys"]["reset"] == ""

        with urllib.request.urlopen(f"{base}/api/courses") as resp:
            crs = json.loads(resp.read().decode())
        assert len(crs["courses"]) >= 10
    finally:
        srv.shutdown()
        srv.server_close()


@pytest.mark.parametrize("raw,expected", [
    ("<f7>", "<f7>"),
    ("F7", "<f7>"),
    ("f12", "<f12>"),
    ("Alt+H", "<alt>+h"),
    ("shift + ctrl + h", "<ctrl>+<shift>+h"),
    ("Strg+Umschalt+F2", "<ctrl>+<shift>+<f2>"),
    ("Ctrl+PgUp", "<ctrl>+<page_up>"),
    ("Space", "<space>"),
    ("ArrowRight", "<right>"),
    ("7", "7"),
    ("[", "["),
    ("", ""),
    ("  ", ""),
    ("none", ""),
    ("OFF", ""),
])
def test_normalize_valid(raw, expected):
    assert hotkeys.normalize(raw) == expected


@pytest.mark.parametrize("raw", [
    None,
    "Ctrl",
    "<ctrl>+<shift>",
    "F25",
    "a+b",
    "+",
    "Ctrl+",
    "<unknown_key>",
])
def test_normalize_invalid(raw):
    assert hotkeys.normalize(raw) is None


def test_format_key():
    assert hotkeys.format_key("<f7>") == "F7"
    assert hotkeys.format_key("<ctrl>+<shift>+h") == "Ctrl+Shift+H"
    assert hotkeys.format_key("<alt>+<page_up>") == "Alt+PgUp"
    assert hotkeys.format_key("") == ""


def test_normalize_map_and_conflict_resolution():
    # Standardwerte ohne Eingabe
    m0 = hotkeys.normalize_map(None)
    assert m0 == hotkeys.DEFAULTS
    assert m0 is not hotkeys.DEFAULTS

    # Teil-Konfiguration + Deaktivierung einzelner Hotkeys
    m1 = hotkeys.normalize_map({"reveal": "Alt+H", "reset": ""})
    assert m1["reveal"] == "<alt>+h"
    assert m1["reset"] == ""
    assert m1["settings"] == "<f6>"

    # Explizit gesetzte Taste gewinnt gegen unveraenderten Default
    m2 = hotkeys.normalize_map({"reveal": "<f6>"})
    assert m2["reveal"] == "<f6>"
    assert m2["settings"] == ""

    # assign loest Doppelbelegungen automatisch auf
    m3 = hotkeys.assign(hotkeys.DEFAULTS, "reveal", "<f8>")
    assert m3["reveal"] == "<f8>"
    assert m3["toggle"] == ""

    with pytest.raises(ValueError):
        hotkeys.assign(hotkeys.DEFAULTS, "unknown", "<f7>")
    with pytest.raises(ValueError):
        hotkeys.assign(hotkeys.DEFAULTS, "reveal", "Ctrl+")


def test_from_tk_event():
    alt_mask = 0x20000 if sys.platform == "win32" else 0x0008

    assert hotkeys.from_tk_event(SimpleNamespace(keysym="Control_L", state=0, keycode=0)) is None
    assert hotkeys.from_tk_event(SimpleNamespace(keysym="Escape", state=0, keycode=0)) == "CANCEL"
    assert hotkeys.from_tk_event(SimpleNamespace(keysym="Escape", state=0x0004, keycode=0)) is None
    assert hotkeys.from_tk_event(SimpleNamespace(keysym="F7", state=0, keycode=0)) == "<f7>"
    assert hotkeys.from_tk_event(SimpleNamespace(keysym="h", state=alt_mask, keycode=0)) == "<alt>+h"
    assert hotkeys.from_tk_event(SimpleNamespace(keysym="Tab", state=0x0004 | 0x0001, keycode=0)) == "<ctrl>+<shift>+<tab>"
    assert hotkeys.from_tk_event(SimpleNamespace(keysym="KP_7", state=0, keycode=0)) == "7"


def test_summary_and_config_roundtrip(tmp_path, monkeypatch):
    i18n.set_language("en-US")
    s = hotkeys.summary({"settings": "<f6>", "reveal": "<alt>+h", "toggle": "", "flip_turn": "",
                         "flip_board": "", "reset": "", "quit": "<f12>"}, sep=" · ")
    assert "F6 settings" in s
    assert "Alt+H hint" in s
    assert "F8" not in s

    all_off = {k: "" for k in hotkeys.ACTIONS}
    assert hotkeys.summary(all_off) == i18n.t("hk.none_active")

    cfg_file = tmp_path / "config.json"
    monkeypatch.setattr(config, "CONFIG_PATH", str(cfg_file))
    cfg = config.load()
    cfg["hotkeys"]["reveal"] = "Alt+H"
    cfg["hotkeys"]["reset"] = ""
    config.save(cfg)

    reloaded = config.load()
    assert reloaded["hotkeys"]["reveal"] == "<alt>+h"
    assert reloaded["hotkeys"]["reset"] == ""
    assert reloaded["hotkeys"]["settings"] == "<f6>"
