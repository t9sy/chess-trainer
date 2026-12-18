"""Launch the analysis UI: view and review saved games.

  python analyzer.py            Native window (pywebview), otherwise default browser
  python analyzer.py --browser  Always open in the default browser
"""
import argparse
import os
import shutil
import threading
import time
import webbrowser

import config
import logutil
import server

logger = logutil.get_logger(__name__)


def main(browser: bool = False, port: int = 0, host: str | None = None, open_browser: bool = True) -> None:
    cfg = config.load()
    bind_host = host or os.environ.get("CHESS_TRAINER_HOST") or "127.0.0.1"
    if port == 0 and os.environ.get("CHESS_TRAINER_PORT"):
        try:
            port = int(os.environ["CHESS_TRAINER_PORT"])
        except ValueError:
            port = 0
    # Copy sample game on first launch
    example = os.path.join(config.DATA_DIR, "beispiel_opernpartie.pgn")
    os.makedirs(config.GAMES_DIR, exist_ok=True)
    if os.path.exists(example) and not any(f.endswith(".pgn") for f in os.listdir(config.GAMES_DIR)):
        shutil.copy(example, os.path.join(config.GAMES_DIR, "beispiel_opernpartie.pgn"))

    srv = server.make_server(cfg, port, host=bind_host)
    display_host = "127.0.0.1" if bind_host == "0.0.0.0" else bind_host
    url = f"http://{display_host}:{srv.server_address[1]}/"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    logger.info("Analysis UI running at %s (bound to %s)", url, bind_host)

    if not browser:
        try:
            import webview  # pywebview -> Edge WebView2 on Windows
            win = webview.create_window("Chess Trainer", url, width=1400, height=900, min_size=(1000, 680),
                                        background_color="#161512")
            if win is not None:
                # Minimize the app window briefly during calibration so the board is visible
                server.Handler.control.hooks = {"hide": win.minimize, "show": win.restore}
            webview.start()
            return
        except Exception as ex:
            logger.info("Native window unavailable (%s), falling back to browser", ex)
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            logger.debug("Could not launch system browser", exc_info=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", action="store_true", help="Open in the default browser")
    ap.add_argument("--no-open", action="store_true", help="Run headless server without opening a browser")
    ap.add_argument("--host", default=None, help="Bind address (default: 127.0.0.1)")
    ap.add_argument("--port", type=int, default=0)
    args = ap.parse_args()
    main(args.browser or args.no_open, args.port, host=args.host, open_browser=not args.no_open)
