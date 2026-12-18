# PyInstaller spec: builds a standalone ChessTrainer executable / app bundle
#   pyinstaller --noconfirm --clean ChessTrainer.spec
import os
import sys

datas = [("web/dist", "web/dist"), ("data", "data"), ("locales", "locales")]
raw_stockfish_bin = None
if os.path.isdir("stockfish") and any(f.startswith("stockfish") for f in os.listdir("stockfish")):
    if sys.platform == "darwin" and os.path.isfile("stockfish/stockfish"):
        raw_stockfish_bin = os.path.abspath("stockfish/stockfish")
        for fname in os.listdir("stockfish"):
            fpath = os.path.join("stockfish", fname)
            if fname != "stockfish" and os.path.isfile(fpath):
                datas.append((fpath, "stockfish"))
    else:
        datas.append(("stockfish", "stockfish"))          # bundled engine
else:
    print("WARNING: no Stockfish found in 'stockfish' folder - the app will look for it at runtime")

hiddenimports = [
    "hotkeys",
    "courses",
    "accounts",
    "fairplay",
    "fairplay_ui",
    "board_detect",
    "services",
    "validation",
    "logutil",
]
if sys.platform == "win32":
    hiddenimports += ["pynput.keyboard._win32", "pynput.mouse._win32"]
elif sys.platform == "darwin":
    hiddenimports += ["pynput.keyboard._darwin", "pynput.mouse._darwin"]
else:
    hiddenimports += ["pynput.keyboard._xorg", "pynput.mouse._xorg"]

icon_path = "assets/icon.ico" if sys.platform == "win32" else "assets/icon.png"

a = Analysis(
    ["app.py"],
    pathex=["."],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["scipy", "matplotlib", "pandas", "IPython", "pytest", "cairosvg", "playwright"],
    noarchive=False,
)
if raw_stockfish_bin is not None:
    # Keep Stockfish as raw DATA on macOS so PyInstaller does not lipo-thin the universal binary
    # (Stockfish 19's x86_64 slice reads embedded NNUE weights from the fat binary).
    a.datas.append(("stockfish/stockfish", raw_stockfish_bin, "DATA"))
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name="ChessTrainer",
    icon=icon_path,
    console=False,          # no console window; output goes to %APPDATA%\ChessTrainer\log.txt (or ~/ChessTrainer/log.txt)
    upx=False,
    disable_windowed_traceback=False,
)

if sys.platform == "darwin":
    app = BUNDLE(
        exe,
        name="ChessTrainer.app",
        icon=icon_path,
        bundle_identifier="com.t9sy.chesstrainer",
    )
