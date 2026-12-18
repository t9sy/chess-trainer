"""Der Tracker rekonstruiert Züge allein aus aufeinanderfolgenden Stellungsbildern."""
import chess

from tracker import GameTracker


def test_follows_game_with_castling_and_capture():
    sans = ["e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "O-O", "Nf6", "d3", "d6", "Bg5", "h6", "Bxf6", "Qxf6"]
    ref = chess.Board()
    tr = GameTracker()
    b0 = tr.update(ref.piece_map())
    assert b0 is not None
    b = b0
    for san in sans:
        ref.push_san(san)
        b_next = tr.update(ref.piece_map())
        assert b_next is not None and b_next is b0
        b = b_next
        assert b.board_fen() == ref.board_fen()
        assert b.turn == ref.turn
    assert [m.uci() for m in b.move_stack] == [m.uci() for m in ref.move_stack]


def test_same_position_is_ignored():
    tr = GameTracker()
    b0 = chess.Board()
    tr.update(b0.piece_map())
    b0.push_san("d4")
    first = tr.update(b0.piece_map())
    again = tr.update(b0.piece_map())
    assert first is not None and again is not None
    assert len(again.move_stack) == len(first.move_stack) == 1


def test_dragged_piece_does_not_split_game():
    """Wenn der Spieler eine Figur hochhebt und mehrere Sekunden haelt, darf die Partie nicht abreissen."""
    ref = chess.Board()
    tr = GameTracker()
    b0 = tr.update(ref.piece_map())
    assert b0 is not None
    for san in ["e4", "e5", "Nf3", "Nc6"]:
        ref.push_san(san)
        assert tr.update(ref.piece_map()) is b0

    # Weiss hebt Laeufer auf f1 hoch und haelt ihn 15 Frames lang
    lifted = ref.piece_map()
    del lifted[chess.F1]
    for _ in range(15):
        b = tr.update(lifted)
        assert b is not None and b is b0
        assert len(b.move_stack) == 4

    # Laeufer wird auf c4 abgesetzt
    ref.push_san("Bc4")
    b = tr.update(ref.piece_map())
    assert b is not None and b is b0
    assert [m.uci() for m in b.move_stack] == [m.uci() for m in ref.move_stack]


def test_sliding_animation_mid_square_self_corrects():
    """Gleit-Animation (z.B. Turm b2->b6 wird kurz auf b4 gesehen) korrigiert sich ohne Split."""
    start = chess.Board("2k5/8/5B2/2p2P2/P2R3p/5K1P/1r6/8 w - - 0 1")
    tr = GameTracker()
    b0 = tr.update(start.piece_map())
    assert b0 is not None

    ref = start.copy()
    for san in ["Rd8+", "Kc7", "Rh8"]:
        ref.push_san(san)
        assert tr.update(ref.piece_map()) is b0

    # Zwischenbild waehrend der Animation: Turm kurz auf b4 (legal!)
    mid = ref.copy()
    mid.push_san("Rb4")
    assert tr.update(mid.piece_map()) is b0
    assert b0.move_stack[-1].uci() == "b2b4"

    # Echtes Zielfeld: Turm landet auf b6 -> Tracker korrigiert b2b4 -> b2b6 im selben Board
    ref.push_san("Rb6")
    b = tr.update(ref.piece_map())
    assert b is not None and b is b0
    assert [m.uci() for m in b.move_stack] == [m.uci() for m in ref.move_stack]
    assert b.turn == chess.WHITE


def test_fast_three_ply_sequence_does_not_split():
    """3 schnelle Halbzuege (z.B. Premove + Bot-Antwort) zwischen zwei Scans bleiben eine Partie."""
    ref = chess.Board()
    tr = GameTracker()
    b0 = tr.update(ref.piece_map())
    assert b0 is not None
    for san in ["e4", "e5"]:
        ref.push_san(san)
        assert tr.update(ref.piece_map()) is b0

    # 3 Halbzuege ohne Zwischenbild
    for san in ["Nf3", "Nc6", "Bc4"]:
        ref.push_san(san)
    b = tr.update(ref.piece_map())
    assert b is not None and b is b0
    assert len(b.move_stack) == 5
    assert b.board_fen() == ref.board_fen()
    assert b.turn == ref.turn


def test_transient_multi_square_glitch_does_not_split():
    """Mehrere verrauschte Frames (z.B. Popup/Tooltip) spalten die Partie nicht."""
    ref = chess.Board()
    tr = GameTracker(reset_confirm=8)
    b0 = tr.update(ref.piece_map())
    assert b0 is not None
    for san in ["d4", "d5", "c4", "e6"]:
        ref.push_san(san)
        assert tr.update(ref.piece_map()) is b0

    # 5 Frames lang fehlen 3 Figuren gleichzeitig (z.B. Dialogfenster ueber dem Brett)
    glitch = ref.piece_map()
    for sq in (chess.D4, chess.D5, chess.C4):
        del glitch[sq]
    for _ in range(5):
        assert tr.update(glitch) is b0

    # Brett wieder sichtbar + naechster Zug
    ref.push_san("Nc3")
    b = tr.update(ref.piece_map())
    assert b is not None and b is b0
    assert [m.uci() for m in b.move_stack] == [m.uci() for m in ref.move_stack]


def test_scrolling_back_in_move_history_does_not_split():
    """Zurueckblaettern in der Zugliste waehrend der Partie spaltet die Partie nicht."""
    ref = chess.Board()
    tr = GameTracker()
    b0 = tr.update(ref.piece_map())
    assert b0 is not None
    snaps = [ref.piece_map()]
    for san in ["e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "c3", "Nf6"]:
        ref.push_san(san)
        snaps.append(ref.piece_map())
        assert tr.update(ref.piece_map()) is b0

    # Nutzer blaettert mehrere Zuege zurueck und springt wieder ans Ende
    for idx in (7, 5, 3, 2, 1):
        assert tr.update(snaps[idx]) is b0
    assert len(b0.move_stack) == 8

    # Danach geht die Partie normal weiter
    ref.push_san("d4")
    b = tr.update(ref.piece_map())
    assert b is not None and b is b0
    assert len(b.move_stack) == 9


def test_new_game_starting_position_resets_after_confirmation():
    ref = chess.Board()
    tr = GameTracker(start_confirm=2)
    b0 = tr.update(ref.piece_map())
    for san in ["e4", "e5", "Nf3", "Nc6"]:
        ref.push_san(san)
        tr.update(ref.piece_map())

    start_map = chess.Board().piece_map()
    # 1 Frame Grundstellung -> noch nicht zuruecksetzen
    assert tr.update(start_map) is b0
    # 2. Frame bestaetigt -> neue Partie
    b1 = tr.update(start_map)
    assert b1 is not None and b1 is not b0
    assert len(b1.move_stack) == 0


def test_confirmed_jump_to_different_game_resets():
    ref = chess.Board()
    tr = GameTracker(reset_confirm=4)
    b0 = tr.update(ref.piece_map())
    for san in ["e4", "e5", "Nf3", "Nc6"]:
        ref.push_san(san)
        tr.update(ref.piece_map())

    other = chess.Board("8/5k2/3p4/1p1Pp2p/pP2Pp1P/P4P1K/8/8 w - - 0 1")
    for _ in range(3):
        assert tr.update(other.piece_map()) is b0
    b1 = tr.update(other.piece_map())
    assert b1 is not None and b1 is not b0
    assert b1.board_fen() == other.board_fen()
