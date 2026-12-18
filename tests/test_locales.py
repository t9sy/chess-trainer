"""Alle Sprachdateien vollständig und mit passenden Platzhaltern."""
import glob
import json
import os
import re

import pytest

import i18n

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(ROOT, "locales", "de.json"), encoding="utf-8") as _fh:
    BASE = json.load(_fh)
KEYS = {k for k in BASE if not k.startswith("_")}


def placeholders(v):
    vals = v.values() if isinstance(v, dict) else [v]
    return set().union(*(set(re.findall(r"\{(\w+)\}", x)) for x in vals))


@pytest.mark.parametrize("code", i18n.CODES)
def test_complete(code):
    table = i18n.table(code)
    missing = KEYS - set(table)
    assert not missing, f"{code}: fehlt {sorted(missing)}"
    for k in KEYS:
        assert placeholders(table[k]) == placeholders(BASE[k]), f"{code}: Platzhalter in {k}"


def test_files_match_language_list():
    files = {os.path.basename(p)[:-5] for p in glob.glob(os.path.join(ROOT, "locales", "*.json"))}
    assert files == set(i18n.CODES)


def test_web_language_list_matches_python():
    with open(os.path.join(ROOT, "web", "src", "i18n.tsx"), encoding="utf-8") as fh:
        src = fh.read()
    web = re.findall(r'code: "([^"]+)"', src)
    assert web == i18n.CODES


@pytest.mark.parametrize("name,code", [
    ("de_AT.UTF-8", "de"), ("en_US", "en-US"), ("en_AU", "en-GB"), ("zh_TW", "zh-CN"),
    ("ar_MA", "ar-MA"), ("pl_PL", "pl"), ("pt_BR", None), ("C", None),
])
def test_system_language_match(name, code):
    assert i18n.match(name) == code


def test_t_and_fallback():
    i18n.set_language("en-GB")
    assert i18n.t("set.colors") == "Colours"          # eigene Übersetzung
    assert i18n.t("set.save") == "Save"               # aus en-US
    assert i18n.t("common.depth", n=12) == "Depth 12"
    i18n.set_language("de")
    assert i18n.t("common.depth", n=12) == "Tiefe 12"


def test_figurines():
    assert i18n.fig("Nf3") == "♘f3"
    assert i18n.fig("1. e4 e5 2. Nf3 Nc6 3. Bb5") == "1. e4 e5 2. ♘f3 ♘c6 3. ♗b5"
    assert i18n.fig("exd8=Q+") == "exd8=♕+"
    assert i18n.fig("O-O") == "O-O"
