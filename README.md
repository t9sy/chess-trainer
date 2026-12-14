# ♞ Chess Trainer

**Stockfish overlay and free game review for Windows – a learning tool.**

[![CI](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](LICENSE)

Chess Trainer scans a chess board on your screen (chess.com, lichess, any site or app), recognizes the
position and shows Stockfish's suggestions as arrows right on top of the board. Every game it follows is
saved automatically, and you can review it afterwards with a chess.com-style analysis – brilliant moves,
blunders, accuracy, a coach that explains your mistakes and drills built from them. Everything runs locally
and is free.

**Deutsch:** [README.de.md](README.de.md)

![Game review](docs/screenshots/review.png)

> [!IMPORTANT]
> **Fair play.** This is a training tool. Use it for analysis, games against bots and private games with
> friends who know about it. Using it in rated games against real people is cheating – chess.com and lichess
> detect engine assistance and ban for it. Chess Trainer is not affiliated with chess.com or lichess.

## Features

**Live trainer (overlay)**
- Recognizes the board from the screen – no browser extension, works with most 2D board themes
- Arrows for the best move(s), evaluation and engine lines in a small movable panel
- **Training mode:** nothing is shown while you think; after your move it is rated
  (best / good / inaccuracy / mistake / blunder) and the better move appears
- Adjustable playing strength (Elo 1320–3190 or skill 0–20) for the suggestions; the evaluation always
  uses full strength
- Hint only on key press, or with a delay so you think first
- Games are saved automatically as PGN

**Game review**
- Move classification: Brilliant !!, Great !, Best, Excellent, Good, Book, Inaccuracy ?!, Mistake ?,
  Miss, Blunder ??
- Accuracy per player and per phase (opening / middlegame / endgame), evaluation bar and graph
- Coach comments ("mate in 3 with …", "your opponent had just blundered – … would have punished it")
- **Explore:** move pieces freely, Stockfish evaluates live
- **Practice mistakes:** the positions before your mistakes become puzzles
- Import PGNs from chess.com or lichess, or connect your public **Lichess** / **Chess.com** username to pull games automatically
- **Automatic background analysis:** all synced, recorded and imported games are automatically analyzed in the background so they are ready for review right away
- Opening names from the lichess opening database

**Interactive courses**
- 12 playable courses (48 lessons): En Passant, Castling & Promotion (with promotion picker for underpromotions),
  Forks, Pins & Skewers, Discovered Attacks & Deflection, Classic Mating Patterns, and forced Mate in 1 through Mate in 9
- Animated setup moves, automatic opponent replies on multi-move puzzles, progressive hints and persistent progress

**General**
- One `ChessTrainer.exe` with Stockfish built in – nothing to install
- 10 languages: English (US/UK), Deutsch, Français, Čeština, Polski, Русский, 日本語, 中文（简体）,
  الدارجة المغربية (Moroccan Darija, right-to-left) –
  screenshots: [Darija](docs/screenshots/rtl-darija.png), [Japanese](docs/screenshots/review-japanese.png)

| Library | Summary | Overlay + settings |
|---|---|---|
| ![Library](docs/screenshots/library.png) | ![Summary](docs/screenshots/summary.png) | ![Overlay](docs/screenshots/overlay.png) |

## Quick start

1. Download **`ChessTrainer.exe`** from the [latest release](../../releases/latest).
2. Double-click it. Windows SmartScreen may warn you because the exe is not signed:
   *More info → Run anyway*. The first start takes a few seconds.
3. The app opens with your library. Open a game **in the starting position** in your browser
   (chess.com, lichess, …), then click **Calibrate board** in the *Live trainer* card.
   The app minimizes – drag a rectangle around the board and press **Enter**.
4. Click **▶ Start overlay** and play. Arrows and the info panel appear over the board.
5. Click **Stop overlay** (or press F12) when you're done. The game is saved and shows up in the library –
   click **Analyze** / **Review**.

You only need to calibrate once – again only if you change the site, board size or zoom level.

### Hotkeys (while the overlay runs)

All hotkeys can be customized or disabled in **Settings → Hotkeys** (or via **⌨ Hotkeys** in the app's *Live trainer* card before starting the overlay). Defaults:

| Default key | Action |
|---|---|
| F6 | Settings (or ⚙ in the panel) |
| F7 | Show a hint for the current position (mode "only on key press") |
| F8 | Overlay on/off |
| F9 | Switch side to move (if it was detected wrong) |
| F10 | Mark the board as flipped (black at the bottom) |
| F11 | Reset the game |
| F12 | Quit the overlay |

In the review: ← → to step through moves, Home/End, F to flip the board, Esc to leave explore/practice.

## Settings

Open with F6. Changes apply immediately; **Save** keeps them for the next start.

| Tab | Options |
|---|---|
| Engine | Playing strength (maximum / Elo limit / skill level), thinking time, max. depth, candidate moves, CPU threads, hash |
| Hints | When arrows appear (always / after my move = training mode / on F7 / never), my side, delay, show evaluation / lines / move rating |
| Appearance | Arrows, highlighted squares or both, arrow width, opacity, colors, info panel |
| Hotkeys | Click-to-record custom keys or `Ctrl`/`Alt`/`Shift` combinations for every overlay action, or disable individual hotkeys |
| General | Language, scan interval, detection threshold |

Settings, calibration, games and `log.txt` live in `%APPDATA%\ChessTrainer` and survive updates of the exe.
When running from source they're stored in the project folder instead.

## Troubleshooting

- **Pieces aren't recognized / wrong position:** recalibrate with the starting position visible. If it still
  fails, try a detection threshold between 20 and 45 (F6 → General). 3D or very unusual piece sets don't work.
- **Wrong side to move:** happens if you start mid-game. Press F9; after the next move it's correct again.
- **Arrows in the wrong place:** Windows scaling or browser zoom changed → recalibrate.
- **Overlay flickers:** Windows older than 10 version 2004 can't hide the overlay from screenshots, so it's
  hidden briefly while scanning.
- **Antivirus warning:** some scanners flag PyInstaller executables that use keyboard hotkeys. Build the exe
  yourself (below) or add an exception.
- **Something else:** check `%APPDATA%\ChessTrainer\log.txt` and run `ChessTrainer.exe --selftest`
  (result in `selftest.txt` in the same folder), then [open an issue](../../issues/new/choose).

## Build it yourself

**On GitHub (no local setup):** fork the repo, then *Actions → Build Windows exe → Run workflow*. The exe is
attached to the workflow run. Pushing a tag like `v1.0.0` also publishes it as a release.

**Locally on Windows:** install [Python 3.10+](https://www.python.org/downloads/) (tick *Add to PATH*),
then double-click **`build.bat`**. It sets up a build environment, downloads the current Stockfish, builds
`dist\ChessTrainer.exe` and runs a self-test. **Node.js is not needed** – the UI is included prebuilt in
`web/dist`. Only if you changed something in `web/src` or `locales/`, run `build.bat ui` (needs Node.js).

**Run from source:** double-click **`start.bat`** – nothing else to install except Python (no Node.js,
no manual `pip install`). On the first start it creates a virtual environment in `.venv`, installs the
packages and downloads Stockfish (1–2 minutes); afterwards it starts right away. Keep its console window
open while you use the app – errors show up there.

```
start.bat                 # the app (library + live trainer), same as the exe
start.bat --browser       # open the app in your browser instead of a window
start.bat --overlay       # only the overlay
start.bat --calibrate     # only the calibration
```

## Development

Only needed if you want to change the code. Node.js is only required for changes to the UI (`web/`).

```
pip install -r requirements-dev.txt
pytest -q tests                      # Python tests (analysis tests need Stockfish: set STOCKFISH=path)

cd web
npm ci
npm run dev                          # UI with hot reload; start the backend in a second terminal:
python ..\app.py --browser --port 8765
npm run build                        # rebuild web/dist (commit it – the exe and start.bat use it)
```

### Project layout

| Path | What it does |
|---|---|
| `app.py` | Entry point of the exe: app window, `--overlay`, `--calibrate`, `--selftest` |
| `vision.py`, `imgops.py` | Piece recognition: per-square background estimate, silhouettes, template matching |
| `tracker.py` | Explains each new position by 1–2 legal moves → side to move, castling, en passant |
| `engine.py`, `hints.py` | Stockfish (full strength + strength-limited instance), move rating |
| `overlay.py`, `settings.py`, `hotkeys.py`, `calibrate.py`, `winutil.py` | Tk overlay (click-through, excluded from screen capture), settings window, custom hotkeys, calibration |
| `main.py`, `recorder.py` | Overlay loop, automatic PGN recording |
| `analysis.py` | Game review: classification, accuracy, phases, opening names |
| `courses.py`, `data/courses.json` | Interactive playable courses and persistent lesson progress |
| `accounts.py` | Public Lichess and Chess.com account game syncing |
| `server.py`, `analyzer.py` | Local backend (127.0.0.1 only), auto-analysis queue and app window (pywebview / browser) |
| `web/` | UI: Vite + React + TypeScript, board by [chessground](https://github.com/lichess-org/chessground) |
| `locales/` | Translations, shared by overlay and UI |
| `ChessTrainer.spec`, `build.bat`, `tools/` | Packaging into one exe |

### How the overlay works

```
screenshot (mss) → 64 squares → silhouette per square → compare with templates learned at calibration
   → position → tracker (legal moves → side to move, castling, e.p.) → Stockfish (UCI)
   → arrows in a transparent, click-through window that is excluded from screenshots
```

### How moves are classified

The basis is the winning chance before and after each move (lichess formula). Thresholds: excellent < 2 %,
good < 5 %, inaccuracy < 10 %, mistake < 20 %, blunder ≥ 20 % lost. *Brilliant* = a sound piece sacrifice
that is among the best moves, *Great* = the only move that holds, *Miss* = not punishing the opponent's
blunder. Allowing mate is always a blunder. Where the evaluation jumps, Stockfish re-checks 6 plies deeper
to avoid false blunders from horizon effects. chess.com's exact rules aren't public, so single moves can be
rated differently there.

## Contributing

Bug reports, translations and pull requests are welcome – see [CONTRIBUTING.md](CONTRIBUTING.md).
Native speakers: please check the translation for your language in `locales/`.

## License

Chess Trainer is free software under the [GNU General Public License v3.0](LICENSE) (or any later version).
It bundles Stockfish, chessground and python-chess, which are GPL-3.0 as well – see
[THIRD-PARTY.md](THIRD-PARTY.md). If you distribute the exe, you must also make the source code available.
