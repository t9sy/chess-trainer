@echo off
REM Builds dist\ChessTrainer.exe - a single standalone executable with everything bundled, including Stockfish.
REM Intentionally written without parenthesized blocks: parentheses in text or folder names otherwise break batch scripts.
setlocal
cd /d "%~dp0"
title Chess Trainer - Build

set "PY=python"
where python >nul 2>nul
if not errorlevel 1 goto venv
set "PY=py -3"
where py >nul 2>nul
if not errorlevel 1 goto venv
echo Python 3.10 or newer is required to build: https://www.python.org/downloads/
goto fail

:venv
if exist ".build-venv\Scripts\python.exe" goto packages
echo [1/4] Creating build environment ...
%PY% -m venv .build-venv
if errorlevel 1 goto fail

:packages
set "BPY=.build-venv\Scripts\python.exe"
echo [2/4] Installing packages ...
"%BPY%" -m pip install --disable-pip-version-check -q --upgrade pip
"%BPY%" -m pip install --disable-pip-version-check -q -r requirements-dev.txt pywebview
if errorlevel 1 goto fail

if exist "stockfish\stockfish.exe" goto havesf
echo [3/4] Downloading Stockfish ...
powershell -NoProfile -ExecutionPolicy Bypass -File "tools\get-stockfish.ps1"
if errorlevel 1 goto fail
goto ui
:havesf
echo [3/4] Stockfish already present

:ui
REM The web UI is prebuilt in web\dist. Rebuild only with "build.bat ui" (requires Node.js).
if /i not "%~1"=="ui" goto exe
echo       Rebuilding web UI ...
pushd web
call npm ci
if errorlevel 1 goto failweb
call npm run build
if errorlevel 1 goto failweb
popd

:exe
echo [4/4] Building exe - takes 1-2 minutes ...
"%BPY%" -m PyInstaller --noconfirm --clean ChessTrainer.spec
if errorlevel 1 goto fail

echo Running selftest ...
start "" /wait "dist\ChessTrainer.exe" --selftest
set "RC=%errorlevel%"
type "%APPDATA%\ChessTrainer\selftest.txt"
if not "%RC%"=="0" goto fail
echo.
echo Done:  dist\ChessTrainer.exe
pause
exit /b 0

:failweb
popd
:fail
echo.
echo Build failed - see the message above.
pause
exit /b 1
