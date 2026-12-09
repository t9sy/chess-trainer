"""Analyse-Oberflaeche starten: gespeicherte Partien ansehen und auswerten.

  python analyzer.py            eigenes Fenster (WebView2), sonst Browser
  python analyzer.py --browser  immer im Browser oeffnen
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
    # Beispielpartie beim ersten Start
    example = os.path.join(config.DATA_DIR, "beispiel_opernpartie.pgn")
    os.makedirs(config.GAMES_DIR, exist_ok=True)
    if os.path.exists(example) and not any(f.endswith(".pgn") for f in os.listdir(config.GAMES_DIR)):
        shutil.copy(example, os.path.join(config.GAMES_DIR, "beispiel_opernpartie.pgn"))

    srv = server.make_server(cfg, port)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"Analyse läuft auf {url}")

    if not browser:
        try:
            import webview  # pywebview -> unter Windows Edge WebView2
            win = webview.create_window("Chess Trainer", url, width=1400, height=900, min_size=(1000, 680),
                                        background_color="#161512")
            # Beim Kalibrieren muss das Brett sichtbar sein -> App-Fenster kurz minimieren
            server.Handler.control.hooks = {"hide": win.minimize, "show": win.restore}
            webview.start()
            return
        except Exception as ex:
            print(f"Eigenes Fenster nicht verfügbar ({ex}), öffne Browser …")
    webbrowser.open(url)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", action="store_true", help="im Standardbrowser öffnen")
    ap.add_argument("--port", type=int, default=0)
    args = ap.parse_args()
    main(args.browser, args.port)
