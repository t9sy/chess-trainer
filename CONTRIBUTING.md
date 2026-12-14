# Contributing

Thanks for helping! Bug reports, translations and pull requests are all welcome.

## Ground rule: it's a training tool

Features should help people learn. Changes whose main purpose is to make engine use in online games
harder to detect (e.g. "human-like" move selection, hiding the overlay from anti-cheat) won't be merged.

## Reporting bugs

Use the bug report template and attach `log.txt` and `selftest.txt` from `%APPDATA%\ChessTrainer`.
For recognition problems, a screenshot of the board and the site/board theme you use help most.

## Translations

All texts are in `locales/<code>.json` (overlay, settings and UI share them). `de.json` is the reference.

- **Fix a translation:** edit the file and open a pull request – or use the *Translation* issue template.
- **Add a language:** copy `en-US.json` to `<code>.json`, translate the values, add the language to
  `LANGUAGES` in both `i18n.py` and `web/src/i18n.tsx`, rebuild the UI (`cd web && npm run build`).
- Keep placeholders like `{n}`, `{san}`, `{best}` unchanged. Plural forms are objects
  (`{"one": "…", "few": "…", "many": "…", "other": "…"}`, see `ru.json`).
- `pytest tests/test_locales.py` checks that every key and placeholder is present.

## Code

```
pip install -r requirements-dev.txt
pytest -q tests                # set STOCKFISH=<path> to include the analysis tests
cd web && npm ci && npm run build
```

- Python 3.10+, code and comments may be German or English.
- The UI build output `web/dist` is committed so the exe and `start.bat` work without Node – rebuild and
  commit it when you change anything in `web/src` or `locales/`.
- CI runs the Python tests (with Stockfish) and the UI build on every push and pull request.
- See [Versioning in CHANGELOG.md](CHANGELOG.md#versioning) for how release version numbers are assigned.
- By contributing you agree that your contribution is licensed under GPL-3.0-or-later.
