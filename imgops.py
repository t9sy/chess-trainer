"""Kleine Bildoperationen auf Binaermasken (Ersatz fuer scipy.ndimage, damit die exe klein bleibt).
Semantik wie ndimage mit Standard-Struktur (4er-Nachbarschaft, Rand = 0)."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw


def sobel(a: np.ndarray, axis: int) -> np.ndarray:
    p = np.pad(a, 1, mode="symmetric")
    if axis == 0:
        d = p[2:, :] - p[:-2, :]
        return d[:, :-2] + 2 * d[:, 1:-1] + d[:, 2:]
    d = p[:, 2:] - p[:, :-2]
    return d[:-2, :] + 2 * d[1:-1, :] + d[2:, :]


def dilate(a: np.ndarray, iterations: int = 1) -> np.ndarray:
    for _ in range(iterations):
        b = a.copy()
        b[1:] |= a[:-1]
        b[:-1] |= a[1:]
        b[:, 1:] |= a[:, :-1]
        b[:, :-1] |= a[:, 1:]
        a = b
    return a


def erode(a: np.ndarray, iterations: int = 1) -> np.ndarray:
    for _ in range(iterations):
        p = np.pad(a, 1, constant_values=False)
        a = p[1:-1, 1:-1] & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    return a


def closing(a: np.ndarray, iterations: int = 1) -> np.ndarray:
    return erode(dilate(a, iterations), iterations)


def fill_holes(a: np.ndarray) -> np.ndarray:
    """Hintergrund, der nicht mit dem Rand verbunden ist, wird Vordergrund."""
    img = Image.fromarray(np.pad(a, 1).astype(np.uint8) * 255, "L").copy()  # copy: sonst schreibgeschuetzt
    ImageDraw.floodfill(img, (0, 0), 128, thresh=0)
    return (np.asarray(img) != 128)[1:-1, 1:-1]


def largest_component(a: np.ndarray, max_components: int = 250) -> np.ndarray:
    if not a.any():
        return a
    img = Image.fromarray(a.astype(np.uint8) * 255, "L").copy()
    label = 0
    while label < max_components:
        arr = np.asarray(img)
        seeds = np.argwhere(arr == 255)
        if not len(seeds):
            break
        label += 1
        y, x = seeds[0]
        ImageDraw.floodfill(img, (int(x), int(y)), label, thresh=0)
    arr = np.asarray(img)
    if label <= 1:
        return arr > 0
    counts = np.bincount(arr.ravel(), minlength=256)
    counts[0] = 0
    counts[255] = 0          # nicht mehr beschriftete Reste (nur bei extrem vielen Komponenten)
    return arr == int(np.argmax(counts))


def shift(a: np.ndarray, dy: float, dx: float) -> np.ndarray:
    dy, dx = int(round(dy)), int(round(dx))
    out = np.zeros_like(a)
    h, w = a.shape
    ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
    xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
    out[yd, xd] = a[ys, xs]
    return out
