"""Structured application logging (rotating file + console handler)."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
import os
import sys

import config

_CONFIGURED = False
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%dT%H:%M:%S"


def setup_logging(level: str | int | None = None) -> logging.Logger:
    """Initializes the root 'chess_trainer' logger once with file + stream handlers."""
    global _CONFIGURED
    root_logger = logging.getLogger("chess_trainer")
    env_level = os.environ.get("CHESS_TRAINER_LOG_LEVEL", "INFO").upper()
    resolved_level = (
        level if isinstance(level, int)
        else getattr(logging, str(level or env_level).upper(), logging.INFO)
    )
    root_logger.setLevel(resolved_level)

    if _CONFIGURED:
        return root_logger

    formatter = logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)

    try:
        os.makedirs(os.path.dirname(os.path.abspath(config.LOG_PATH)), exist_ok=True)
        file_handler = RotatingFileHandler(
            config.LOG_PATH,
            maxBytes=2 * 1024 * 1024,
            backupCount=2,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    except OSError:
        pass

    if not config.FROZEN and sys.stderr is not None:
        stream_handler = logging.StreamHandler(sys.stderr)
        stream_handler.setFormatter(formatter)
        root_logger.addHandler(stream_handler)

    root_logger.propagate = False
    _CONFIGURED = True
    return root_logger


def get_logger(name: str) -> logging.Logger:
    """Returns a child logger under 'chess_trainer.<name>'."""
    setup_logging()
    clean = name.replace("chess_trainer.", "")
    return logging.getLogger(f"chess_trainer.{clean}")
