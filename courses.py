"""Interaktive Kurse und Lernfortschritt.

Kursdaten liegen in data/courses.json (im Bundle enthalten); der persoenliche
Fortschritt wird in %APPDATA%\\ChessTrainer\\courses_progress.json gespeichert.
"""
from __future__ import annotations

import json
import os
import threading

import config

COURSES_PATH = os.path.join(config.DATA_DIR, "courses.json")

_cache: list[dict] | None = None


def load() -> list[dict]:
    """Laedt alle Kurse aus data/courses.json (gecacht)."""
    global _cache
    if _cache is None:
        with open(COURSES_PATH, encoding="utf-8") as fh:
            data = json.load(fh)
        _cache = data.get("courses", [])
    return _cache


def lesson_ids(course_id: str | None = None) -> set[str]:
    """Alle gueltigen Lektions-IDs (optional auf einen Kurs eingeschraenkt)."""
    out: set[str] = set()
    for c in load():
        if course_id is not None and c["id"] != course_id:
            continue
        for les in c.get("lessons", []):
            out.add(les["id"])
    return out


class ProgressStore:
    """Speichert abgeschlossene Lektionen atomar als JSON-Datei."""

    def __init__(self, path: str):
        self.path = path
        self.lock = threading.Lock()
        self._completed: list[str] = self._read()

    def _read(self) -> list[str]:
        if not os.path.isfile(self.path):
            return []
        try:
            with open(self.path, encoding="utf-8") as fh:
                data = json.load(fh)
            items = data.get("completed", [])
            if isinstance(items, list):
                seen: list[str] = []
                for x in items:
                    if isinstance(x, str) and x not in seen:
                        seen.append(x)
                return seen
        except (OSError, ValueError):
            pass
        return []

    def _write(self):
        parent = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(parent, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"completed": self._completed}, fh, indent=2)
        os.replace(tmp, self.path)

    def get(self) -> list[str]:
        with self.lock:
            return list(self._completed)

    def mark(self, lesson_id: str, completed: bool = True) -> list[str]:
        if lesson_id not in lesson_ids():
            raise ValueError(f"Unknown lesson_id: {lesson_id}")
        with self.lock:
            if completed:
                if lesson_id not in self._completed:
                    self._completed.append(lesson_id)
            else:
                self._completed = [x for x in self._completed if x != lesson_id]
            self._write()
            return list(self._completed)

    def reset(self, course_id: str | None = None) -> list[str]:
        with self.lock:
            if course_id is None:
                self._completed = []
            else:
                drop = lesson_ids(course_id)
                self._completed = [x for x in self._completed if x not in drop]
            self._write()
            return list(self._completed)
