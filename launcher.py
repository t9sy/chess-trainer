"""Startet Teile der App als eigene Prozesse (als exe: dieselbe exe mit anderem Modus)."""
from __future__ import annotations

import os
import subprocess
import sys

import config


def command(mode: str) -> list[str]:
    if config.FROZEN:
        return [sys.executable, f"--{mode}"]
    return [sys.executable, os.path.join(config.HERE, "app.py"), f"--{mode}"]


def spawn(mode: str, **env_extra) -> subprocess.Popen:
    env = dict(os.environ, **{k: str(v) for k, v in env_extra.items()})
    if sys.platform == "win32":
        flags = subprocess.CREATE_NO_WINDOW
    else:
        flags = 0
    return subprocess.Popen(command(mode), env=env, creationflags=flags, cwd=config.USER_DIR)


def open_folder(path: str):
    os.makedirs(path, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])
