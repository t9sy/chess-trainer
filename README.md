# ♞ Chess Trainer

**Stockfish overlay, interactive courses, and free local game review for Windows, macOS, and Linux – a learning tool.**

[![CI](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](LICENSE)

Chess Trainer scans a chess board on your screen (local apps, bot games, analysis boards, or training sessions),
recognizes the position and shows Stockfish's suggestions as arrows right on top of the board. Every game it
follows is saved automatically, and you can review it afterwards with a chess.com-style analysis – brilliant moves,
blunders, accuracy, a coach that explains your mistakes and drills built from them. Everything runs locally
and is free.

**Deutsch:** [README.de.md](README.de.md)

![Game review](docs/screenshots/review.png)

> [!IMPORTANT]
> **Fair play & built-in Online Match Blocker.** Chess Trainer is strictly a training tool for analysis,
> bot/computer games, puzzles, and offline practice. **The overlay automatically detects active online matches**
> (Chess.com, Lichess, Chess24, and other online platforms) and **blocks loading or shuts itself down immediately**
> with a flashing warning due to cheating restrictions – regardless of your settings. Chess Trainer is not
> affiliated with chess.com or lichess.

## Features

**Live trainer (overlay)**
- **Automatic board detection & multi-monitor support:** automatically finds a starting-position board across
  all connected monitors (including secondary monitors with negative coordinates and mixed DPI scaling); only
  opens the multi-monitor manual selector if no board is detected automatically
- **Online match blocker (Fair Play):** automatically blocks or shuts down the overlay with a flashing warning
  whenever an active online match is detected, regardless of settings, while allowing bot games, analysis boards,
  puzzles, studies, and local chess apps
- Recognizes the board from the screen – no browser extension, works with most 2D board themes
- Arrows for the best move(s), evaluation and engine lines in a small movable panel that stays on the board's monitor
- **Training mode:** nothing is shown while you think; after your move it is rated
  (best / good / inaccuracy / mistake / blunder) and the better move appears
- Adjustable playing strength (Elo 1320–3190 or skill 0–20) for the suggestions; the evaluation always
  uses full strength
- Hint only on key press, or with a delay so you think first
- Fully customizable and optional hotkeys
- Games are saved automatically as PGN (with automatic player-name and site detection on Windows)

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
- Prebuilt standalone releases with Stockfish built in for **Windows** (`ChessTrainer.exe`), **macOS Apple Silicon**
  (`ChessTrainer-macOS-arm64.dmg`), **macOS Intel / Hackintosh** (`ChessTrainer-macOS-intel.dmg`), and **Linux x86_64** (`ChessTrainer-Linux-x86_64.tar.gz`) – nothing to install
- 10 languages: English (US/UK), Deutsch, Français, Čeština, Polski, Русский, 日本語, 中文（简体）,
  الدارجة المغربية (Moroccan Darija, right-to-left) –
  screenshots: [Darija](docs/screenshots/rtl-darija.png), [Japanese](docs/screenshots/review-japanese.png)

| Library | Summary | Overlay + settings |
|---|---|---|
| ![Library](docs/screenshots/library.png) | ![Summary](docs/screenshots/summary.png) | ![Overlay](docs/screenshots/overlay.png) |

## Quick start

1. Download the package for your OS from the [latest release](../../releases/latest):
   - **Windows:** `ChessTrainer.exe` (if SmartScreen warns because it's unsigned: *More info → Run anyway*).
   - **macOS (Apple Silicon):** `ChessTrainer-macOS-arm64.dmg` (unsigned app: right-click → *Open*, or run `xattr -cr /Applications/ChessTrainer.app`).
   - **macOS (Intel / Hackintosh):** `ChessTrainer-macOS-intel.dmg` (unsigned app: right-click → *Open*, or run `xattr -cr /Applications/ChessTrainer.app`).
   - **Linux (x86_64):** `ChessTrainer-Linux-x86_64.tar.gz` (`tar -xzf ChessTrainer-Linux-x86_64.tar.gz && ./ChessTrainer`).
2. The app opens with your library. Open a board **in the starting position** on **any monitor**
   (bot game, analysis board, or local chess app), then click **Calibrate board** in the *Live trainer* card.
   Chess Trainer automatically scans all monitors and calibrates the board; if it isn't found automatically,
   drag a rectangle around the board on any monitor and press **Enter**.
3. Click **▶ Start overlay** and play. Arrows and the info panel appear over the board.
4. Click **Stop overlay** (or press F12) when you're done. The game is saved and shows up in the library –
   click **Analyze** / **Review**.

You only need to calibrate once – again only if you change the site, monitor, board size, or zoom level.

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

Open with F6. Changes apply immediately and stay synchronized between the app and a running overlay; **Save** keeps them for the next start.

| Tab | Options |
|---|---|
| Engine | Playing strength (maximum / Elo limit / skill level), thinking time, max. depth, candidate moves, CPU threads, hash |
| Hints | When arrows appear (always / after my move = training mode / on F7 / never), my side, delay, show evaluation / lines / move rating |
| Appearance | Arrows, highlighted squares or both, arrow width, opacity, colors, info panel |
| Hotkeys | Click-to-record custom keys or `Ctrl`/`Alt`/`Shift` combinations for every overlay action, or disable individual hotkeys |
| General | Language, scan interval, detection threshold |

Settings, calibration, games, and `log.txt` live in `%APPDATA%\ChessTrainer` on Windows (or `~/ChessTrainer` on macOS/Linux) and survive updates.
When running from source they're stored in the project folder instead.

## Troubleshooting

- **Overlay blocked / shut down with a flashing warning:** an active online chess match was detected on screen.
  Close or finish the online match and use the overlay on bot games, analysis boards, or local chess apps instead.
- **Auto-detection didn't find the board:** make sure the board is unobstructed and showing the **starting position**,
  or simply mark the board manually when the multi-monitor selector opens (you can also pass `--calibrate --manual`).
- **Pieces aren't recognized / wrong position:** recalibrate with the starting position visible. If it still
  fails, try a detection threshold between 20 and 45 (F6 → General). 3D or very unusual piece sets don't work.
- **Wrong side to move:** happens if you start mid-game. Press F9; after the next move it's correct again.
- **Arrows in the wrong place:** display scaling, monitor layout, or browser zoom changed → recalibrate.
- **Overlay flickers:** Windows older than 10 version 2004 can't hide the overlay from screenshots, so it's
  hidden briefly while scanning.
- **Antivirus warning:** some scanners flag PyInstaller executables that use keyboard hotkeys. Build the exe
  yourself (below) or add an exception.
- **Something else:** check `log.txt` in `%APPDATA%\ChessTrainer` (or `~/ChessTrainer`) and run `ChessTrainer --selftest`
  (result in `selftest.txt` in the same folder), then [open an issue](../../issues/new/choose).

## Build it yourself

**On GitHub (no local setup):** fork the repo, then *Actions → Build & Release → Run workflow*. Packaged builds
for Windows, macOS, and Linux are attached to the workflow run. Pushing a tag like `v1.2.0` also publishes them as a release.

**Locally on Windows:** install [Python 3.10+](https://www.python.org/downloads/) (tick *Add to PATH*),
then double-click **`build.bat`**. It sets up a build environment, downloads the current Stockfish, builds
`dist\ChessTrainer.exe` and runs a self-test. **Node.js is not needed** – the UI is included prebuilt in
`web/dist`. Only if you changed something in `web/src` or `locales/`, run `build.bat ui` (needs Node.js).

**Run from source (Windows):** double-click **`start.bat`** – nothing else to install except Python (no Node.js,
no manual `pip install`). On the first start it creates a virtual environment in `.venv`, installs the
packages and downloads Stockfish (1–2 minutes); afterwards it starts right away. Keep its console window
open while you use the app – errors show up there.

```
start.bat                       # the app (library + live trainer), same as the exe
start.bat --browser             # open the app in your browser instead of a window
start.bat --overlay             # only the overlay
start.bat --calibrate           # only the calibration (auto-detect, manual fallback)
start.bat --calibrate --manual  # force manual multi-monitor board selection
```

**Run from source (macOS / Linux):**

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./tools/get-stockfish.sh
python app.py
```

**Run with Docker (Web review, courses & account sync UI):**

```bash
cp .env.example .env   # optional overrides (CHESS_TRAINER_PORT, CHESS_TRAINER_LOG_LEVEL, ...)
docker compose up --build
# Open http://localhost:8765
```

## Development

Only needed if you want to change the code. A VS Code / GitHub Codespaces devcontainer is included in `.devcontainer/`.

```bash
make install                         # install pinned Python + web dependencies
make check                           # run ruff, mypy, eslint, tsc, pip-audit, npm audit, pytest --cov, and web build
```

Or run individual commands directly:

```
pip install -r requirements-dev.txt
ruff check .                         # Python linter
mypy .                               # Python static type check
pytest --cov tests                   # Python tests + coverage (analysis tests use STOCKFISH=path)

cd web
npm ci
npm run lint                         # ESLint
npm run typecheck                    # TypeScript check
npm run dev                          # UI with hot reload; start the backend in a second terminal:
python ..\app.py --browser --port 8765
npm run build                        # rebuild web/dist (commit it – packaged builds and start.bat use it)
```

### Project layout

| Path | What it does |
|---|---|
| `app.py` | Entry point of packaged builds: app window, `--overlay`, `--calibrate`, `--manual`, `--no-open`, `--selftest` |
| `vision.py`, `board_detect.py`, `imgops.py` | Piece silhouette/template recognition and automatic chessboard detection across monitors |
| `tracker.py` | Explains each new position by 1–2 legal moves → side to move, castling, en passant |
| `engine.py`, `hints.py` | Stockfish (full strength + strength-limited instance), move rating |
| `fairplay.py`, `fairplay_ui.py` | Online match blocker (window titles, browser URLs, OCR clocks) & flashing anti-cheat warning |
| `overlay.py`, `settings.py`, `hotkeys.py`, `calibrate.py`, `winutil.py` | Multi-monitor Tk overlay (click-through, excluded from capture), settings window, custom hotkeys, auto/manual calibration |
| `main.py`, `recorder.py`, `players.py` | Overlay loop, atomic PGN recording, Windows OCR player-name & clock detection |
| `analysis.py` | Game review: classification, accuracy, phases, opening names |
| `courses.py`, `data/courses.json` | Interactive playable courses and persistent lesson progress |
| `accounts.py` | Public Lichess and Chess.com account game syncing |
| `server.py`, `services.py`, `validation.py`, `analyzer.py`, `logutil.py` | Local HTTP API (`/api/health`, games, courses, sync, eval), boundary validation, structured logging, and app window |
| `web/` | UI: Vite + React + TypeScript + ESLint, board by [chessground](https://github.com/lichess-org/chessground) |
| `locales/` | Translations (10 languages), shared by overlay and UI |
| `pyproject.toml`, `uv.lock`, `Dockerfile`, `Makefile` | Reproducible dependency locks, lint/type/coverage config, and containerized run path |
| `ChessTrainer.spec`, `build.bat`, `tools/` | Packaging for Windows, macOS, and Linux & Stockfish downloaders |

### How the overlay works

```
online match check (fairplay) → screenshot (mss) → 64 squares → silhouette per square
   → compare with templates learned at calibration → position
   → tracker (legal moves → side to move, castling, e.p.) → Stockfish (UCI)
   → arrows in a transparent, click-through window excluded from screenshots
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
[THIRD-PARTY.md](THIRD-PARTY.md). If you distribute a packaged build, you must also make the source code available.
