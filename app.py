"""Chess Trainer – shared entry point (also used by the packaged executable).

  ChessTrainer.exe               Analysis app (library, review, courses, live trainer)
  ChessTrainer.exe --overlay     Overlay only
  ChessTrainer.exe --calibrate   Board calibration only
  ChessTrainer.exe --browser     Open analysis UI in the browser instead of a native window
"""
import argparse
import sys

import config
import logutil


def _setup_logging() -> None:
    logutil.setup_logging()
    # Without a console (packaged app), redirect stdout/stderr to the user log file
    if config.FROZEN or sys.stdout is None:
        try:
            log = open(config.LOG_PATH, "a", encoding="utf-8", buffering=1)  # noqa: SIM115
            sys.stdout = sys.stderr = log
        except OSError:
            pass


def selftest() -> int:
    """Checks that all bundled modules, data, and Stockfish work."""
    import importlib
    import os
    with open(os.path.join(config.USER_DIR, "selftest.txt"), "w", encoding="utf-8") as out:
        def log(msg: str) -> None:
            print(msg, file=out, flush=True)

        try:
            for mod_name in (
                "numpy", "PIL", "chess", "mss", "tkinter",
                "vision", "board_detect", "tracker", "engine", "hints", "hotkeys",
                "overlay", "settings", "calibrate", "recorder", "players",
                "services", "validation", "server", "analysis", "courses",
                "accounts", "fairplay", "fairplay_ui", "logutil",
            ):
                importlib.import_module(mod_name)
            import accounts
            import analysis
            import courses
            import fairplay
            import hotkeys
            log("Modules: ok")
            assert os.path.isfile(os.path.join(config.WEB_DIR, "index.html")), "web/dist missing"
            assert len(analysis.openings()) > 1000, "Openings database missing"
            assert len(courses.load()) >= 10, "Courses database missing"
            assert hotkeys.normalize_map({"reveal": "Alt+H"})["reveal"] == "<alt>+h", "Hotkeys check failed"
            assert accounts.clean_username(" @MagnusCarlsen ") == "MagnusCarlsen", "Accounts check failed"
            assert fairplay.classify_window("Blitz Chess • lichess.org") is not None, "Fairplay check failed"
            assert fairplay.classify_window("Play Chess Against the Computer - Chess.com") is None, "Fairplay check failed"
            import i18n
            for code in i18n.CODES:
                assert i18n._load_file(code), f"Locale file missing: {code}"
                assert i18n.table(code).get("set.title"), f"Locale file incomplete: {code}"
            log("Data: ok")
            log(f"Languages: {len(i18n.CODES)} ({i18n.current()} active)")
            cfg = config.load()
            log(f"Stockfish: {cfg['stockfish_path']}")
            r = analysis.analyse_game("1. e4 e5 2. Nf3 Nc6 3. Bb5 a6", cfg["stockfish_path"], "fast")
            assert len(r["moves"]) == 6 and r["opening"], "Analysis incomplete"
            log(f"Analysis: ok ({r['opening']['name']})")
            try:
                import webview  # noqa: F401
                log("pywebview: ok")
            except Exception as ex:
                log(f"pywebview: unavailable ({ex}) -> browser fallback")
            log("SELFTEST OK")
            return 0
        except Exception as ex:
            import traceback
            log("SELFTEST ERROR: " + repr(ex))
            log(traceback.format_exc())
            return 1


def main():
    ap = argparse.ArgumentParser(prog="ChessTrainer")
    ap.add_argument("--overlay", action="store_true", help="Run the live overlay only")
    ap.add_argument("--calibrate", action="store_true", help="Run board calibration only")
    ap.add_argument("--manual", action="store_true", help="Mark the board manually (skip auto-detection)")
    ap.add_argument("--browser", action="store_true", help="Open the UI in the default browser")
    ap.add_argument("--no-open", action="store_true", help="Run headless server without opening a browser")
    ap.add_argument("--host", default=None, help="Bind address (default: 127.0.0.1)")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--selftest", action="store_true", help="Verify packaged build and Stockfish")
    args, _ = ap.parse_known_args()
    if args.selftest:
        sys.exit(selftest())
    _setup_logging()

    if args.overlay:
        import main as overlay_main
        overlay_main.run_overlay()
    elif args.calibrate:
        import winutil
        winutil.make_dpi_aware()
        import calibrate
        sys.exit(0 if calibrate.run(config.load(), auto=not args.manual) else 1)
    else:
        import analyzer
        analyzer.main(
            browser=args.browser or args.no_open,
            port=args.port,
            host=args.host,
            open_browser=not args.no_open,
        )


if __name__ == "__main__":
    main()
