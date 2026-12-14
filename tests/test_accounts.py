"""Tests fuer Lichess-/Chess.com-Synchronisation und automatische Hintergrund-Analyse."""
import json
import threading
import time
import urllib.error
import urllib.request

import pytest

import accounts
import config
import server

SAMPLE_PGN_1 = (
    '[Event "Live Chess"]\n'
    '[Site "Chess.com"]\n'
    '[Date "2026.12.14"]\n'
    '[White "Alice"]\n'
    '[Black "Bob"]\n'
    '[Result "1-0"]\n\n'
    '1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0\n'
)

SAMPLE_PGN_2 = (
    '[Event "Rated Blitz game"]\n'
    '[Date "2026.12.13"]\n'
    '[White "Charlie"]\n'
    '[Black "Alice"]\n'
    '[Result "0-1"]\n\n'
    '1. f3 e5 2. g4 Qh4# 0-1\n'
)


def test_clean_username():
    assert accounts.clean_username("  @MagnusCarlsen ") == "MagnusCarlsen"
    assert accounts.clean_username("dr_nykterstein-1") == "dr_nykterstein-1"
    assert accounts.clean_username("") == ""
    assert accounts.clean_username("   ") == ""
    with pytest.raises(ValueError):
        accounts.clean_username("bad user/name")


def test_fetch_chesscom_filters_and_sets_me_header():
    arch_url = "https://api.chess.com/pub/player/alice/games/2026/12"
    payloads = {
        "https://api.chess.com/pub/player/alice/games/archives": json.dumps({"archives": [arch_url]}).encode(),
        arch_url: json.dumps({
            "games": [
                {"url": "https://www.chess.com/game/live/100", "rules": "chess960", "pgn": SAMPLE_PGN_1},
                {"url": "https://www.chess.com/game/live/101", "rules": "chess", "pgn": '[White "Alice"]\n[Black "Bob"]\n\n*\n'},
                {"url": "https://www.chess.com/game/live/102", "rules": "chess", "pgn": SAMPLE_PGN_2, "end_time": 1700000000},
                {"url": "https://www.chess.com/game/live/103", "rules": "chess", "pgn": SAMPLE_PGN_1, "end_time": 1700001000},
            ]
        }).encode(),
    }

    res = accounts.fetch_chesscom("Alice", limit=10, fetcher=lambda u, _a: payloads[u])
    assert [gid for gid, _ in res] == ["chesscom_live_103", "chesscom_live_102"]
    assert '[Me "white"]' in res[0][1]
    assert '[Site "Chess.com"]' in res[0][1]
    assert '[Me "black"]' in res[1][1]


def test_fetch_lichess_ndjson_filters_and_sets_me_header():
    lines = [
        json.dumps({"id": "game001", "variant": "standard", "createdAt": 1700001000000, "pgn": SAMPLE_PGN_1}),
        json.dumps({"id": "game002", "variant": "antichess", "createdAt": 1700000500000, "pgn": SAMPLE_PGN_2}),
        json.dumps({"id": "game003", "variant": "standard", "createdAt": 1700000000000, "pgn": SAMPLE_PGN_2}),
    ]
    raw = ("\n".join(lines) + "\n").encode()
    res = accounts.fetch_lichess("alice", limit=10, fetcher=lambda _u, _a: raw)
    assert [gid for gid, _ in res] == ["lichess_game001", "lichess_game003"]
    assert '[Site "Lichess"]' in res[0][1]
    assert '[Me "white"]' in res[0][1]
    assert '[Me "black"]' in res[1][1]


def test_store_import_synced_deduplicates(tmp_path):
    store = server.Store(str(tmp_path))
    assert store.import_synced("lichess_abc123", SAMPLE_PGN_1) is True
    assert store.import_synced("lichess_abc123", SAMPLE_PGN_1) is False
    assert len(store.list()) == 1


def test_account_sync_and_auto_analyze(tmp_path, stockfish):
    store = server.Store(str(tmp_path))
    cfg = dict(config.DEFAULTS)
    cfg["stockfish_path"] = stockfish
    cfg["threads"] = 1
    cfg["auto_analyze"] = True
    cfg["chesscom_user"] = "Alice"
    cfg["lichess_user"] = "Alice"

    analyzer = server.Analyzer(store, cfg, default_preset="fast")
    sync = server.AccountSync(
        store,
        analyzer,
        cfg,
        fetch_chesscom=lambda u, limit=50: [("chesscom_live_1", SAMPLE_PGN_1)],
        fetch_lichess=lambda u, limit=50: [("lichess_abc", SAMPLE_PGN_2)],
    )

    sync.trigger()
    deadline = time.time() + 45.0
    while time.time() < deadline:
        st = sync.status()
        items = store.list()
        if st["state"] == "done" and len(items) == 2 and all(g["analyzed"] for g in items):
            break
        time.sleep(0.2)

    assert sync.status()["state"] == "done"
    assert sync.status()["imported"] == 2
    items = store.list()
    assert len(items) == 2
    assert all(g["analyzed"] for g in items)
    assert all(g["accuracy"]["white"] is not None for g in items)


def test_accounts_api_endpoints(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_PATH", str(tmp_path / "config.json"))
    monkeypatch.setattr(config, "GAMES_DIR", str(tmp_path / "games"))
    monkeypatch.setattr(config, "COURSES_PROGRESS_PATH", str(tmp_path / "courses_progress.json"))

    srv = server.make_server(config.load(), port=0, start_background=False)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        with urllib.request.urlopen(f"{base}/api/accounts") as resp:
            acc = json.loads(resp.read().decode())
        assert acc["lichess_user"] == ""
        assert acc["chesscom_user"] == ""
        assert acc["auto_analyze"] is True

        req = urllib.request.Request(
            f"{base}/api/accounts",
            data=json.dumps({
                "chesscom_user": "@MagnusCarlsen",
                "lichess_user": "DrNykterstein",
                "sync_limit": 25,
                "auto_analyze": True,
                "sync": False,
            }).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            saved = json.loads(resp.read().decode())
        assert saved["chesscom_user"] == "MagnusCarlsen"
        assert saved["lichess_user"] == "DrNykterstein"
        assert saved["sync_limit"] == 25

        bad_req = urllib.request.Request(
            f"{base}/api/accounts",
            data=json.dumps({"chesscom_user": "bad user!!", "sync": False}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(bad_req)
        assert exc.value.code == 400
    finally:
        srv.shutdown()
        srv.server_close()
