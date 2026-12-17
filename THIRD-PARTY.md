# Third-party software and data

Chess Trainer is licensed under the GNU GPL v3.0 or later (see [LICENSE](LICENSE)). It includes or uses the
following components. Their licenses apply to the respective parts.

## Bundled in releases (Windows, macOS, Linux)

| Component | Use | License | Source |
|---|---|---|---|
| [Stockfish](https://stockfishchess.org) | Chess engine (downloaded at build time, bundled unmodified) | GPL-3.0 | https://github.com/official-stockfish/Stockfish |
| [python-chess](https://github.com/niklasf/python-chess) | Rules, PGN, UCI communication | GPL-3.0-or-later | https://github.com/niklasf/python-chess |
| [chessground](https://github.com/lichess-org/chessground) | Interactive board in the review UI | GPL-3.0-or-later | https://github.com/lichess-org/chessground |
| cburnett piece set (via chessground) | Piece images in the review UI | GPL-2.0-or-later / BSD / GFDL (triple-licensed by Colin M.L. Burnett) | https://commons.wikimedia.org/wiki/Category:SVG_chess_pieces |
| [chess.js](https://github.com/jhlywa/chess.js) | Move validation in the UI | BSD-2-Clause | https://github.com/jhlywa/chess.js |
| [React](https://react.dev) | UI framework | MIT | https://github.com/facebook/react |
| [NumPy](https://numpy.org) | Image processing | BSD-3-Clause | https://github.com/numpy/numpy |
| [Pillow](https://python-pillow.org) | Image processing | MIT-CMU (HPND) | https://github.com/python-pillow/Pillow |
| [python-mss](https://github.com/BoboTiG/python-mss) | Screen capture | MIT | https://github.com/BoboTiG/python-mss |
| [pynput](https://github.com/moses-palmer/pynput) | Global hotkeys | LGPL-3.0 | https://github.com/moses-palmer/pynput |
| [pywebview](https://pywebview.flowrl.com) | Native app window (WebView2) | BSD-3-Clause | https://github.com/r0x0r/pywebview |
| [Python](https://www.python.org) incl. Tcl/Tk | Runtime, overlay windows | PSF License, Tcl/Tk license (BSD-style) | https://www.python.org |

## Data

| Data | License | Source |
|---|---|---|
| Opening names and positions (`data/openings.json.gz`) | CC0-1.0 (public domain) | https://github.com/lichess-org/chess-openings |
| Example game (Morphy – Duke Karl / Count Isouard, Paris 1858) | Public domain (historical game) | – |

## Build tools (not distributed)

PyInstaller (GPL-2.0 with bootloader exception), Vite, TypeScript.

## Formulas

The accuracy and winning-chance formulas follow the ones published by lichess
(https://lichess.org/page/accuracy). The move-classification thresholds follow the table chess.com
published for its categories. Chess Trainer is not affiliated with lichess or chess.com.
