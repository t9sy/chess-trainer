"""Domain services for game storage, background Stockfish analysis, account sync, and live eval."""
from __future__ import annotations

from collections import deque
from collections.abc import Callable
import datetime as dt
import io
import json
import os
import re
import threading
from typing import Any

import chess
import chess.engine
import chess.pgn

import accounts
import analysis
import logutil

logger = logutil.get_logger(__name__)
ID_RE = re.compile(r"^[\w\-]+$")


class Store:
    """File-backed PGN and JSON analysis store."""

    def __init__(self, directory: str):
        self.dir = directory
        os.makedirs(directory, exist_ok=True)

    def _pgn(self, gid: str) -> str:
        return os.path.join(self.dir, f"{gid}.pgn")

    def _ana(self, gid: str) -> str:
        return os.path.join(self.dir, f"{gid}.analysis.json")

    def exists(self, gid: str) -> bool:
        return bool(isinstance(gid, str) and ID_RE.match(gid)) and os.path.exists(self._pgn(gid))

    def list(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for fname in os.listdir(self.dir):
            if not fname.endswith(".pgn"):
                continue
            gid = fname[:-4]
            try:
                with open(self._pgn(gid), encoding="utf-8") as fh:
                    game = chess.pgn.read_game(fh)
                if game is None:
                    continue
                h = game.headers
                plies = sum(1 for _ in game.mainline_moves())
                item: dict[str, Any] = {
                    "id": gid,
                    "white": h.get("White", "?"),
                    "black": h.get("Black", "?"),
                    "result": h.get("Result", "*"),
                    "date": h.get("Date", ""),
                    "time": h.get("Time", ""),
                    "event": h.get("Event", ""),
                    "site": h.get("Site", ""),
                    "me": h.get("Me"),
                    "plies": plies,
                    "analyzed": False,
                    "mtime": os.path.getmtime(self._pgn(gid)),
                }
                if os.path.exists(self._ana(gid)):
                    with open(self._ana(gid), encoding="utf-8") as fh:
                        a = json.load(fh)
                    item.update(
                        analyzed=True,
                        accuracy={c: a["summary"][c]["accuracy"] for c in ("white", "black")},
                        opening=a.get("opening"),
                    )
                out.append(item)
            except Exception:
                logger.warning("Skipping unreadable game file '%s'", fname, exc_info=True)
        out.sort(key=lambda x: (x["date"], x["time"], x["mtime"]), reverse=True)
        return out

    def get(self, gid: str) -> dict[str, Any]:
        with open(self._pgn(gid), encoding="utf-8") as fh:
            pgn = fh.read()
        ana = None
        if os.path.exists(self._ana(gid)):
            with open(self._ana(gid), encoding="utf-8") as fh:
                ana = json.load(fh)
        game = chess.pgn.read_game(io.StringIO(pgn))
        return {"id": gid, "pgn": pgn, "headers": dict(game.headers) if game else {}, "analysis": ana}

    def import_pgn(self, pgn: str) -> str:
        game = analysis.validate_pgn(pgn)
        h = game.headers
        now = dt.datetime.now()
        if h.get("Date", "????.??.??").startswith("?"):
            h["Date"] = now.strftime("%Y.%m.%d")
        if "Time" not in h and "UTCTime" in h:
            h["Time"] = h["UTCTime"]
        if h.get("Site", "?") in ("?", ""):
            h["Site"] = "Import"
        base = "import_" + now.strftime("%Y-%m-%d_%H-%M-%S")
        gid, n = base, 1
        while os.path.exists(self._pgn(gid)):
            n += 1
            gid = f"{base}_{n}"
        exporter = chess.pgn.StringExporter(headers=True, variations=False, comments=False)
        tmp = self._pgn(gid) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(game.accept(exporter) + "\n")
        os.replace(tmp, self._pgn(gid))
        return gid

    def import_synced(self, gid: str, pgn: str) -> bool:
        """Stores a synced game under a deterministic ID (True if newly added, False if already present)."""
        if not ID_RE.match(gid) or os.path.exists(self._pgn(gid)):
            return False
        game = analysis.validate_pgn(pgn)
        exporter = chess.pgn.StringExporter(headers=True, variations=False, comments=False)
        tmp = self._pgn(gid) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(game.accept(exporter) + "\n")
        os.replace(tmp, self._pgn(gid))
        return True

    def save_analysis(self, gid: str, data: dict[str, Any]) -> None:
        tmp = self._ana(gid) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, separators=(",", ":"))
        os.replace(tmp, self._ana(gid))

    def delete(self, gid: str) -> None:
        for p in (self._pgn(gid), self._ana(gid)):
            if os.path.exists(p):
                os.remove(p)


class Analyzer:
    """Background Stockfish game-review queue with priority promotion."""

    def __init__(self, store: Store, cfg: dict[str, Any], default_preset: str = "normal"):
        self.store, self.cfg, self.default_preset = store, cfg, default_preset
        self.pending: deque[tuple[str, str]] = deque()
        self.status: dict[str, dict[str, Any]] = {}
        self.lock = threading.Lock()
        self.cond = threading.Condition(self.lock)
        threading.Thread(target=self._run, daemon=True).start()

    def _engine_ready(self) -> bool:
        p = self.cfg.get("stockfish_path") or ""
        return bool(p) and os.path.isfile(p)

    def submit(self, gid: str, preset: str | None = None, priority: bool = False) -> None:
        chosen = preset or self.default_preset
        with self.cond:
            st = self.status.get(gid)
            if st and st["state"] == "running":
                return
            if st and st["state"] == "queued":
                if priority:
                    self.pending = deque(x for x in self.pending if x[0] != gid)
                    self.pending.appendleft((gid, chosen))
                    self.status[gid]["preset"] = chosen
                return
            self.status[gid] = {"state": "queued", "progress": 0.0, "preset": chosen}
            if priority:
                self.pending.appendleft((gid, chosen))
            else:
                self.pending.append((gid, chosen))
            self.cond.notify()

    def cancel(self, gid: str) -> None:
        with self.cond:
            self.pending = deque(x for x in self.pending if x[0] != gid)
            st = self.status.get(gid)
            if st and st["state"] != "running":
                self.status.pop(gid, None)

    def enqueue_unanalyzed(self, preset: str | None = None) -> int:
        chosen = preset or self.default_preset
        if not self.cfg.get("auto_analyze", True) or not self._engine_ready():
            return 0
        added = 0
        for g in self.store.list():
            if g["analyzed"] or g["plies"] <= 0:
                continue
            gid = g["id"]
            with self.cond:
                st = self.status.get(gid)
                if st and st["state"] in ("queued", "running", "done", "error"):
                    continue
                self.status[gid] = {"state": "queued", "progress": 0.0, "preset": chosen}
                self.pending.append((gid, chosen))
                added += 1
        if added:
            with self.cond:
                self.cond.notify()
        return added

    def get(self, gid: str) -> dict[str, Any]:
        with self.lock:
            return dict(self.status.get(gid) or {"state": "idle", "progress": 0.0})

    def _run(self) -> None:
        while True:
            with self.cond:
                while not self.pending:
                    self.cond.wait()
                gid, preset = self.pending.popleft()
                if not self.store.exists(gid):
                    self.status.pop(gid, None)
                    continue
                self.status[gid] = {"state": "running", "progress": 0.0, "preset": preset}

            def prog(p: float, cur_gid: str = gid) -> None:
                with self.lock:
                    if cur_gid in self.status:
                        self.status[cur_gid]["progress"] = round(p, 3)

            try:
                pgn = self.store.get(gid)["pgn"]
                res = analysis.analyse_game(
                    pgn,
                    self.cfg["stockfish_path"],
                    preset,
                    threads=max(1, int(self.cfg.get("threads", 2))),
                    hash_mb=256,
                    progress=prog,
                )
                if self.store.exists(gid):
                    self.store.save_analysis(gid, res)
                    with self.lock:
                        self.status[gid] = {"state": "done", "progress": 1.0, "preset": preset}
            except Exception as ex:
                logger.exception("Game analysis failed for '%s'", gid)
                with self.lock:
                    self.status[gid] = {"state": "error", "progress": 0.0, "error": str(ex)}


class AccountSync:
    """Synchronizes public Lichess and Chess.com games in the background."""

    def __init__(
        self,
        store: Store,
        analyzer: Analyzer,
        cfg: dict[str, Any],
        fetch_chesscom: Callable[..., list[tuple[str, str]]] | None = None,
        fetch_lichess: Callable[..., list[tuple[str, str]]] | None = None,
    ):
        self.store = store
        self.analyzer = analyzer
        self.cfg = cfg
        self._fetch_chesscom = fetch_chesscom or accounts.fetch_chesscom
        self._fetch_lichess = fetch_lichess or accounts.fetch_lichess
        self.lock = threading.Lock()
        self._state: dict[str, Any] = {
            "state": "idle",
            "imported": 0,
            "checked": 0,
            "errors": {},
            "last_sync": None,
        }

    def status(self) -> dict[str, Any]:
        with self.lock:
            out = dict(self._state)
            out["errors"] = dict(self._state["errors"])
            return out

    def trigger(self) -> dict[str, Any]:
        cc = (self.cfg.get("chesscom_user") or "").strip()
        li = (self.cfg.get("lichess_user") or "").strip()
        with self.lock:
            if self._state["state"] == "syncing":
                return dict(self._state)
            if not cc and not li:
                self._state.update(state="idle", imported=0, checked=0, errors={})
                return dict(self._state)
            self._state.update(state="syncing", imported=0, checked=0, errors={})
        threading.Thread(
            target=self._run,
            args=(cc, li, int(self.cfg.get("sync_limit", 50))),
            daemon=True,
        ).start()
        return self.status()

    def _run(self, cc: str, li: str, limit: int) -> None:
        imported = 0
        checked = 0
        errors: dict[str, str] = {}

        for site_key, user, fn in (("chesscom", cc, self._fetch_chesscom), ("lichess", li, self._fetch_lichess)):
            if not user:
                continue
            try:
                games = fn(user, limit=limit)
                for gid, pgn in games:
                    checked += 1
                    try:
                        if self.store.import_synced(gid, pgn):
                            imported += 1
                            with self.lock:
                                self._state["imported"] = imported
                                self._state["checked"] = checked
                            if self.cfg.get("auto_analyze", True) and self.analyzer._engine_ready():
                                self.analyzer.submit(gid, priority=False)
                    except ValueError:
                        logger.debug("Skipped invalid synced game '%s' from %s", gid, site_key)
            except Exception as ex:
                logger.warning("Account sync failed for %s (%s): %s", site_key, user, ex)
                errors[site_key] = str(ex)

        self.analyzer.enqueue_unanalyzed()
        now = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self.lock:
            self._state.update(
                state="error" if (errors and imported == 0 and checked == 0) else "done",
                imported=imported,
                checked=checked,
                errors=errors,
                last_sync=now,
            )


class LiveEval:
    """Dedicated Stockfish instance for interactive position exploration with crash recovery."""

    def __init__(self, path: str):
        self.path = path
        self.engine: chess.engine.SimpleEngine | None = None
        self.lock = threading.Lock()

    def _close_locked(self) -> None:
        if self.engine is not None:
            try:
                self.engine.quit()
            except Exception:
                pass
            self.engine = None

    def close(self) -> None:
        with self.lock:
            self._close_locked()

    def eval(self, fen: str, multipv: int = 3, depth: int = 18) -> dict[str, Any]:
        board = chess.Board(fen)
        limit = chess.engine.Limit(depth=depth, time=1.5)
        clamped_mpv = max(1, min(5, multipv))
        with self.lock:
            for attempt in range(2):
                try:
                    if self.engine is None:
                        self.engine = analysis._popen(self.path)
                        self.engine.configure({"Threads": 2, "Hash": 64})
                    ev = analysis.eval_position(self.engine, board, limit, multipv=clamped_mpv)
                    break
                except (chess.engine.EngineError, OSError):
                    logger.warning("LiveEval engine terminated, restarting (attempt %d)", attempt + 1)
                    self._close_locked()
                    if attempt == 1:
                        raise
        ev["fen"] = fen
        ev["win"] = round(analysis.win_percent(ev["cp"]), 2)
        op = analysis.openings().get(board.epd())
        ev["opening"] = {"eco": op[0], "name": op[1]} if op else None
        ev["book"] = op is not None
        return ev
