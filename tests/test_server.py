"""End-to-end HTTP API, static path-traversal, validation, and service resilience tests."""
from __future__ import annotations

import json
import threading
from typing import Any
from unittest.mock import MagicMock
import urllib.error
import urllib.request

import chess.engine
import pytest

import analysis
import config
import courses
import server
import services


def _request(
    base: str,
    method: str,
    path: str,
    body: Any = None,
    raw_bytes: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, Any]:
    data = raw_bytes if raw_bytes is not None else (json.dumps(body).encode("utf-8") if body is not None else None)
    hdrs = dict(headers or {})
    if data is not None and "Content-Type" not in hdrs:
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{base}{path}", data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as ex:
        payload = json.loads(ex.read().decode("utf-8") or "{}")
        return ex.code, payload


@pytest.fixture()
def api_server(tmp_path, monkeypatch):
    games_dir = tmp_path / "games"
    games_dir.mkdir()
    cfg_path = tmp_path / "config.json"
    prog_path = tmp_path / "courses_progress.json"
    monkeypatch.setattr(config, "GAMES_DIR", str(games_dir))
    monkeypatch.setattr(config, "CONFIG_PATH", str(cfg_path))
    monkeypatch.setattr(config, "COURSES_PROGRESS_PATH", str(prog_path))

    cfg = config.load()
    cfg["auto_analyze"] = False
    cfg["stockfish_path"] = str(tmp_path / "missing_stockfish")
    srv = server.make_server(cfg, port=0, start_background=False)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        yield base, games_dir
    finally:
        srv.shutdown()
        srv.server_close()


def test_health_and_config_endpoints(api_server):
    base, _ = api_server
    code, health = _request(base, "GET", "/api/health")
    assert code == 200
    assert health["status"] == "ok"
    assert health["version"] == config.VERSION

    code, cfg = _request(base, "GET", "/api/config")
    assert code == 200
    assert "language" in cfg

    code, updated = _request(base, "POST", "/api/config", {"language": "de"})
    assert code == 200
    assert updated["language"] == "de"

    code, err = _request(base, "POST", "/api/config", {"language": "invalid-lang"})
    assert code == 400
    assert "error" in err


def test_games_import_get_analyze_validation_and_delete(api_server):
    base, _ = api_server
    code, items = _request(base, "GET", "/api/games")
    assert code == 200 and items == []

    # Invalid PGNs rejected with 400
    code, _ = _request(base, "POST", "/api/games/import", {"pgn": "   "})
    assert code == 400

    # Valid PGN import
    code, created = _request(base, "POST", "/api/games/import", {"pgn": "1. e4 e5 2. Nf3 Nc6 1-0"})
    assert code == 200
    gid = created["id"]

    code, items = _request(base, "GET", "/api/games")
    assert code == 200 and len(items) == 1 and items[0]["id"] == gid

    code, detail = _request(base, "GET", f"/api/games/{gid}")
    assert code == 200 and detail["id"] == gid and "1. e4 e5" in detail["pgn"]

    code, st = _request(base, "GET", f"/api/games/{gid}/status")
    assert code == 200 and st["state"] == "idle"

    # Bad preset -> 400; missing game -> 404
    code, _ = _request(base, "POST", f"/api/games/{gid}/analyze", {"preset": " invalid "})
    assert code == 400
    code, _ = _request(base, "POST", "/api/games/does_not_exist/analyze", {"preset": "fast"})
    assert code == 404

    # Delete game -> 200, second delete -> 404
    code, _ = _request(base, "DELETE", f"/api/games/{gid}")
    assert code == 200
    code, _ = _request(base, "GET", f"/api/games/{gid}")
    assert code == 404
    code, _ = _request(base, "DELETE", f"/api/games/{gid}")
    assert code == 404


def test_courses_hotkeys_and_eval_validation(api_server):
    base, _ = api_server
    all_courses = courses.load()
    first_course = all_courses[0]["id"]
    first_lesson = all_courses[0]["lessons"][0]["id"]

    code, res = _request(base, "POST", "/api/courses/progress", {"lesson_id": first_lesson, "completed": True})
    assert code == 200 and first_lesson in res["completed"]

    code, res = _request(base, "POST", "/api/courses/progress", {"reset": True, "course_id": first_course})
    assert code == 200 and first_lesson not in res["completed"]

    code, _ = _request(base, "POST", "/api/courses/progress", {"lesson_id": "nonexistent_lesson_xyz"})
    assert code == 400
    code, _ = _request(base, "POST", "/api/courses/progress", {})
    assert code == 400

    # Hotkeys validation
    code, _ = _request(base, "POST", "/api/hotkeys", {"hotkeys": "not-a-dict"})
    assert code == 400
    code, _ = _request(base, "POST", "/api/hotkeys", {"hotkeys": {"unknown_act": "<f7>"}})
    assert code == 400
    code, hk = _request(base, "POST", "/api/hotkeys", {"reset": True})
    assert code == 200 and hk["hotkeys"]["reveal"] == "<f7>"

    # Eval validation
    code, _ = _request(base, "POST", "/api/eval", {"fen": "not-a-valid-fen"})
    assert code == 400
    code, _ = _request(base, "POST", "/api/eval", {"fen": "8/8/8/8/8/8/8/4K2k w - - 0 1", "multipv": True})
    assert code == 400


def test_malformed_json_and_unknown_routes(api_server):
    base, _ = api_server
    code, _ = _request(base, "POST", "/api/config", raw_bytes=b"{malformed-json")
    assert code == 400
    code, _ = _request(base, "POST", "/api/config", raw_bytes=b"[1, 2, 3]")
    assert code == 400
    code, _ = _request(base, "GET", "/api/does-not-exist")
    assert code == 404
    code, _ = _request(base, "POST", "/api/does-not-exist", {})
    assert code == 404


def test_static_path_traversal_blocked(tmp_path):
    web_dir = tmp_path / "dist"
    web_dir.mkdir()
    index_file = web_dir / "index.html"
    index_file.write_text("<html>ok</html>", encoding="utf-8")
    asset_file = web_dir / "app.js"
    asset_file.write_text("console.log(1)", encoding="utf-8")

    # Sibling folder whose name shares the "dist" prefix (classic startswith bypass!)
    sibling = tmp_path / "dist_secret"
    sibling.mkdir()
    secret = sibling / "secret.txt"
    secret.write_text("TOP_SECRET", encoding="utf-8")

    assert server.Handler._resolve_static_path("/app.js", str(web_dir)) == str(asset_file)
    assert server.Handler._resolve_static_path("/../dist_secret/secret.txt", str(web_dir)) == str(index_file)
    assert server.Handler._resolve_static_path("/../../etc/passwd", str(web_dir)) == str(index_file)


def test_static_serving_and_live_stop(api_server, tmp_path, monkeypatch):
    base, games_dir = api_server
    # Corrupt PGN file is skipped gracefully by Store.list()
    (games_dir / "corrupt.pgn").write_bytes(b"\xff\xfe\x00\x00")
    code, items = _request(base, "GET", "/api/games")
    assert code == 200 and isinstance(items, list)

    # Static SPA serving
    req = urllib.request.Request(f"{base}/")
    with urllib.request.urlopen(req, timeout=5) as resp:
        html = resp.read().decode("utf-8")
        assert resp.status == 200 and "<html" in html.lower()

    # Stop when overlay is not running returns ok
    monkeypatch.setattr(config, "STOP_FLAG", str(tmp_path / "overlay.stop"))
    code, stop_res = _request(base, "POST", "/api/live/stop", {})
    assert code == 200 and stop_res["ok"] is True


def test_live_eval_recovers_after_engine_crash(monkeypatch):
    dead_engine = MagicMock()
    good_engine = MagicMock()
    calls = {"popen": 0, "eval": 0}

    def fake_popen(_path: str):
        calls["popen"] += 1
        return dead_engine if calls["popen"] == 1 else good_engine

    def fake_eval(eng, _board, _limit, multipv=3):
        calls["eval"] += 1
        if eng is dead_engine:
            raise chess.engine.EngineTerminatedError("stockfish died")
        return {"cp": 35, "mate": None, "lines": [], "depth": 12}

    monkeypatch.setattr(analysis, "_popen", fake_popen)
    monkeypatch.setattr(analysis, "eval_position", fake_eval)

    le = services.LiveEval("dummy-stockfish")
    res = le.eval(chess.STARTING_FEN, multipv=2)
    assert res["cp"] == 35
    assert calls["popen"] == 2
    assert dead_engine.quit.called
    le.close()
    assert good_engine.quit.called
