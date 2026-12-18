# Changelog

## Versioning

Versions follow `vMAJOR.MINOR.PATCH`:

- **Major (`X.0.0`):** Non-revertable and breaking changes.
- **Minor (`1.X.0`):** Big updates and major feature additions.
- **Patch (`1.1.X`):** Bug fixes, small features, and maintenance.

When releasing a new version, update `CHANGELOG.md`, `config.VERSION` (`accounts.py` reads it automatically), `pyproject.toml`, and `web/package.json`, then push a matching `vX.Y.Z` tag.

## v1.2.2

- **Bug fixes & hardening:** Fix static path-traversal prefix check in `server.py` (`os.path.commonpath`), Pillow 13 `Image.Resampling` constants, `LiveEval` crash recovery, corrupt `config.json` recovery, atomic PGN writes in `recorder.py`, and HTTPS + host allowlisting for Chess.com/Lichess API requests
- **Architecture & observability:** Add structured rotating-file logging (`logutil.py`), boundary input validation schemas (`validation.py`), `GET /api/health` readiness endpoint, and modularize `vision.py`/`board_detect.py`, `server.py`/`services.py`, and `fairplay.py`/`fairplay_ui.py` (all modules under 500 LOC)
- **Tooling, security & CI gates:** Add `pyproject.toml` + committed `uv.lock`, pinned `requirements*.txt`, Dependabot, Ruff, Mypy, ESLint, `pip-audit`, `npm audit`, and enforced `pytest --cov` (≥75%); upgrade Vite 5 → 7.3 to resolve all npm vulnerabilities
- **Tests & containers:** Add dedicated test suites for `server.py`, `vision.py`, `config.py`, `validation.py`, `hints.py`, and cross-platform window parsers (184 tests, 77.8% coverage), plus `.env.example`, `Dockerfile`, `docker-compose.yml`, `.devcontainer/`, and `Makefile`

## v1.2.1

- Add macOS Intel (`x86_64`) build (`ChessTrainer-macOS-intel.dmg`) via `macos-15-intel` in GitHub Actions for Intel MacBooks and Hackintoshes, and update release documentation

## v1.2.0

- **Online Match Blocker (Fair Play):** Automatically detects active online chess matches (Chess.com, Lichess, and other online platforms via window titles, browser URLs, and live player-strip clocks) and blocks the overlay from loading — or shuts it down immediately mid-session — regardless of user settings
- Displays a flashing anti-cheat restriction warning both on-screen and inside the Live Trainer panel whenever the overlay is blocked or shut down, while still allowing offline/local boards, bot games, puzzles, studies, and analysis boards
- Full warning translations across all 10 supported languages

## v1.1.4

- Add macOS (Apple Silicon `.dmg`) and Linux (`x86_64` `.tar.gz`) builds to GitHub Actions releases, with cross-platform Stockfish packaging and `pynput` Darwin support in `ChessTrainer.spec` (#5)
- Fix settings synchronization so changes saved on disk reach a running overlay and saving overlay settings no longer overwrites account/sync settings (#6)
- Install CI Python dependencies directly from `requirements-dev.txt` to prevent dependency drift (#7)

## v1.1.3

- Automatically detect chessboards in the starting position across all connected monitors during calibration, falling back to manual marking only if no board is found automatically
- Full multi-monitor support for the board selector, overlay arrows, info panel, and player-name OCR across arbitrary monitor layouts (including secondary monitors with negative coordinates and mixed DPI scaling)

## v1.1.2

- Connect your public **Lichess** and/or **Chess.com** account right in the library to automatically pull your recent games (with automatic deduplication, player-side detection, and an *Online* filter)
- Automatically analyze all unanalyzed games in the background (newly synced, recorded, and existing matches) so games are ready for instant review without waiting per game, while prioritizing any game you open directly

## v1.1.1

- Make all overlay hotkeys fully customizable and optional (#4):
  - New **Hotkeys** tab in the overlay Settings window and a **⌨ Hotkeys** customizer dialog in the main app's Live Trainer card (so shortcuts can also be changed before starting the overlay, e.g. on keyboards without F-keys)
  - Bind any single key or `Ctrl`/`Alt`/`Shift` combination, or click `✕` to disable any hotkey you don't want to use, with automatic duplicate conflict resolution and live reload while the overlay is running
  - Dynamic shortcut labels across the overlay status panel, hint prompts, settings, and all 10 supported languages

## v1.1.0

- Add interactive playable courses directly in the app (#3):
  - 12 courses with 48 interactive lessons covering **En Passant**, **Castling & Promotion** (including knight underpromotion), **Forks & Double Attacks**, **Pins & Skewers**, **Discovered Attacks & Deflection**, **Classic Mating Patterns**, and forced **Mate in 1 through Mate in 9** (including Réti's double check, Anderssen's Immortal & Evergreen games, Lasker–Thomas Mate in 8, and Steinitz–Bardeleben Mate in 9)
  - Animated setup moves, automatic opponent responses for multi-move sequences, two-stage hints, pawn promotion picker, keyboard shortcuts, and persistent local lesson progress
  - Full UI and course catalog translations across all 10 supported languages

## v1.0.1

- Fix single games being split into multiple recordings during piece drags, sliding animations, move-history browsing, or fast premoves (#1)
- Decouple screen scanning from Stockfish analysis so engine thinking no longer blocks board capture
- Automatically read player names (via Windows OCR) and site (`Chess.com` / `Lichess`) for recorded games (#1)

## v1.0.0 – first public release

- Live trainer: screen recognition, Stockfish arrows, training mode with move rating, Elo/skill-limited
  suggestions, hotkeys, settings window
- Automatic PGN recording of every followed game
- Game review: move classification, accuracy per player and phase, coach comments, evaluation graph,
  explore mode, practice your mistakes, PGN import, opening names
- One-file Windows exe with Stockfish built in, app window with live-trainer controls
- 10 languages: English (US/UK), German, French, Czech, Polish, Russian, Japanese, Chinese (Simplified),
  Moroccan Darija (right-to-left)
