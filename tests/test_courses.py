"""Tests fuer interaktive Kurse (data/courses.json) und Fortschrittsspeicher."""
import chess
import pytest

import courses
import i18n


def test_courses_catalog_structure_and_locales():
    all_courses = courses.load()
    assert len(all_courses) >= 10
    de = i18n.table("de")
    en = i18n.table("en-US")

    course_ids = set()
    lesson_ids = set()
    mate_depths = set()

    for c in all_courses:
        assert c["id"] not in course_ids
        course_ids.add(c["id"])
        assert c["category"] in ("basics", "tactics", "patterns", "mates")
        assert c["difficulty"] in ("beginner", "intermediate", "advanced", "master")
        assert c["title_key"] in de and c["title_key"] in en
        assert c["desc_key"] in de and c["desc_key"] in en
        assert len(c["lessons"]) >= 3

        for les in c["lessons"]:
            assert les["id"] not in lesson_ids
            lesson_ids.add(les["id"])
            for field in ("title", "intro", "hint", "explanation"):
                assert les[field].get("en"), f"{les['id']}: missing {field}.en"
                assert les[field].get("de"), f"{les['id']}: missing {field}.de"
            if les.get("mate_in"):
                mate_depths.add(les["mate_in"])

    # Matt in 1 bis Matt in 9 muessen alle vertreten sein
    assert set(range(1, 10)).issubset(mate_depths)


def test_all_course_lessons_are_legal_and_valid():
    for c in courses.load():
        for les in c["lessons"]:
            board = chess.Board(les["fen"])
            assert board.is_valid(), f"{les['id']}: ungueltige FEN {les['fen']}"

            setup = les.get("setup_move")
            if setup:
                sm = chess.Move.from_uci(setup)
                assert sm in board.legal_moves, f"{les['id']}: ungueltiger setup_move {setup}"
                board.push(sm)

            moves = les["moves"]
            assert len(moves) % 2 == 1, f"{les['id']}: Zugfolge muss ungerade sein"

            for idx, uci in enumerate(moves):
                m = chess.Move.from_uci(uci)
                assert m in board.legal_moves, f"{les['id']}: illegaler Zug #{idx} ({uci}) auf {board.fen()}"
                if c["id"] == "en-passant" and idx == 0:
                    assert board.is_en_passant(m), f"{les['id']}: erster Zug ist kein En Passant"
                board.push(m)

            mate_in = les.get("mate_in")
            if mate_in:
                assert len(moves) == 2 * mate_in - 1, f"{les['id']}: falsche Zuglaenge fuer Matt in {mate_in}"
                assert board.is_checkmate(), f"{les['id']}: Endstellung ist kein Schachmatt"


def test_progress_store_persists_and_resets(tmp_path):
    path = tmp_path / "courses_progress.json"
    store = courses.ProgressStore(str(path))
    assert store.get() == []

    # Markieren und doppeltes Markieren
    assert store.mark("ep-1", True) == ["ep-1"]
    assert store.mark("ep-1", True) == ["ep-1"]
    assert store.mark("fk-1", True) == ["ep-1", "fk-1"]

    # Persistenz ueber Neustart
    reloaded = courses.ProgressStore(str(path))
    assert reloaded.get() == ["ep-1", "fk-1"]

    # Unbekannte ID ablehnen
    with pytest.raises(ValueError):
        reloaded.mark("does-not-exist", True)

    # Einzelnen Kurs zuruecksetzen
    assert reloaded.reset("en-passant") == ["fk-1"]
    assert courses.ProgressStore(str(path)).get() == ["fk-1"]

    # Alles zuruecksetzen
    assert reloaded.reset() == []
    assert courses.ProgressStore(str(path)).get() == []
