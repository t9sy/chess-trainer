@echo off
REM Baut dist\ChessTrainer.exe - eine einzelne Datei mit allem drin, inkl. Stockfish.
REM Absichtlich ohne Klammer-Bloecke: Klammern in Texten oder Ordnernamen brechen sonst das Skript.
setlocal
cd /d "%~dp0"
title Chess Trainer - Build

set "PY=python"
where python >nul 2>nul
if not errorlevel 1 goto venv
set "PY=py -3"
where py >nul 2>nul
if not errorlevel 1 goto venv
echo Python 3.10 oder neuer wird zum Bauen gebraucht: https://www.python.org/downloads/
goto fail

:venv
if exist ".build-venv\Scripts\python.exe" goto packages
echo [1/4] Build-Umgebung anlegen ...
%PY% -m venv .build-venv
if errorlevel 1 goto fail

:packages
set "BPY=.build-venv\Scripts\python.exe"
echo [2/4] Pakete installieren ...
"%BPY%" -m pip install --disable-pip-version-check -q --upgrade pip
"%BPY%" -m pip install --disable-pip-version-check -q -r requirements-dev.txt pywebview
if errorlevel 1 goto fail

if exist "stockfish\stockfish.exe" goto havesf
echo [3/4] Stockfish herunterladen ...
powershell -NoProfile -ExecutionPolicy Bypass -File "tools\get-stockfish.ps1"
if errorlevel 1 goto fail
goto ui
:havesf
echo [3/4] Stockfish vorhanden

:ui
REM Die Oberflaeche liegt fertig gebaut in web\dist. Neu bauen nur mit "build.bat ui" und installiertem Node.js.
if /i not "%~1"=="ui" goto exe
echo       Oberflaeche neu bauen ...
pushd web
call npm ci
if errorlevel 1 goto failweb
call npm run build
if errorlevel 1 goto failweb
popd

:exe
echo [4/4] exe bauen - dauert 1-2 Minuten ...
"%BPY%" -m PyInstaller --noconfirm --clean ChessTrainer.spec
if errorlevel 1 goto fail

echo Selbsttest ...
start "" /wait "dist\ChessTrainer.exe" --selftest
set "RC=%errorlevel%"
type "%APPDATA%\ChessTrainer\selftest.txt"
if not "%RC%"=="0" goto fail
echo.
echo Fertig:  dist\ChessTrainer.exe
pause
exit /b 0

:failweb
popd
:fail
echo.
echo Build fehlgeschlagen - die Meldung steht oben.
pause
exit /b 1
