"""Local HTTP backend for the review, courses, and live-trainer control UI (default 127.0.0.1).

API:
  GET    /api/health                Service readiness & version check
  GET    /api/games                 List all saved games
  GET    /api/games/<id>            PGN + analysis (if available)
  POST   /api/games/import          {"pgn": "..."}  -> {"id": ...}
  DELETE /api/games/<id>
  POST   /api/games/<id>/analyze    {"preset": "fast|normal|deep"}
  GET    /api/games/<id>/status     Analysis progress
  POST   /api/eval                  {"fen": "...", "multipv": 3}  Live position evaluation
  GET    /api/courses               Interactive courses + progress
  POST   /api/courses/progress      {"lesson_id": "...", "completed": true} / {"reset": true}
  GET    /api/accounts              Lichess/Chess.com account settings + sync status
  POST   /api/accounts              {"lichess_user": "...", "chesscom_user": "...", "sync_limit": 50, "auto_analyze": true}
  POST   /api/accounts/sync         Trigger manual sync
  POST   /api/hotkeys               {"hotkeys": {...}} / {"reset": true}
  GET    /api/config                Frontend settings
  POST   /api/config                {"language": "..."}
"""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
import subprocess
import tempfile
import threading
import time
from typing import Any
from urllib.parse import urlparse

import config
import courses
import fairplay
import hotkeys
import i18n
import logutil
from services import ID_RE, AccountSync, Analyzer, LiveEval, Store  # noqa: F401 - re-exported
import validation
from validation import ValidationError

logger = logutil.get_logger(__name__)
WEB_DIR = config.WEB_DIR


class LiveControl:
    """Starts and stops the live overlay and calibration subprocesses."""

    def __init__(self) -> None:
        self.proc: subprocess.Popen[bytes] | None = None
        self.calibrating = False
        self.hooks: dict[str, Any] = {}     # {"hide": fn, "show": fn} from pywebview window
        self.lock = threading.Lock()
        self.last_block: dict[str, Any] | None = None

    def _hook(self, name: str) -> None:
        fn = self.hooks.get(name)
        if fn:
            try:
                fn()
            except Exception:
                logger.warning("Window hook '%s' failed", name, exc_info=True)

    def status(self) -> dict[str, Any]:
        cfg = config.load()
        running = self.proc is not None and self.proc.poll() is None
        disk_block = fairplay.read_block()
        if disk_block is not None and (
            self.last_block is None or float(disk_block.get("ts", 0)) >= float(self.last_block.get("ts", 0))
        ):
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

    def calibrate(self) -> dict[str, Any]:
        import launcher
        with self.lock:
            if self.calibrating:
                return {"ok": False, "error": i18n.t("err.cal_running")}
            self.calibrating = True
        was_running = self.proc is not None and self.proc.poll() is None
        res_path: str | None = None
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

    def start(self) -> dict[str, Any]:
        import launcher
        cfg = config.load()
        with self.lock:
            if self.proc is not None and self.proc.poll() is None:
                return {"ok": True}
            match = fairplay.check_online_match(board=cfg.get("board"))
            if match is not None:
                logger.warning("Blocked overlay start due to active online match (%s)", match.site)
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

    def stop(self) -> dict[str, Any]:
        p = self.proc
        if p is None or p.poll() is not None:
            return {"ok": True}
        with open(config.STOP_FLAG, "w", encoding="utf-8") as fh:
            fh.write("stop")
        try:
            p.wait(timeout=5)
        except Exception:
            p.terminate()
        return {"ok": True}


class Handler(BaseHTTPRequestHandler):
    store: Store
    analyzer: Analyzer
    live: LiveEval
    control: LiveControl
    progress: courses.ProgressStore
    sync: AccountSync
    cfg: dict[str, Any]

    def log_message(self, fmt: str, *args: Any) -> None:
        logger.debug("HTTP %s - " + fmt, self.address_string(), *args)

    def _json(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _health(self) -> dict[str, Any]:
        cfg = config.load()
        return {
            "status": "ok",
            "version": config.VERSION,
            "engine_ok": os.path.exists(cfg["stockfish_path"]),
            "calibrated": bool(cfg.get("board")) and os.path.exists(config.TEMPLATES_PATH),
        }

    def _config(self) -> dict[str, Any]:
        stored = config.load().get("language", "auto")
        if stored != self.cfg.get("language"):
            self.cfg["language"] = stored
            i18n.set_language(stored)
        return {
            "engine_ok": os.path.exists(self.cfg["stockfish_path"]),
            "language": i18n.current(),
            "language_setting": self.cfg.get("language", "auto"),
        }

    def _err(self, msg: str, status: int = 400) -> None:
        self._json({"error": msg}, status)

    def _body(self) -> dict[str, Any]:
        n = validation.parse_content_length(self.headers.get("Content-Length"))
        raw = self.rfile.read(n) if n > 0 else b""
        return validation.parse_json_object(raw)

    def _parts(self) -> list[str]:
        return [p for p in urlparse(self.path).path.split("/") if p]

    def _accounts_payload(self) -> dict[str, Any]:
        return {
            "lichess_user": self.cfg.get("lichess_user", ""),
            "chesscom_user": self.cfg.get("chesscom_user", ""),
            "sync_limit": int(self.cfg.get("sync_limit", 50)),
            "auto_analyze": bool(self.cfg.get("auto_analyze", True)),
            "sync": self.sync.status(),
        }

    def do_GET(self) -> None:
        p = self._parts()
        try:
            if p == ["api", "health"]:
                return self._json(self._health())
            if p == ["api", "games"]:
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
            if p and p[0] == "api":
                return self._err(i18n.t("err.not_found"), 404)
            return self._static()
        except Exception as ex:
            logger.exception("Unhandled error in GET %s", self.path)
            return self._err(str(ex), 500)

    def do_POST(self) -> None:
        p = self._parts()
        try:
            body = self._body()
            if p == ["api", "games", "import"]:
                req_imp = validation.validate_import_request(body)
                gid = self.store.import_pgn(req_imp.pgn)
                if self.cfg.get("auto_analyze", True) and self.analyzer._engine_ready():
                    self.analyzer.submit(gid, "normal", priority=True)
                return self._json({"id": gid})
            if p[:2] == ["api", "games"] and len(p) == 4 and p[3] == "analyze":
                if not self.store.exists(p[2]):
                    return self._err(i18n.t("err.not_found"), 404)
                req_ana = validation.validate_analyze_request(body)
                self.analyzer.submit(p[2], req_ana.preset, priority=True)
                return self._json(self.analyzer.get(p[2]))
            if p == ["api", "accounts"]:
                req_acc = validation.validate_accounts_request(body, self.cfg)
                stored = config.load()
                stored["lichess_user"] = req_acc.lichess_user
                stored["chesscom_user"] = req_acc.chesscom_user
                stored["sync_limit"] = req_acc.sync_limit
                stored["auto_analyze"] = req_acc.auto_analyze
                config.save(stored)
                self.cfg["lichess_user"] = req_acc.lichess_user
                self.cfg["chesscom_user"] = req_acc.chesscom_user
                self.cfg["sync_limit"] = req_acc.sync_limit
                self.cfg["auto_analyze"] = req_acc.auto_analyze
                if req_acc.auto_analyze:
                    self.analyzer.enqueue_unanalyzed()
                if req_acc.sync and (req_acc.lichess_user or req_acc.chesscom_user):
                    self.sync.trigger()
                return self._json(self._accounts_payload())
            if p == ["api", "accounts", "sync"]:
                return self._json(self.sync.trigger())
            if p == ["api", "config"]:
                req_cfg = validation.validate_config_request(body)
                stored = config.load()
                stored["language"] = req_cfg.language
                config.save(stored)
                self.cfg["language"] = req_cfg.language
                i18n.set_language(req_cfg.language)
                return self._json(self._config())
            if p == ["api", "hotkeys"]:
                req_hk = validation.validate_hotkeys_request(body)
                stored = config.load()
                if req_hk.reset:
                    stored["hotkeys"] = dict(hotkeys.DEFAULTS)
                else:
                    merged = dict(stored.get("hotkeys") or hotkeys.DEFAULTS)
                    merged.update(req_hk.hotkeys or {})
                    stored["hotkeys"] = hotkeys.normalize_map(merged)
                config.save(stored)
                self.cfg["hotkeys"] = stored["hotkeys"]
                return self._json({"hotkeys": stored["hotkeys"]})
            if p == ["api", "courses", "progress"]:
                req_cp = validation.validate_course_progress_request(body)
                if req_cp.reset:
                    return self._json({"completed": self.progress.reset(req_cp.course_id)})
                assert req_cp.lesson_id is not None
                return self._json({"completed": self.progress.mark(req_cp.lesson_id, req_cp.completed)})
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
                req_ev = validation.validate_eval_request(body)
                return self._json(self.live.eval(req_ev.fen, req_ev.multipv))
            return self._err(i18n.t("err.not_found"), 404)
        except (ValidationError, ValueError) as ex:
            return self._err(str(ex), 400)
        except Exception as ex:
            logger.exception("Unhandled error in POST %s", self.path)
            return self._err(str(ex), 500)

    def do_DELETE(self) -> None:
        p = self._parts()
        if p[:2] == ["api", "games"] and len(p) == 3 and self.store.exists(p[2]):
            self.analyzer.cancel(p[2])
            self.store.delete(p[2])
            return self._json({"ok": True})
        return self._err(i18n.t("err.not_found"), 404)

    @staticmethod
    def _resolve_static_path(raw_url: str, web_dir: str) -> str:
        base = os.path.abspath(web_dir)
        rel = urlparse(raw_url).path.lstrip("/") or "index.html"
        candidate = os.path.abspath(os.path.normpath(os.path.join(base, rel)))
        try:
            within = os.path.commonpath([base, candidate]) == base
        except ValueError:
            within = False
        if not within or not os.path.isfile(candidate):
            return os.path.join(base, "index.html")
        return candidate

    def _static(self) -> None:
        path = self._resolve_static_path(self.path, WEB_DIR)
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


def make_server(
    cfg: dict[str, Any],
    port: int = 0,
    start_background: bool = True,
    host: str = "127.0.0.1",
) -> ThreadingHTTPServer:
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
    srv = ThreadingHTTPServer((host, port), Handler)
    srv.daemon_threads = True
    if start_background:
        def _bg_loop() -> None:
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
