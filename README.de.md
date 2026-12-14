# ♞ Chess Trainer

**Stockfish-Overlay und kostenlose Partieanalyse für Windows – ein Lerntool.**

Chess Trainer scannt ein Schachbrett auf dem Bildschirm (chess.com, lichess, jede Seite oder App), erkennt
die Stellung und zeigt die Vorschläge von Stockfish als Pfeile direkt über dem Brett. Jede mitverfolgte
Partie wird automatisch gespeichert und lässt sich danach wie bei chess.com analysieren: brillante Züge,
Patzer, Genauigkeit, ein Coach, der deine Fehler erklärt, und Übungen aus deinen Fehlern. Alles läuft lokal
und kostenlos.

**English:** [README.md](README.md)

![Partieanalyse](docs/screenshots/review.png)

> [!IMPORTANT]
> **Fair Play.** Das ist ein Trainingstool: für Analyse, Partien gegen Bots und private Partien mit
> Freunden, die Bescheid wissen. In gewerteten Partien gegen echte Gegner ist das Betrug – chess.com und
> lichess erkennen Engine-Hilfe und sperren dafür. Chess Trainer gehört nicht zu chess.com oder lichess.

## Funktionen

**Live-Trainer (Overlay)**
- Erkennt das Brett vom Bildschirm – ohne Browser-Erweiterung, funktioniert mit den meisten 2D-Brettdesigns
- Pfeile für den besten Zug, Bewertung und Varianten in einem kleinen, verschiebbaren Panel
- **Trainingsmodus:** Während du überlegst, ist nichts zu sehen. Nach deinem Zug wird er bewertet
  (Bester Zug / Gut / Ungenau / Fehler / Patzer) und der bessere Zug erscheint
- Einstellbare Spielstärke (Elo 1320–3190 oder Skill 0–20) für die Vorschläge; die Bewertung rechnet
  immer mit voller Stärke
- Hinweis nur auf Tastendruck oder mit Verzögerung, damit du erst selbst denkst
- Partien werden automatisch als PGN gespeichert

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
- Eine einzige `ChessTrainer.exe`, Stockfish ist eingebaut – nichts zu installieren
- 10 Sprachen: Deutsch, English (US/UK), Français, Čeština, Polski, Русский, 日本語, 中文（简体）,
  الدارجة المغربية (marokkanisches Darija, rechts nach links)

## Schnellstart

1. **`ChessTrainer.exe`** aus dem [neuesten Release](../../releases/latest) herunterladen.
2. Doppelklicken. Windows SmartScreen warnt eventuell, weil die exe nicht signiert ist:
   *Weitere Informationen → Trotzdem ausführen*. Der erste Start dauert ein paar Sekunden.
3. Die App öffnet sich mit deiner Bibliothek. Öffne im Browser eine Partie **in der Grundstellung**
   (chess.com, lichess, …) und klicke in der Karte *Live-Trainer* auf **Brett kalibrieren**.
   Die App minimiert sich – zieh ein Rechteck um das Brett und drück **Enter**.
4. **▶ Overlay starten** und spielen. Pfeile und Info-Panel erscheinen über dem Brett.
5. **Overlay stoppen** (oder F12), wenn du fertig bist. Die Partie wird gespeichert und erscheint in der
   Bibliothek – dort auf **Analysieren** / **Review** klicken.

Kalibrieren musst du nur einmal – erneut nur, wenn du Seite, Brettgröße oder Zoom änderst.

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

Mit F6 öffnen. Änderungen wirken sofort, **Speichern** behält sie für den nächsten Start.

| Reiter | Optionen |
|---|---|
| Engine | Spielstärke (maximal / Elo-Begrenzung / Skill-Level), Bedenkzeit, max. Tiefe, Kandidatenzüge, CPU-Threads, Hash |
| Hinweise | Wann Pfeile erscheinen (immer / nach meinem Zug = Trainingsmodus / auf F7 / nie), meine Seite, Verzögerung, Bewertung / Varianten / Zugbewertung anzeigen |
| Darstellung | Pfeile, Felder oder beides, Pfeildicke, Deckkraft, Farben, Info-Panel |
| Hotkeys | Eigene Tasten oder `Ctrl`/`Alt`/`Shift`-Kombinationen für jede Overlay-Aktion aufnehmen oder einzelne Hotkeys deaktivieren |
| Allgemein | Sprache, Scan-Intervall, Erkennungs-Schwelle |

Einstellungen, Kalibrierung, Partien und `log.txt` liegen in `%APPDATA%\ChessTrainer` und bleiben bei
einem Update der exe erhalten. Beim Start aus dem Quellcode liegen sie stattdessen im Projektordner.

## Probleme lösen

- **Figuren werden nicht oder falsch erkannt:** neu kalibrieren, dabei muss die Grundstellung zu sehen sein.
  Hilft das nicht, eine Erkennungs-Schwelle zwischen 20 und 45 probieren (F6 → Allgemein). 3D- oder sehr
  ungewöhnliche Figurensets funktionieren nicht.
- **Falsche Seite am Zug:** passiert, wenn du mitten in der Partie startest. F9 drücken; nach dem nächsten
  Zug stimmt es wieder von selbst.
- **Pfeile an falscher Stelle:** Windows-Skalierung oder Browser-Zoom hat sich geändert → neu kalibrieren.
- **Overlay blinkt:** Windows älter als 10 Version 2004 kann das Overlay nicht aus Screenshots ausblenden,
  deshalb wird es beim Scannen kurz versteckt.
- **Virenscanner schlägt an:** Manche Scanner melden PyInstaller-exes mit Tastatur-Hotkeys fälschlich.
  Die exe selbst bauen (unten) oder eine Ausnahme setzen.
- **Etwas anderes:** `%APPDATA%\ChessTrainer\log.txt` ansehen und `ChessTrainer.exe --selftest` ausführen
  (Ergebnis in `selftest.txt` im selben Ordner), dann [ein Issue öffnen](../../issues/new/choose).

## Selbst bauen

**Auf GitHub (ohne lokale Einrichtung):** Repo forken, dann *Actions → Build Windows exe → Run workflow*.
Die exe hängt am Workflow-Lauf. Ein Tag wie `v1.0.0` veröffentlicht sie zusätzlich als Release.

**Lokal unter Windows:** [Python 3.10+](https://www.python.org/downloads/) installieren (*Add to PATH*
anhaken), dann **`build.bat`** doppelklicken. Das Skript richtet eine Build-Umgebung ein, lädt das aktuelle
Stockfish, baut `dist\ChessTrainer.exe` und führt einen Selbsttest aus. **Node.js brauchst du nicht** – die
Oberfläche liegt fertig gebaut in `web/dist`. Nur wenn du etwas in `web/src` oder `locales/` geändert hast:
`build.bat ui` (dafür braucht es Node.js).

**Aus dem Quellcode starten:** **`start.bat`** doppelklicken – außer Python musst du nichts installieren
(kein Node.js, kein manuelles `pip install`). Beim ersten Mal legt es eine virtuelle Umgebung in `.venv`
an, installiert die Pakete und lädt Stockfish (1–2 Minuten); danach startet es sofort. Das Konsolenfenster
offen lassen, solange du die App nutzt – dort erscheinen eventuelle Fehler.

```
start.bat                 # die App (Bibliothek + Live-Trainer), wie die exe
start.bat --browser       # App im Browser statt im eigenen Fenster
start.bat --overlay       # nur das Overlay
start.bat --calibrate     # nur die Kalibrierung
```

## Entwicklung

Nur nötig, wenn du am Code etwas ändern willst. Node.js braucht es nur für Änderungen an der Oberfläche (`web/`).

```
pip install -r requirements-dev.txt
pytest -q tests                      # Python-Tests (Analyse-Tests brauchen Stockfish: STOCKFISH=Pfad setzen)

cd web
npm ci
npm run dev                          # Oberfläche mit Live-Reload; Backend im zweiten Terminal:
python ..\app.py --browser --port 8765
npm run build                        # web/dist neu bauen (mit committen – exe und start.bat nutzen es)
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
[THIRD-PARTY.md](THIRD-PARTY.md). Wer die exe weitergibt, muss auch den Quellcode verfügbar machen.
