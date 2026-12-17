"""Lokales Backend fuer die Analyse-Oberflaeche (nur 127.0.0.1).

API:
  GET    /api/games                 Liste aller Partien
  GET    /api/games/<id>            PGN + Analyse (falls vorhanden)
  POST   /api/games/import          {"pgn": "..."}  -> {"id": ...}
  DELETE /api/games/<id>
  POST   /api/games/<id>/analyze    {"preset": "fast|normal|deep"}
  GET    /api/games/<id>/status     Fortschritt der Analyse
  POST   /api/eval                  {"fen": "...", "multipv": 3}  Live-Bewertung (Erkunden)
  GET    /api/courses               Interaktive Kurse + Fortschritt
  POST   /api/courses/progress      {"lesson_id": "...", "completed": true} / {"reset": true}
  GET    /api/accounts              Lichess/Chess.com-Konten + Sync-Status
  POST   /api/accounts              {"lichess_user": "...", "chesscom_user": "...", "sync_limit": 50, "auto_analyze": true}
  POST   /api/accounts/sync         Synchronisation manuell starten
  POST   /api/hotkeys               {"hotkeys": {...}} / {"reset": true}
  GET    /api/config                Einstellungen fuers Frontend
"""
from __future__ import annotations

from collections import deque
import datetime as dt
import io
import json
import mimetypes
import os
import re
import threading
import time
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import chess
import chess.engine
import chess.pgn

import accounts
import analysis
import config
import courses
import fairplay
import hotkeys
import i18n

WEB_DIR = config.WEB_DIR
ID_RE = re.compile(r"^[\w\-]+$")


# ---------------------------------------------------------------- Speicher
class Store:
    def __init__(self, directory: str):
        self.dir = directory
        os.makedirs(directory, exist_ok=True)

    def _pgn(self, gid):
        return os.path.join(self.dir, f"{gid}.pgn")

    def _ana(self, gid):
        return os.path.join(self.dir, f"{gid}.analysis.json")

    def exists(self, gid) -> bool:
        return bool(ID_RE.match(gid)) and os.path.exists(self._pgn(gid))

    def list(self) -> list[dict]:
        out = []
        for f in os.listdir(self.dir):
            if not f.endswith(".pgn"):
                continue
            gid = f[:-4]
            try:
                with open(self._pgn(gid), encoding="utf-8") as fh:
                    game = chess.pgn.read_game(fh)
                if game is None:
                    continue
                h = game.headers
                plies = sum(1 for _ in game.mainline_moves())
                item = {"id": gid, "white": h.get("White", "?"), "black": h.get("Black", "?"),
                        "result": h.get("Result", "*"), "date": h.get("Date", ""), "time": h.get("Time", ""),
                        "event": h.get("Event", ""), "site": h.get("Site", ""), "me": h.get("Me"),
                        "plies": plies, "analyzed": False,
                        "mtime": os.path.getmtime(self._pgn(gid))}
                if os.path.exists(self._ana(gid)):
                    with open(self._ana(gid), encoding="utf-8") as fh:
                        a = json.load(fh)
                    item.update(analyzed=True,
                                accuracy={c: a["summary"][c]["accuracy"] for c in ("white", "black")},
                                opening=a.get("opening"))
                out.append(item)
            except Exception:
                traceback.print_exc()
        out.sort(key=lambda x: (x["date"], x["time"], x["mtime"]), reverse=True)
        return out

    def get(self, gid) -> dict:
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
        with open(self._pgn(gid), "w", encoding="utf-8") as fh:
            fh.write(game.accept(exporter) + "\n")
        return gid

    def import_synced(self, gid: str, pgn: str) -> bool:
        """Speichert eine synchronisierte Partie unter fester ID (True = neu, False = bereits vorhanden)."""
        if not ID_RE.match(gid) or os.path.exists(self._pgn(gid)):
            return False
        game = analysis.validate_pgn(pgn)
        exporter = chess.pgn.StringExporter(headers=True, variations=False, comments=False)
        tmp = self._pgn(gid) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(game.accept(exporter) + "\n")
        os.replace(tmp, self._pgn(gid))
        return True

    def save_analysis(self, gid, data):
        tmp = self._ana(gid) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, separators=(",", ":"))
        os.replace(tmp, self._ana(gid))

    def delete(self, gid):
        for p in (self._pgn(gid), self._ana(gid)):
            if os.path.exists(p):
                os.remove(p)


# ---------------------------------------------------------------- Analyse-Jobs
class Analyzer:
    def __init__(self, store: Store, cfg: dict, default_preset: str = "normal"):
        self.store, self.cfg, self.default_preset = store, cfg, default_preset
        self.pending: deque[tuple[str, str]] = deque()
        self.status: dict[str, dict] = {}
        self.lock = threading.Lock()
        self.cond = threading.Condition(self.lock)
        threading.Thread(target=self._run, daemon=True).start()

    def _engine_ready(self) -> bool:
        p = self.cfg.get("stockfish_path") or ""
        return bool(p) and os.path.isfile(p)

    def submit(self, gid: str, preset: str | None = None, priority: bool = False):
        preset = preset or self.default_preset
        with self.cond:
            st = self.status.get(gid)
            if st and st["state"] == "running":
                return
            if st and st["state"] == "queued":
                if priority:
                    self.pending = deque(x for x in self.pending if x[0] != gid)
                    self.pending.appendleft((gid, preset))
                    self.status[gid]["preset"] = preset
                return
            self.status[gid] = {"state": "queued", "progress": 0.0, "preset": preset}
            if priority:
                self.pending.appendleft((gid, preset))
            else:
                self.pending.append((gid, preset))
            self.cond.notify()

    def cancel(self, gid: str):
        with self.cond:
            self.pending = deque(x for x in self.pending if x[0] != gid)
            st = self.status.get(gid)
            if st and st["state"] != "running":
                self.status.pop(gid, None)

    def enqueue_unanalyzed(self, preset: str | None = None) -> int:
        """Reiht alle noch nicht analysierten Partien automatisch (neueste zuerst) ein."""
        preset = preset or self.default_preset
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
                self.status[gid] = {"state": "queued", "progress": 0.0, "preset": preset}
                self.pending.append((gid, preset))
                added += 1
        if added:
            with self.cond:
                self.cond.notify()
        return added

    def get(self, gid):
        with self.lock:
            return dict(self.status.get(gid) or {"state": "idle", "progress": 0.0})

    def _run(self):
        while True:
            with self.cond:
                while not self.pending:
                    self.cond.wait()
                gid, preset = self.pending.popleft()
                if not self.store.exists(gid):
                    self.status.pop(gid, None)
                    continue
                self.status[gid] = {"state": "running", "progress": 0.0, "preset": preset}

            def prog(p, gid=gid):
                with self.lock:
                    if gid in self.status:
                        self.status[gid]["progress"] = round(p, 3)
            try:
                pgn = self.store.get(gid)["pgn"]
                res = analysis.analyse_game(pgn, self.cfg["stockfish_path"], preset,
                                            threads=max(1, int(self.cfg.get("threads", 2))),
                                            hash_mb=256, progress=prog)
                if self.store.exists(gid):
                    self.store.save_analysis(gid, res)
                    with self.lock:
                        self.status[gid] = {"state": "done", "progress": 1.0, "preset": preset}
            except Exception as ex:
                traceback.print_exc()
                with self.lock:
                    self.status[gid] = {"state": "error", "progress": 0.0, "error": str(ex)}


class AccountSync:
    """Synchronisiert oeffentliche Lichess- und Chess.com-Partien im Hintergrund."""

    def __init__(self, store: Store, analyzer: Analyzer, cfg: dict,
                 fetch_chesscom=None, fetch_lichess=None):
        self.store = store
        self.analyzer = analyzer
        self.cfg = cfg
        self._fetch_chesscom = fetch_chesscom or accounts.fetch_chesscom
        self._fetch_lichess = fetch_lichess or accounts.fetch_lichess
        self.lock = threading.Lock()
        self._state: dict = {
            "state": "idle",
            "imported": 0,
            "checked": 0,
            "errors": {},
            "last_sync": None,
        }

    def status(self) -> dict:
        with self.lock:
            out = dict(self._state)
            out["errors"] = dict(self._state["errors"])
            return out

    def trigger(self) -> dict:
        cc = (self.cfg.get("chesscom_user") or "").strip()
        li = (self.cfg.get("lichess_user") or "").strip()
        with self.lock:
            if self._state["state"] == "syncing":
                return dict(self._state)
            if not cc and not li:
                self._state.update(state="idle", imported=0, checked=0, errors={})
                return dict(self._state)
            self._state.update(state="syncing", imported=0, checked=0, errors={})
        threading.Thread(target=self._run, args=(cc, li, int(self.cfg.get("sync_limit", 50))), daemon=True).start()
        return self.status()

    def _run(self, cc: str, li: str, limit: int):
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
                        pass
            except Exception as ex:
                errors[site_key] = str(ex)

        self.analyzer.enqueue_unanalyzed()
        now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self.lock:
            self._state.update(
                state="error" if (errors and imported == 0 and checked == 0) else "done",
                imported=imported,
                checked=checked,
                errors=errors,
                last_sync=now,
            )


class LiveEval:
    """Eigene Engine-Instanz fuer schnelle Bewertungen beim freien Erkunden."""

    def __init__(self, path):
        self.path = path
        self.engine = None
        self.lock = threading.Lock()

    def eval(self, fen: str, multipv: int = 3, depth: int = 18) -> dict:
        board = chess.Board(fen)
        with self.lock:
            if self.engine is None:
                self.engine = analysis._popen(self.path)
                self.engine.configure({"Threads": 2, "Hash": 64})
            ev = analysis.eval_position(self.engine, board, chess.engine.Limit(depth=depth, time=1.5),
                                        multipv=max(1, min(5, multipv)))
        ev["fen"] = fen
        ev["win"] = round(analysis.win_percent(ev["cp"]), 2)
        op = analysis.openings().get(board.epd())
        ev["opening"] = {"eco": op[0], "name": op[1]} if op else None
        ev["book"] = op is not None
        return ev


class LiveControl:
    """Startet/stoppt Overlay und Kalibrierung als eigene Prozesse."""

    def __init__(self):
        self.proc = None
        self.calibrating = False
        self.hooks: dict = {}     # {"hide": fn, "show": fn} vom App-Fenster
        self.lock = threading.Lock()
        self.last_block: dict | None = None

    def _hook(self, name):
        fn = self.hooks.get(name)
        if fn:
            try:
                fn()
            except Exception:
                traceback.print_exc()

    def status(self) -> dict:
        cfg = config.load()
        running = self.proc is not None and self.proc.poll() is None
        disk_block = fairplay.read_block()
        if disk_block is not None:
            if self.last_block is None or float(disk_block.get("ts", 0)) >= float(self.last_block.get("ts", 0)):
                self.last_block = disk_block
        online = fairplay.check_online_match(board=cfg.get("board"), check_urls=False)
        return {
            "engine_ok": os.path.exists(cfg["stockfish_path"]),
            "calibrated": bool(cfg.get("board")) and os.path.exists(config.TEMPLATES_PATH),
            "board": cfg.get("board"),
            "overlay_running": running,
            "calibrating": self.calibrating,
            "games_dir": config.GAMES_DIR,
            "frozen": config.FROZEN,
            "hotkeys": cfg["hotkeys"],
            "blocked": self.last_block,
            "online_match": online.site if online else None,
        }

    def calibrate(self) -> dict:
        import launcher
        import tempfile
        with self.lock:
            if self.calibrating:
                return {"ok": False, "error": i18n.t("err.cal_running")}
            self.calibrating = True
        was_running = self.proc is not None and self.proc.poll() is None
        res_path = None
        try:
            if was_running:
                self.stop()
            fd, res_path = tempfile.mkstemp(prefix="ct_cal_", suffix=".txt")
            os.close(fd)
            self._hook("hide")
            time.sleep(0.7)
            code = launcher.spawn("calibrate", CT_CAL_RESULT=res_path).wait()
            mode = ""
            if code == 0 and res_path and os.path.exists(res_path):
                try:
                    with open(res_path, encoding="utf-8") as fh:
                        mode = fh.read().strip()
                except OSError:
                    pass
            return {"ok": code == 0, "auto": mode == "auto"}
        finally:
            if res_path:
                try:
                    os.remove(res_path)
                except OSError:
                    pass
            self._hook("show")
            self.calibrating = False

    def start(self) -> dict:
        import launcher
        cfg = config.load()
        with self.lock:
            if self.proc is not None and self.proc.poll() is None:
                return {"ok": True}
            match = fairplay.check_online_match(board=cfg.get("board"))
            if match is not None:
                fairplay.record_block(match)
                self.last_block = {"site": match.site, "source": match.source, "ts": time.time()}
                return {
                    "ok": False,
                    "blocked": True,
                    "site": match.site,
                    "ts": self.last_block["ts"],
                    "error": i18n.t("fp.warning_body", site=match.site),
                }
            self.last_block = None
            fairplay.clear_block()
            try:
                os.remove(config.STOP_FLAG)
            except OSError:
                pass
            self.proc = launcher.spawn("overlay", CT_FROM_APP=1)
        return {"ok": True}

    def stop(self) -> dict:
        p = self.proc
        if p is None or p.poll() is not None:
            return {"ok": True}
        with open(config.STOP_FLAG, "w") as fh:     # sanft beenden -> laufende Partie wird gespeichert
            fh.write("stop")
        try:
            p.wait(timeout=5)
        except Exception:
            p.terminate()
        return {"ok": True}


# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    store: Store
    analyzer: Analyzer
    live: LiveEval
    control: LiveControl
    progress: courses.ProgressStore
    sync: AccountSync
    cfg: dict

    def log_message(self, *a):  # ruhig
        pass

    def _json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _config(self) -> dict:
        # Sprache kann auch im Overlay-Einstellungsfenster geaendert worden sein
        stored = config.load().get("language", "auto")
        if stored != self.cfg.get("language"):
            self.cfg["language"] = stored
            i18n.set_language(stored)
        return {"engine_ok": os.path.exists(self.cfg["stockfish_path"]),
                "language": i18n.current(), "language_setting": self.cfg.get("language", "auto")}

    def _err(self, msg, status=400):
        self._json({"error": msg}, status)

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n > 5_000_000:
            raise ValueError(i18n.t("err.too_big"))
        return json.loads(self.rfile.read(n) or b"{}")

    def _parts(self):
        return [p for p in urlparse(self.path).path.split("/") if p]

    def _accounts_payload(self) -> dict:
        return {
            "lichess_user": self.cfg.get("lichess_user", ""),
            "chesscom_user": self.cfg.get("chesscom_user", ""),
            "sync_limit": int(self.cfg.get("sync_limit", 50)),
            "auto_analyze": bool(self.cfg.get("auto_analyze", True)),
            "sync": self.sync.status(),
        }

    def do_GET(self):
        p = self._parts()
        try:
            if p[:2] == ["api", "games"] and len(p) == 2:
                self.analyzer.enqueue_unanalyzed()
                items = self.store.list()
                for item in items:
                    st = self.analyzer.get(item["id"])
                    if st["state"] in ("queued", "running", "error"):
                        item["status"] = st
                return self._json(items)
            if p[:2] == ["api", "games"] and len(p) == 3:
                if not self.store.exists(p[2]):
                    return self._err(i18n.t("err.not_found"), 404)
                d = self.store.get(p[2])
                if d["analysis"] is None and self.cfg.get("auto_analyze", True) and self.analyzer._engine_ready():
                    self.analyzer.submit(p[2], "normal", priority=True)
                d["status"] = self.analyzer.get(p[2])
                return self._json(d)
            if p[:2] == ["api", "games"] and len(p) == 4 and p[3] == "status":
                return self._json(self.analyzer.get(p[2]))
            if p == ["api", "config"]:
                return self._json(self._config())
            if p == ["api", "accounts"]:
                return self._json(self._accounts_payload())
            if p == ["api", "courses"]:
                return self._json({"courses": courses.load(), "completed": self.progress.get()})
            if p == ["api", "live"]:
                return self._json(self.control.status())
            return self._static()
        except Exception as ex:
            traceback.print_exc()
            return self._err(str(ex), 500)

    def do_POST(self):
        p = self._parts()
        try:
            body = self._body()
            if p == ["api", "games", "import"]:
                try:
                    gid = self.store.import_pgn(body.get("pgn", ""))
                    if self.cfg.get("auto_analyze", True) and self.analyzer._engine_ready():
                        self.analyzer.submit(gid, "normal", priority=True)
                    return self._json({"id": gid})
                except ValueError as ex:
                    return self._err(str(ex))
            if p[:2] == ["api", "games"] and len(p) == 4 and p[3] == "analyze":
                if not self.store.exists(p[2]):
                    return self._err(i18n.t("err.not_found"), 404)
                preset = body.get("preset", "normal")
                if preset not in analysis.PRESETS:
                    return self._err(i18n.t("err.bad_preset"))
                self.analyzer.submit(p[2], preset, priority=True)
                return self._json(self.analyzer.get(p[2]))
            if p == ["api", "accounts"]:
                try:
                    li = accounts.clean_username(body.get("lichess_user", self.cfg.get("lichess_user", "")))
                    cc = accounts.clean_username(body.get("chesscom_user", self.cfg.get("chesscom_user", "")))
                except ValueError as ex:
                    return self._err(str(ex))
                try:
                    limit = max(5, min(200, int(body.get("sync_limit", self.cfg.get("sync_limit", 50)))))
                except (TypeError, ValueError):
                    limit = 50
                auto_an = bool(body.get("auto_analyze", self.cfg.get("auto_analyze", True)))
                stored = config.load()
                stored["lichess_user"] = li
                stored["chesscom_user"] = cc
                stored["sync_limit"] = limit
                stored["auto_analyze"] = auto_an
                config.save(stored)
                self.cfg["lichess_user"] = li
                self.cfg["chesscom_user"] = cc
                self.cfg["sync_limit"] = limit
                self.cfg["auto_analyze"] = auto_an
                if auto_an:
                    self.analyzer.enqueue_unanalyzed()
                if body.get("sync", True) and (li or cc):
                    self.sync.trigger()
                return self._json(self._accounts_payload())
            if p == ["api", "accounts", "sync"]:
                return self._json(self.sync.trigger())
            if p == ["api", "config"]:
                lang = body.get("language", "auto")
                if lang != "auto" and lang not in i18n.CODES:
                    return self._err("language")
                stored = config.load()          # frisch laden: das Overlay speichert eigene Einstellungen
                stored["language"] = lang
                config.save(stored)
                self.cfg["language"] = lang
                i18n.set_language(lang)
                return self._json(self._config())
            if p == ["api", "hotkeys"]:
                stored = config.load()
                if body.get("reset"):
                    stored["hotkeys"] = dict(hotkeys.DEFAULTS)
                else:
                    raw = body.get("hotkeys")
                    if not isinstance(raw, dict):
                        return self._err("hotkeys")
                    for k, v in raw.items():
                        if k not in hotkeys.ACTIONS or hotkeys.normalize(v) is None:
                            return self._err(f"hotkey:{k}")
                    merged = dict(stored.get("hotkeys") or hotkeys.DEFAULTS)
                    merged.update(raw)
                    stored["hotkeys"] = hotkeys.normalize_map(merged)
                config.save(stored)
                self.cfg["hotkeys"] = stored["hotkeys"]
                return self._json({"hotkeys": stored["hotkeys"]})
            if p == ["api", "courses", "progress"]:
                try:
                    if body.get("reset"):
                        cid = body.get("course_id")
                        return self._json({"completed": self.progress.reset(cid if isinstance(cid, str) else None)})
                    lid = body.get("lesson_id")
                    if not isinstance(lid, str):
                        return self._err(i18n.t("err.not_found"))
                    return self._json({"completed": self.progress.mark(lid, bool(body.get("completed", True)))})
                except ValueError as ex:
                    return self._err(str(ex))
            if p == ["api", "live", "calibrate"]:
                return self._json(self.control.calibrate())
            if p == ["api", "live", "start"]:
                return self._json(self.control.start())
            if p == ["api", "live", "stop"]:
                return self._json(self.control.stop())
            if p == ["api", "open-games-folder"]:
                import launcher
                launcher.open_folder(config.GAMES_DIR)
                return self._json({"ok": True})
            if p == ["api", "eval"]:
                try:
                    chess.Board(body["fen"])
                except Exception:
                    return self._err(i18n.t("err.bad_fen"))
                return self._json(self.live.eval(body["fen"], int(body.get("multipv", 3))))
            return self._err(i18n.t("err.not_found"), 404)
        except Exception as ex:
            traceback.print_exc()
            return self._err(str(ex), 500)

    def do_DELETE(self):
        p = self._parts()
        if p[:2] == ["api", "games"] and len(p) == 3 and self.store.exists(p[2]):
            self.analyzer.cancel(p[2])
            self.store.delete(p[2])
            return self._json({"ok": True})
        return self._err(i18n.t("err.not_found"), 404)

    def _static(self):
        rel = urlparse(self.path).path.lstrip("/") or "index.html"
        path = os.path.normpath(os.path.join(WEB_DIR, rel))
        if not path.startswith(os.path.normpath(WEB_DIR)) or not os.path.isfile(path):
            path = os.path.join(WEB_DIR, "index.html")       # SPA-Fallback
        if not os.path.isfile(path):
            return self._err(i18n.t("err.no_frontend"), 500)
        with open(path, "rb") as fh:
            data = fh.read()
        self.send_response(200)
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if path.endswith(".js"):
            ctype = "text/javascript"
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def make_server(cfg: dict, port: int = 0, start_background: bool = True) -> ThreadingHTTPServer:
    store = Store(config.GAMES_DIR)
    analyzer = Analyzer(store, cfg)
    sync = AccountSync(store, analyzer, cfg)
    Handler.store = store
    Handler.analyzer = analyzer
    Handler.live = LiveEval(cfg["stockfish_path"])
    Handler.control = LiveControl()
    Handler.progress = courses.ProgressStore(config.COURSES_PROGRESS_PATH)
    Handler.sync = sync
    Handler.cfg = cfg
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    srv.daemon_threads = True
    if start_background:
        def _bg_loop():
            time.sleep(0.4)
            analyzer.enqueue_unanalyzed()
            if cfg.get("lichess_user") or cfg.get("chesscom_user"):
                sync.trigger()
            while True:
                time.sleep(600)
                if cfg.get("lichess_user") or cfg.get("chesscom_user"):
                    sync.trigger()
                analyzer.enqueue_unanalyzed()
        threading.Thread(target=_bg_loop, daemon=True).start()
    return srv
