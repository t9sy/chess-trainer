"""Launch the analysis UI: view and review saved games.

  python analyzer.py            Native window (pywebview), otherwise default browser
  python analyzer.py --browser  Always open in the default browser
"""
import argparse
import os
import shutil
import sys
import threading
import time
import webbrowser

import config
import server


def main(browser: bool = False, port: int = 0):
    cfg = config.load()
    # Copy sample game on first launch
    example = os.path.join(config.DATA_DIR, "beispiel_opernpartie.pgn")
    os.makedirs(config.GAMES_DIR, exist_ok=True)
    if os.path.exists(example) and not any(f.endswith(".pgn") for f in os.listdir(config.GAMES_DIR)):
        shutil.copy(example, os.path.join(config.GAMES_DIR, "beispiel_opernpartie.pgn"))

    srv = server.make_server(cfg, port)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"Analysis UI running at {url}")

    if not browser:
        try:
            import webview  # pywebview -> Edge WebView2 on Windows
            win = webview.create_window("Chess Trainer", url, width=1400, height=900, min_size=(1000, 680),
                                        background_color="#161512")
            # Minimize the app window briefly during calibration so the board is visible
            server.Handler.control.hooks = {"hide": win.minimize, "show": win.restore}
            webview.start()
            return
        except Exception as ex:
            print(f"Native window unavailable ({ex}), opening browser ...")
    webbrowser.open(url)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", action="store_true", help="Open in the default browser")
    ap.add_argument("--port", type=int, default=0)
    args = ap.parse_args()
    main(args.browser, args.port)
