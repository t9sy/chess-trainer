# Changelog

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
