# ♞ Chess Trainer

**Stockfish-Overlay, interaktive Kurse und kostenlose lokale Partieanalyse für Windows, macOS und Linux – ein Lerntool.**

Chess Trainer scannt ein Schachbrett auf dem Bildschirm (lokale Apps, Bot-Partien, Analysebretter oder Trainingspartien),
erkennt die Stellung und zeigt die Vorschläge von Stockfish als Pfeile direkt über dem Brett. Jede mitverfolgte
Partie wird automatisch gespeichert und lässt sich danach wie bei chess.com analysieren: brillante Züge,
Patzer, Genauigkeit, ein Coach, der deine Fehler erklärt, und Übungen aus deinen Fehlern. Alles läuft lokal
und kostenlos.

**English:** [README.md](README.md)

![Partieanalyse](docs/screenshots/review.png)

> [!IMPORTANT]
> **Fair Play & integrierter Online-Match-Blocker.** Chess Trainer ist ausschließlich ein Trainingstool für
> Analyse, Bot-/Computerpartien, Aufgaben und Offline-Training. **Das Overlay erkennt laufende Online-Partien
> automatisch** (Chess.com, Lichess, Chess24 und weitere Plattformen) und **blockiert das Laden bzw. beendet
> sich sofort** mit einer blinkenden Anti-Cheat-Warnung – unabhängig von deinen Einstellungen. Chess Trainer
> gehört nicht zu chess.com oder lichess.

## Funktionen

**Live-Trainer (Overlay)**
- **Automatische Bretterkennung & Multi-Monitor-Unterstützung:** findet ein Brett in der Grundstellung automatisch
  auf allen angeschlossenen Monitoren (inkl. Zweitmonitoren mit negativen Koordinaten und gemischter DPI-Skalierung);
  nur wenn kein Brett automatisch gefunden wird, öffnet sich die manuelle Auswahl über alle Monitore
- **Online-Match-Blocker (Fair Play):** blockiert oder beendet das Overlay sofort mit blinkender Warnung, sobald
  eine aktive Online-Partie erkannt wird – unabhängig von den Einstellungen; Bot-Partien, Analysebretter,
  Aufgaben, Studien und lokale Schach-Apps bleiben erlaubt
- Erkennt das Brett vom Bildschirm – ohne Browser-Erweiterung, funktioniert mit den meisten 2D-Brettdesigns
- Pfeile für den besten Zug, Bewertung und Varianten in einem kleinen, verschiebbaren Panel auf dem Monitor des Bretts
- **Trainingsmodus:** Während du überlegst, ist nichts zu sehen. Nach deinem Zug wird er bewertet
  (Bester Zug / Gut / Ungenau / Fehler / Patzer) und der bessere Zug erscheint
- Einstellbare Spielstärke (Elo 1320–3190 oder Skill 0–20) für die Vorschläge; die Bewertung rechnet
  immer mit voller Stärke
- Hinweis nur auf Tastendruck oder mit Verzögerung, damit du erst selbst denkst
- Frei anpassbare und optional deaktivierbare Hotkeys
- Partien werden automatisch als PGN gespeichert (inkl. automatischer Spieler- und Seitenerkennung unter Windows)

**Partieanalyse**
- Zugklassifizierung: Brillant !!, Großartig !, Bester Zug, Exzellent, Gut, Buchzug, Ungenauigkeit ?!,
  Fehler ?, Verpasst, Patzer ??
- Genauigkeit pro Spieler und Phase (Eröffnung / Mittelspiel / Endspiel), Bewertungsbalken und -graph
- Coach-Kommentare („Matt in 3 mit …“, „Der Gegner hatte gerade gepatzt – … hätte das bestraft“)
- **Erkunden:** Figuren frei ziehen, Stockfish bewertet live
- **Fehler üben:** Die Stellungen vor deinen Fehlern werden zu Aufgaben
- PGN-Import oder direktes Verbinden deines **Lichess**- und/oder **Chess.com**-Kontos zum automatischen Laden deiner Partien
- **Automatische Hintergrund-Analyse:** Alle synchronisierten, aufgezeichneten und importierten Partien werden automatisch im Hintergrund analysiert und sind direkt review-bereit
- Eröffnungsnamen aus der lichess-Eröffnungsdatenbank

**Interaktive Kurse**
- 12 spielbare Kurse (48 Lektionen): En Passant, Rochade & Umwandlung (inkl. Unterverwandlung zum Springer),
  Gabeln, Fesselung & Spieß, Abzug & Ablenkung, klassische Mattbilder sowie erzwungene Matts von Matt in 1 bis Matt in 9
- Animierte Ausgangszüge, automatische Gegnerantworten bei mehrzügigen Aufgaben, zweistufige Hinweise und gespeicherter Fortschritt

**Allgemein**
- Fertige Standalone-Pakete mit eingebautem Stockfish für **Windows** (`ChessTrainer.exe`), **macOS Apple Silicon**
  (`ChessTrainer-macOS-arm64.dmg`), **macOS Intel / Hackintosh** (`ChessTrainer-macOS-intel.dmg`) und **Linux x86_64** (`ChessTrainer-Linux-x86_64.tar.gz`) – nichts zu installieren
- 10 Sprachen: Deutsch, English (US/UK), Français, Čeština, Polski, Русский, 日本語, 中文（简体）,
  الدارجة المغربية (marokkanisches Darija, rechts nach links)

## Schnellstart

1. Passendes Paket aus dem [neuesten Release](../../releases/latest) herunterladen:
   - **Windows:** `ChessTrainer.exe` (falls SmartScreen warnt, weil die exe nicht signiert ist: *Weitere Informationen → Trotzdem ausführen*).
   - **macOS (Apple Silicon):** `ChessTrainer-macOS-arm64.dmg` (unsignierte App: Rechtsklick → *Öffnen*, oder `xattr -cr /Applications/ChessTrainer.app`).
   - **macOS (Intel / Hackintosh):** `ChessTrainer-macOS-intel.dmg` (unsignierte App: Rechtsklick → *Öffnen*, oder `xattr -cr /Applications/ChessTrainer.app`).
   - **Linux (x86_64):** `ChessTrainer-Linux-x86_64.tar.gz` (`tar -xzf ChessTrainer-Linux-x86_64.tar.gz && ./ChessTrainer`).
2. Die App öffnet sich mit deiner Bibliothek. Öffne ein Brett **in der Grundstellung** auf einem **beliebigen Monitor**
   (Bot-Partie, Analysebrett oder lokale Schach-App) und klicke in der Karte *Live-Trainer* auf **Brett kalibrieren**.
   Chess Trainer sucht das Brett automatisch auf allen Monitoren; nur falls es nicht gefunden wird, ziehst du auf
   einem beliebigen Monitor ein Rechteck ums Brett und drückst **Enter**.
3. **▶ Overlay starten** und spielen. Pfeile und Info-Panel erscheinen über dem Brett.
4. **Overlay stoppen** (oder F12), wenn du fertig bist. Die Partie wird gespeichert und erscheint in der
   Bibliothek – dort auf **Analysieren** / **Review** klicken.

Kalibrieren musst du nur einmal – erneut nur, wenn du Seite, Monitor, Brettgröße oder Zoom änderst.

### Hotkeys (während das Overlay läuft)

Alle Hotkeys lassen sich in **Einstellungen → Hotkeys** (oder vorab über **⌨ Hotkeys** in der *Live-Trainer*-Karte der App) frei umbelegen oder einzeln deaktivieren. Standardbelegung:

| Standardtaste | Funktion |
|---|---|
| F6 | Einstellungen (oder ⚙ im Panel) |
| F7 | Hinweis für die aktuelle Stellung (Modus „Nur auf Tastendruck“) |
| F8 | Overlay ein/aus |
| F9 | Seite am Zug umschalten (falls falsch erkannt) |
| F10 | Brett als gedreht markieren (Schwarz unten) |
| F11 | Partie zurücksetzen |
| F12 | Overlay beenden |

In der Analyse: ← → durch die Züge, Pos1/Ende, F Brett drehen, Esc Erkunden/Üben beenden.

## Einstellungen

Mit F6 öffnen. Änderungen wirken sofort und bleiben zwischen App und laufendem Overlay synchron; **Speichern** behält sie für den nächsten Start.

| Reiter | Optionen |
|---|---|
| Engine | Spielstärke (maximal / Elo-Begrenzung / Skill-Level), Bedenkzeit, max. Tiefe, Kandidatenzüge, CPU-Threads, Hash |
| Hinweise | Wann Pfeile erscheinen (immer / nach meinem Zug = Trainingsmodus / auf F7 / nie), meine Seite, Verzögerung, Bewertung / Varianten / Zugbewertung anzeigen |
| Darstellung | Pfeile, Felder oder beides, Pfeildicke, Deckkraft, Farben, Info-Panel |
| Hotkeys | Eigene Tasten oder `Ctrl`/`Alt`/`Shift`-Kombinationen für jede Overlay-Aktion aufnehmen oder einzelne Hotkeys deaktivieren |
| Allgemein | Sprache, Scan-Intervall, Erkennungs-Schwelle |

Einstellungen, Kalibrierung, Partien und `log.txt` liegen unter Windows in `%APPDATA%\ChessTrainer` (unter macOS/Linux in `~/ChessTrainer`) und bleiben bei Updates erhalten. Beim Start aus dem Quellcode liegen sie stattdessen im Projektordner.

## Probleme lösen

- **Overlay blockiert / mit blinkender Warnung beendet:** Es wurde eine laufende Online-Partie erkannt.
  Beende oder schließe die Online-Partie und nutze das Overlay für Bot-Partien, Analysebretter oder lokale Apps.
- **Brett nicht automatisch erkannt:** Achte darauf, dass die **Grundstellung** unverdeckt sichtbar ist, oder
  markiere das Brett einfach manuell im Multi-Monitor-Auswahlfenster (alternativ `--calibrate --manual`).
- **Figuren werden nicht oder falsch erkannt:** neu kalibrieren, dabei muss die Grundstellung zu sehen sein.
  Hilft das nicht, eine Erkennungs-Schwelle zwischen 20 und 45 probieren (F6 → Allgemein). 3D- oder sehr
  ungewöhnliche Figurensets funktionieren nicht.
- **Falsche Seite am Zug:** passiert, wenn du mitten in der Partie startest. F9 drücken; nach dem nächsten
  Zug stimmt es wieder von selbst.
- **Pfeile an falscher Stelle:** Display-Skalierung, Monitor-Anordnung oder Browser-Zoom hat sich geändert → neu kalibrieren.
- **Overlay blinkt:** Windows älter als 10 Version 2004 kann das Overlay nicht aus Screenshots ausblenden,
  deshalb wird es beim Scannen kurz versteckt.
- **Virenscanner schlägt an:** Manche Scanner melden PyInstaller-exes mit Tastatur-Hotkeys fälschlich.
  Die exe selbst bauen (unten) oder eine Ausnahme setzen.
- **Etwas anderes:** `log.txt` in `%APPDATA%\ChessTrainer` (bzw. `~/ChessTrainer`) ansehen und `ChessTrainer --selftest`
  ausführen (Ergebnis in `selftest.txt` im selben Ordner), dann [ein Issue öffnen](../../issues/new/choose).

## Selbst bauen

**Auf GitHub (ohne lokale Einrichtung):** Repo forken, dann *Actions → Build & Release → Run workflow*.
Fertige Pakete für Windows, macOS und Linux hängen am Workflow-Lauf. Ein Tag wie `v1.2.0` veröffentlicht sie zusätzlich als Release.

**Lokal unter Windows:** [Python 3.10+](https://www.python.org/downloads/) installieren (*Add to PATH*
anhaken), dann **`build.bat`** doppelklicken. Das Skript richtet eine Build-Umgebung ein, lädt das aktuelle
Stockfish, baut `dist\ChessTrainer.exe` und führt einen Selbsttest aus. **Node.js brauchst du nicht** – die
Oberfläche liegt fertig gebaut in `web/dist`. Nur wenn du etwas in `web/src` oder `locales/` geändert hast:
`build.bat ui` (dafür braucht es Node.js).

**Aus dem Quellcode starten (Windows):** **`start.bat`** doppelklicken – außer Python musst du nichts installieren
(kein Node.js, kein manuelles `pip install`). Beim ersten Mal legt es eine virtuelle Umgebung in `.venv`
an, installiert die Pakete und lädt Stockfish (1–2 Minuten); danach startet es sofort. Das Konsolenfenster
offen lassen, solange du die App nutzt – dort erscheinen eventuelle Fehler.

```
start.bat                       # die App (Bibliothek + Live-Trainer), wie die exe
start.bat --browser             # App im Browser statt im eigenen Fenster
start.bat --overlay             # nur das Overlay
start.bat --calibrate           # nur die Kalibrierung (Auto-Erkennung + manueller Fallback)
start.bat --calibrate --manual  # manuelle Multi-Monitor-Auswahl erzwingen
```

**Aus dem Quellcode starten (macOS / Linux):**

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./tools/get-stockfish.sh
python app.py
```

**Mit Docker starten (Web-Oberfläche für Partieanalyse, Kurse & Account-Sync):**

```bash
cp .env.example .env   # optionale Umgebungsvariablen (CHESS_TRAINER_PORT, CHESS_TRAINER_LOG_LEVEL, ...)
docker compose up --build
# http://localhost:8765 im Browser öffnen
```

## Entwicklung

Nur nötig, wenn du am Code etwas ändern willst (ein fertiger Devcontainer liegt in `.devcontainer/`).

```
pip install -r requirements-dev.txt
ruff check .                         # Python-Linter
mypy .                               # Statische Typprüfung
pytest --cov tests                   # Python-Tests + Coverage (Analyse-Tests nutzen STOCKFISH=Pfad)

cd web
npm ci
npm run lint                         # ESLint
npm run typecheck                    # TypeScript-Prüfung
npm run dev                          # Oberfläche mit Live-Reload; Backend im zweiten Terminal:
python ..\app.py --browser --port 8765
npm run build                        # web/dist neu bauen (mit committen – Pakete und start.bat nutzen es)
```

Aufbau des Projekts, Funktionsweise des Overlays und die Regeln der Zugklassifizierung stehen in der
[englischen README](README.md#development).

### Übersetzungen

Alle Texte liegen in `locales/<sprache>.json`; Overlay und Oberfläche lesen dieselben Dateien. Fehlt ein
Text, wird die Rückfallsprache genommen (English (UK) → English (US), Darija → Français → English).
Neue Sprache: Datei kopieren, übersetzen, in `i18n.py` und `web/src/i18n.tsx` in `LANGUAGES` eintragen,
Oberfläche neu bauen. `pytest tests/test_locales.py` prüft, ob alles vollständig ist.

## Lizenz

Chess Trainer ist freie Software unter der [GNU General Public License v3.0](LICENSE) (oder einer späteren
Version). Eingebunden sind Stockfish, chessground und python-chess, ebenfalls GPL-3.0 – siehe
[THIRD-PARTY.md](THIRD-PARTY.md). Wer ein Paket weitergibt, muss auch den Quellcode verfügbar machen.
