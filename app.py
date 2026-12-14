"""Chess Trainer – gemeinsamer Einstiegspunkt (auch fuer die exe).

  ChessTrainer.exe               Analyse-App (Bibliothek, Review, Live-Trainer starten)
  ChessTrainer.exe --overlay     nur das Overlay
  ChessTrainer.exe --calibrate   nur die Kalibrierung
  ChessTrainer.exe --browser     Analyse im Browser statt im eigenen Fenster
"""
import argparse
import sys

import config


def _setup_logging():
    # Ohne Konsole (exe) landen Ausgaben und Fehler in %APPDATA%\ChessTrainer\log.txt
    if config.FROZEN or sys.stdout is None:
        try:
            log = open(config.LOG_PATH, "a", encoding="utf-8", buffering=1)
            sys.stdout = sys.stderr = log
        except OSError:
            pass


def selftest() -> int:
    """Prueft, ob alle Teile in der exe vorhanden sind und Stockfish rechnet."""
    import os
    out = open(os.path.join(config.USER_DIR, "selftest.txt"), "w", encoding="utf-8")

    def log(msg):
        print(msg, file=out, flush=True)
    try:
        import numpy, PIL, chess, mss, tkinter  # noqa: F401
        import vision, tracker, engine, hints, hotkeys, overlay, settings, calibrate, recorder, players, server, analysis, courses, accounts  # noqa: F401
        log("Module: ok")
        assert os.path.isfile(os.path.join(config.WEB_DIR, "index.html")), "web/dist fehlt"
        assert len(analysis.openings()) > 1000, "Eröffnungsdatenbank fehlt"
        assert len(courses.load()) >= 10, "Kursdatenbank fehlt"
        assert hotkeys.normalize_map({"reveal": "Alt+H"})["reveal"] == "<alt>+h", "Hotkeys fehlerhaft"
        assert accounts.clean_username(" @MagnusCarlsen ") == "MagnusCarlsen", "Accounts fehlerhaft"
        import i18n
        for code in i18n.CODES:
            assert i18n._load_file(code), f"Sprachdatei fehlt: {code}"
            assert i18n.table(code).get("set.title"), f"Sprachdatei unvollständig: {code}"
        log("Daten: ok")
        log(f"Sprachen: {len(i18n.CODES)} ({i18n.current()} aktiv)")
        cfg = config.load()
        log(f"Stockfish: {cfg['stockfish_path']}")
        r = analysis.analyse_game("1. e4 e5 2. Nf3 Nc6 3. Bb5 a6", cfg["stockfish_path"], "fast")
        assert len(r["moves"]) == 6 and r["opening"], "Analyse unvollständig"
        log(f"Analyse: ok ({r['opening']['name']})")
        try:
            import webview  # noqa: F401
            log("pywebview: ok")
        except Exception as ex:
            log(f"pywebview: fehlt ({ex}) -> Browser-Fallback")
        log("SELFTEST OK")
        return 0
    except Exception as ex:
        import traceback
        log("SELFTEST FEHLER: " + repr(ex))
        log(traceback.format_exc())
        return 1


def main():
    ap = argparse.ArgumentParser(prog="ChessTrainer")
    ap.add_argument("--overlay", action="store_true")
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--manual", action="store_true", help="Brett manuell markieren (Auto-Erkennung ueberspringen)")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--selftest", action="store_true", help="prüft die exe (für den Build)")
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
        analyzer.main(browser=args.browser, port=args.port)


if __name__ == "__main__":
    main()
