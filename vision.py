"""Brett- und Figurenerkennung aus einem Screenshot des Bretts.

Idee:
  1. Brett-Ausschnitt auf 512x512 skalieren -> 64 Felder a 64x64 px.
  2. Pro Feld die Hintergrundfarbe aus dem Feldrand schaetzen (Median).
     Dadurch sind Highlights (letzter Zug, Auswahl) egal.
  3. Pixel, die deutlich vom Hintergrund abweichen = Vordergrund.
     Loecher fuellen -> Silhouette der Figur (unabhaengig von Figurfarbe).
  4. Silhouette per IoU mit Templates vergleichen (aus der Startstellung gelernt)
     -> Figurentyp.  Mittlere Helligkeit innerhalb der Silhouette -> Farbe.
"""
from __future__ import annotations

import numpy as np
from PIL import Image
import imgops
import chess

BOARD_PX = 512
SQ = BOARD_PX // 8
MASK = 32          # Aufloesung der Silhouetten-Templates
RING = 3           # Breite des Rings fuer Hintergrundschaetzung
INSET = 3          # Ring liegt so weit innen (toleriert ungenaue Brettgrenzen)
MIN_IOU = 0.45     # darunter -> leer (z.B. Zug-Punkte, Pfeile)

# Startstellung in Bildkoordinaten (Zeile 0 = oben), Weiss unten
_BACK = "rnbqkbnr"
START_LAYOUT = [
    [c for c in _BACK],          # schwarz
    ["p"] * 8,
    [None] * 8, [None] * 8, [None] * 8, [None] * 8,
    ["P"] * 8,
    [c.upper() for c in _BACK],  # weiss
]


def _prep(board_rgb: np.ndarray) -> np.ndarray:
    img = Image.fromarray(board_rgb[..., :3]).resize((BOARD_PX, BOARD_PX), Image.BILINEAR)
    return np.asarray(img).astype(np.float32)


def _cells(board: np.ndarray):
    for r in range(8):
        for c in range(8):
            yield r, c, board[r * SQ:(r + 1) * SQ, c * SQ:(c + 1) * SQ]


def _square_features(cell: np.ndarray, fg_threshold: float):
    """-> (silhouette 32x32 bool, foreground fraction, mean luminance in silhouette)"""
    a, b = INSET, INSET + RING
    inner = cell[a:-a, a:-a]
    ring = np.concatenate([
        inner[:RING].reshape(-1, 3), inner[-RING:].reshape(-1, 3),
        inner[:, :RING].reshape(-1, 3), inner[:, -RING:].reshape(-1, 3),
    ])
    bg = np.median(ring, axis=0)
    dist = np.sqrt(((cell - bg) ** 2).sum(axis=2))
    fg = dist > fg_threshold
    # Kanten: weiche Verlaeufe (z.B. rote Schach-Markierung) erzeugen keine
    lum0 = cell @ np.array([0.299, 0.587, 0.114], np.float32)
    edges = np.hypot(imgops.sobel(lum0, 0), imgops.sobel(lum0, 1)) > fg_threshold * 3
    # Vordergrund nur dort, wo auch Kanten in der Naehe sind
    fg &= imgops.dilate(edges, iterations=2)
    fg |= edges
    fg[:b] = fg[-b:] = False
    fg[:, :b] = fg[:, -b:] = False
    fg = imgops.closing(fg, iterations=1)
    sil = imgops.fill_holes(fg)
    # nur die groesste zusammenhaengende Komponente (Koordinaten-Labels weg)
    sil = imgops.largest_component(sil)
    frac = float(sil.mean())
    if frac == 0:
        return np.zeros((MASK, MASK), bool), 0.0, 0.0
    mean_lum = float(lum0[sil].mean())
    # Silhouette zentrieren (nur Verschiebung) -> robust gegen ungenaue Brettgrenzen
    ys, xs = np.nonzero(sil)
    cy, cx = (ys.min() + ys.max()) / 2, (xs.min() + xs.max()) / 2
    h, w = sil.shape
    sil = imgops.shift(sil, h / 2 - cy, w / 2 - cx)
    small = np.asarray(Image.fromarray((sil * 255).astype(np.uint8)).resize((MASK, MASK), Image.BILINEAR)) > 127
    return small, frac, mean_lum


def _iou(a: np.ndarray, b: np.ndarray) -> float:
    u = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / u) if u else 0.0


class Recognizer:
    def __init__(self, templates: np.ndarray, labels: list[str], color_threshold: float,
                 empty_fraction: float, fg_threshold: float):
        self.templates = templates          # (N, 32, 32) bool
        self.labels = labels                # Figurentyp je Template: "p","n",...
        self.color_threshold = color_threshold
        self.empty_fraction = empty_fraction
        self.fg_threshold = fg_threshold

    # ---------- Kalibrierung ----------
    @classmethod
    def from_start_position(cls, board_rgb: np.ndarray, fg_threshold: float = 30.0):
        """Lernt Templates aus einem Screenshot der Grundstellung.
        Gibt (recognizer, white_bottom) zurueck."""
        board = _prep(board_rgb)
        feats = {(r, c): _square_features(cell, fg_threshold) for r, c, cell in _cells(board)}

        top_lum = np.mean([feats[(r, c)][2] for r in (0, 1) for c in range(8)])
        bot_lum = np.mean([feats[(r, c)][2] for r in (6, 7) for c in range(8)])
        white_bottom = bot_lum > top_lum

        templates, labels, white_l, black_l, piece_fracs, empty_fracs = [], [], [], [], [], []
        for r in range(8):
            for c in range(8):
                code = START_LAYOUT[r][c] if white_bottom else START_LAYOUT[7 - r][7 - c]
                sil, frac, lum = feats[(r, c)]
                if code is None:
                    empty_fracs.append(frac)
                    continue
                if frac < 0.02:
                    from i18n import t
                    raise ValueError(t("cal.no_piece"))
                templates.append(sil)
                labels.append(code.lower())
                piece_fracs.append(frac)
                (white_l if code.isupper() else black_l).append(lum)

        color_thr = (np.mean(white_l) + np.mean(black_l)) / 2
        empty_frac = max(max(empty_fracs) * 1.5, min(piece_fracs) * 0.35)
        return cls(np.array(templates), labels, float(color_thr), float(empty_frac), fg_threshold), bool(white_bottom)

    # ---------- Speichern / Laden ----------
    def save(self, path: str):
        np.savez_compressed(path, templates=self.templates, labels=np.array(self.labels),
                            meta=np.array([self.color_threshold, self.empty_fraction, self.fg_threshold]))

    @classmethod
    def load(cls, path: str):
        d = np.load(path)
        m = d["meta"]
        return cls(d["templates"], [str(x) for x in d["labels"]], float(m[0]), float(m[1]), float(m[2]))

    # ---------- Erkennung ----------
    def recognize(self, board_rgb: np.ndarray, white_bottom: bool) -> dict[int, chess.Piece]:
        board = _prep(board_rgb)
        out: dict[int, chess.Piece] = {}
        for r, c, cell in _cells(board):
            sil, frac, lum = _square_features(cell, self.fg_threshold)
            if frac < self.empty_fraction:
                continue
            scores = [_iou(sil, t) for t in self.templates]
            best = int(np.argmax(scores))
            if scores[best] < MIN_IOU:
                continue
            ptype = chess.PIECE_SYMBOLS.index(self.labels[best])
            color = lum > self.color_threshold
            out[visual_to_square(r, c, white_bottom)] = chess.Piece(ptype, color)
        return out


def visual_to_square(row: int, col: int, white_bottom: bool) -> int:
    return chess.square(col, 7 - row) if white_bottom else chess.square(7 - col, row)


def square_to_visual(sq: int, white_bottom: bool) -> tuple[int, int]:
    f, rk = chess.square_file(sq), chess.square_rank(sq)
    return (7 - rk, f) if white_bottom else (rk, 7 - f)


def refine_board_rect(screen_rgb: np.ndarray, left: int, top: int, width: int, height: int,
                      search: int = 12) -> tuple[int, int, int, int]:
    """Rastet ein grob markiertes Rechteck auf das exakte 8x8-Raster ein.
    Sucht Startkante und Feldgroesse, bei denen die Kanten zwischen hellen und
    dunklen Feldern am staerksten auf die Rasterlinien fallen."""
    lum = screen_rgb[..., :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    H, W = lum.shape

    def axis(start, size, profile_fn):
        best, best_score = (start, size), -1.0
        for cell10 in range(int((size - search) * 10 / 8), int((size + search) * 10 / 8) + 1):
            cell = cell10 / 10
            for s0 in range(start - search, start + search + 1):
                pos = [int(round(s0 + k * cell)) for k in range(9)]
                if pos[0] < 1 or pos[-1] >= profile_fn.size - 1:
                    continue
                score = sum(profile_fn[p] for p in pos[1:-1])  # innere Linien
                if score > best_score:
                    best_score, best = score, (s0, int(round(cell * 8)))
        return best

    y0, y1 = max(0, top), min(H, top + height)
    x0, x1 = max(0, left), min(W, left + width)
    col_profile = np.abs(np.diff(lum[y0:y1], axis=1)).mean(axis=0)
    col_profile = np.concatenate([np.zeros(1), col_profile])   # Index = x
    row_profile = np.abs(np.diff(lum[:, x0:x1], axis=0)).mean(axis=1)
    row_profile = np.concatenate([np.zeros(1), row_profile])   # Index = y
    nl, nw = axis(left, width, col_profile)
    nt, nh = axis(top, height, row_profile)
    return nl, nt, nw, nh
