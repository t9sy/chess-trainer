@echo off
REM Launches Chess Trainer from source - the same app as ChessTrainer.exe.
REM On first run: creates a Python virtual environment and downloads Stockfish.
REM Intentionally written without parenthesized blocks: parentheses in text or folder names otherwise break batch scripts.
setlocal
cd /d "%~dp0"
title Chess Trainer

if exist ".venv\installed.ok" goto stockfish

call :findpython
if errorlevel 1 goto fail
echo [1/2] Setting up Python environment - first run only, takes 1-2 minutes ...
%PY% -m venv .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q --upgrade pip
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q pywebview
if errorlevel 1 echo Note: pywebview could not be installed - the app will open in your browser instead.
echo ok> ".venv\installed.ok"

:stockfish
if exist "stockfish\stockfish.exe" goto run
echo [2/2] Downloading Stockfish ...
powershell -NoProfile -ExecutionPolicy Bypass -File "tools\get-stockfish.ps1"
if errorlevel 1 goto fail

:run
echo.
echo Chess Trainer is running. Keep this window open - any error messages will appear here.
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
echo Python 3.10 or newer is required: https://www.python.org/downloads/
echo Check "Add python.exe to PATH" during installation and run start.bat again.
exit /b 1

:fail
echo.
echo An error occurred - see the message above.
echo If setup was interrupted, delete the .venv folder and run start.bat again.
pause
exit /b 1
