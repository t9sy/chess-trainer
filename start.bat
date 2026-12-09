@echo off
REM Startet Chess Trainer aus dem Quellcode - dieselbe App wie ChessTrainer.exe.
REM Beim ersten Start: Python-Umgebung anlegen und Stockfish herunterladen.
REM Absichtlich ohne Klammer-Bloecke: Klammern in Texten oder Ordnernamen brechen sonst das Skript.
setlocal
cd /d "%~dp0"
title Chess Trainer

if exist ".venv\installed.ok" goto stockfish

call :findpython
if errorlevel 1 goto fail
echo [1/2] Python-Umgebung einrichten - nur beim ersten Start, dauert 1-2 Minuten ...
%PY% -m venv .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q --upgrade pip
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q pywebview
if errorlevel 1 echo Hinweis: pywebview liess sich nicht installieren - die App oeffnet sich dann im Browser.
echo ok> ".venv\installed.ok"

:stockfish
if exist "stockfish\stockfish.exe" goto run
echo [2/2] Stockfish herunterladen ...
powershell -NoProfile -ExecutionPolicy Bypass -File "tools\get-stockfish.ps1"
if errorlevel 1 goto fail

:run
echo.
echo Chess Trainer laeuft. Dieses Fenster offen lassen - hier erscheinen eventuelle Fehlermeldungen.
".venv\Scripts\python.exe" app.py %*
if errorlevel 1 goto fail
exit /b 0

:findpython
set "PY=python"
where python >nul 2>nul
if not errorlevel 1 exit /b 0
set "PY=py -3"
where py >nul 2>nul
if not errorlevel 1 exit /b 0
echo Python 3.10 oder neuer fehlt: https://www.python.org/downloads/
echo Bei der Installation "Add python.exe to PATH" anhaken und danach start.bat erneut starten.
exit /b 1

:fail
echo.
echo Es ist ein Fehler aufgetreten - die Meldung steht oben.
echo Wenn die Einrichtung abgebrochen ist: Ordner .venv loeschen und start.bat erneut starten.
pause
exit /b 1
