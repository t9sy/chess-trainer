# PyInstaller-Spec: baut eine einzelne ChessTrainer.exe
#   pyinstaller --noconfirm --clean ChessTrainer.spec
import os
import sys

datas = [("web/dist", "web/dist"), ("data", "data"), ("locales", "locales")]
if os.path.isdir("stockfish") and any(f.startswith("stockfish") for f in os.listdir("stockfish")):
    datas.append(("stockfish", "stockfish"))          # mitgelieferte Engine
else:
    print("WARNUNG: kein Stockfish im Ordner 'stockfish' - exe sucht dann zur Laufzeit danach")

hiddenimports = ["hotkeys", "courses", "accounts"]
if sys.platform == "win32":
    hiddenimports += ["pynput.keyboard._win32", "pynput.mouse._win32"]
else:
    hiddenimports += ["pynput.keyboard._xorg", "pynput.mouse._xorg"]

a = Analysis(
    ["app.py"],
    pathex=["."],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["scipy", "matplotlib", "pandas", "IPython", "pytest", "cairosvg", "playwright"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name="ChessTrainer",
    icon="assets/icon.ico",
    console=False,          # kein Konsolenfenster; Ausgaben -> %APPDATA%\ChessTrainer\log.txt
    upx=False,
    disable_windowed_traceback=False,
)
