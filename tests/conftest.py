import os
import shutil
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


@pytest.fixture(scope="session")
def stockfish():
    """Pfad zu Stockfish (Umgebungsvariable STOCKFISH, PATH oder ./stockfish) – sonst wird der Test übersprungen."""
    import config
    for cand in (os.environ.get("STOCKFISH"), shutil.which("stockfish"), "/usr/games/stockfish",
                 config.resolve_stockfish(config.STOCKFISH_DEFAULT)):
        if cand and os.path.isfile(cand):
            return cand
    pytest.skip("Stockfish nicht gefunden")
