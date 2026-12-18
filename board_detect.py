"""Automatic chessboard detection and starting-position validation across monitors."""
from __future__ import annotations

import chess
import numpy as np
from PIL import Image

from vision import (
    INSET, MIN_IOU, RING, START_LAYOUT, Recognizer,
    _cells, _iou, _prep, _square_features, refine_board_rect, visual_to_square,
)


def _box_blur3(a: np.ndarray) -> np.ndarray:
    p = np.pad(a, ((1, 1), (1, 1), (0, 0)), mode="edge")
    return (
        p[:-2, :-2] + p[:-2, 1:-1] + p[:-2, 2:]
        + p[1:-1, :-2] + p[1:-1, 1:-1] + p[1:-1, 2:]
        + p[2:, :-2] + p[2:, 1:-1] + p[2:, 2:]
    ) * (1.0 / 9.0)


def _max_filter_2d(a: np.ndarray, r: int) -> np.ndarray:
    h, w = a.shape
    p = np.pad(a, ((r, r), (0, 0)), mode="constant", constant_values=-np.inf)
    v = p[r:r + h].copy()
    for d in range(1, r + 1):
        np.maximum(v, p[r - d:r - d + h], out=v)
        np.maximum(v, p[r + d:r + d + h], out=v)
    p = np.pad(v, ((0, 0), (r, r)), mode="constant", constant_values=-np.inf)
    out = p[:, r:r + w].copy()
    for d in range(1, r + 1):
        np.maximum(out, p[:, r - d:r - d + w], out=out)
        np.maximum(out, p[:, r + d:r + d + w], out=out)
    return out


def _xcorner_map(rgb: np.ndarray) -> np.ndarray:
    """Responds strongly to the 7x7 interior chessboard intersections (X-corners),
    while keeping edges, L-corners, text, and flat areas near zero."""
    h, w = rgb.shape[:2]
    sm = _box_blur3(rgb)
    out = np.zeros((h, w), dtype=np.float32)
    for d in (2, 4, 6):
        if 2 * d >= min(h, w) // 4:
            continue
        tl = sm[:-2 * d, :-2 * d]
        tr = sm[:-2 * d, 2 * d:]
        bl = sm[2 * d:, :-2 * d]
        br = sm[2 * d:, 2 * d:]
        d1 = np.abs(tl - br).mean(axis=2)
        d2 = np.abs(tr - bl).mean(axis=2)
        c1 = np.abs(tl - tr).mean(axis=2)
        c2 = np.abs(tl - bl).mean(axis=2)
        c3 = np.abs(br - tr).mean(axis=2)
        c4 = np.abs(br - bl).mean(axis=2)
        c_min = np.minimum(np.minimum(c1, c2), np.minimum(c3, c4))
        resp = np.maximum(0.0, c_min - 1.5 * np.maximum(d1, d2))
        np.maximum(out[d:-d, d:-d], resp, out=out[d:-d, d:-d])
    return out


def _nms_peaks(xmap: np.ndarray, min_score: float = 8.0, radius: int = 3,
               max_peaks: int = 300) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Extracts local maxima as subpixel centroids (ys, xs, scores)."""
    h, w = xmap.shape
    lmax = _max_filter_2d(xmap, radius)
    ys0, xs0 = np.nonzero((xmap >= min_score) & (xmap >= lmax - 1e-5))
    if not len(ys0):
        empty = np.empty(0, dtype=np.float32)
        return empty, empty, empty
    vals = xmap[ys0, xs0]
    order = np.argsort(vals)[::-1]
    if len(order) > 2500:
        order = order[:2500]

    taken = np.zeros((h, w), dtype=bool)
    out_y: list[float] = []
    out_x: list[float] = []
    out_s: list[float] = []
    for idx in order:
        y = int(ys0[idx])
        x = int(xs0[idx])
        if taken[y, x]:
            continue
        y0, y1 = max(0, y - radius), min(h, y + radius + 1)
        x0, x1 = max(0, x - radius), min(w, x + radius + 1)
        taken[y0:y1, x0:x1] = True
        patch = xmap[y0:y1, x0:x1]
        s = float(vals[idx])
        mask = patch >= s * 0.85
        py, px = np.nonzero(mask)
        wgt = patch[py, px]
        wsum = float(wgt.sum())
        cy = y0 + float((py * wgt).sum() / wsum) if wsum > 0 else float(y)
        cx = x0 + float((px * wgt).sum() / wsum) if wsum > 0 else float(x)
        out_y.append(cy)
        out_x.append(cx)
        out_s.append(s)
        if len(out_y) >= max_peaks:
            break
    return np.array(out_y, dtype=np.float32), np.array(out_x, dtype=np.float32), np.array(out_s, dtype=np.float32)


def _candidate_cell_sizes(ys: np.ndarray, xs: np.ndarray, scores: np.ndarray,
                          min_cell: int, max_cell: int, max_sizes: int = 6) -> list[float]:
    """Estimates candidate square sizes from horizontal and vertical neighbor spacings."""
    n = len(ys)
    if n < 12 or max_cell < min_cell:
        return []
    hist = np.zeros(max_cell + 3, dtype=np.float64)
    for i in range(n):
        yi, xi, si = float(ys[i]), float(xs[i]), float(scores[i])
        dx = xs - xi
        rmask = (np.abs(ys - yi) <= 3.5) & (dx >= min_cell) & (dx <= max_cell)
        r_idx = np.nonzero(rmask)[0]
        if len(r_idx):
            for j in r_idx[np.argsort(dx[r_idx])[:2]]:
                b = int(round(float(dx[j])))
                if min_cell <= b <= max_cell:
                    hist[b] += min(si, float(scores[j]))
        dy = ys - yi
        cmask = (np.abs(xs - xi) <= 3.5) & (dy >= min_cell) & (dy <= max_cell)
        c_idx = np.nonzero(cmask)[0]
        if len(c_idx):
            for j in c_idx[np.argsort(dy[c_idx])[:2]]:
                b = int(round(float(dy[j])))
                if min_cell <= b <= max_cell:
                    hist[b] += min(si, float(scores[j]))

    if hist.max() <= 0:
        return []
    sm = hist.copy()
    sm[1:-1] = 0.5 * hist[:-2] + hist[1:-1] + 0.5 * hist[2:]

    picked: list[float] = []
    for b in np.argsort(sm)[::-1]:
        if b < min_cell or b > max_cell or sm[b] <= 0:
            continue
        if any(abs(b - p) < max(3.0, p * 0.12) for p in picked):
            continue
        lo, hi = max(min_cell, int(b) - 1), min(max_cell, int(b) + 1)
        idx = np.arange(lo, hi + 1, dtype=np.float64)
        w = hist[lo:hi + 1]
        center = float((idx * w).sum() / w.sum()) if w.sum() > 0 else float(b)
        picked.append(center)
        if len(picked) >= max_sizes:
            break
    return picked


def _fit_axis(indices: np.ndarray, coords: np.ndarray, weights: np.ndarray) -> tuple[float, float] | None:
    """Weighted linear regression coords ≈ origin + index * step with outlier rejection."""
    if len(indices) < 4 or np.unique(indices).size < 3:
        return None
    idx = indices.astype(np.float64)
    val = coords.astype(np.float64)
    w = np.maximum(weights.astype(np.float64), 1e-3)
    origin, step = 0.0, 0.0
    for _ in range(2):
        wsum = w.sum()
        mx = (w * idx).sum() / wsum
        my = (w * val).sum() / wsum
        dx = idx - mx
        denom = (w * dx * dx).sum()
        if denom < 1e-6:
            return None
        step = float((w * dx * (val - my)).sum() / denom)
        origin = float(my - step * mx)
        resid = np.abs(val - (origin + step * idx))
        keep = resid <= 2.5
        if keep.sum() < 4 or np.unique(idx[keep]).size < 3 or keep.all():
            break
        idx, val, w = idx[keep], val[keep], w[keep]
    return origin, step


def _box_iou(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
    ax0, ay0, aw, ah = a
    bx0, by0, bw, bh = b
    ix0, iy0 = max(ax0, bx0), max(ay0, by0)
    ix1, iy1 = min(ax0 + aw, bx0 + bw), min(ay0 + ah, by0 + bh)
    iw, ih = max(0, ix1 - ix0), max(0, iy1 - iy0)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    return float(inter) / float(aw * ah + bw * bh - inter)


def _checkerboard_score(board_512: np.ndarray) -> tuple[float, float, int, int]:
    """Checks whether a 512x512 crop exhibits an 8x8 alternating checkerboard pattern."""
    a = INSET
    bgs = np.empty((8, 8, 3), dtype=np.float32)
    for r, c, cell in _cells(board_512):
        inner = cell[a:-a, a:-a]
        ring = np.concatenate([
            inner[:RING].reshape(-1, 3), inner[-RING:].reshape(-1, 3),
            inner[:, :RING].reshape(-1, 3), inner[:, -RING:].reshape(-1, 3),
        ])
        bgs[r, c] = np.median(ring, axis=0)

    rr, cc = np.indices((8, 8))
    even_mask = ((rr + cc) % 2) == 0
    med_even = np.median(bgs[even_mask], axis=0)
    med_odd = np.median(bgs[~even_mask], axis=0)
    contrast = float(np.linalg.norm(med_even - med_odd))
    if contrast < 18.0:
        return 0.0, contrast, 0, 0

    d_even = np.linalg.norm(bgs - med_even, axis=2)
    d_odd = np.linalg.norm(bgs - med_odd, axis=2)
    d_own = np.where(even_mask, d_even, d_odd)
    d_other = np.where(even_mask, d_odd, d_even)

    good = d_own < d_other * 0.7
    consistent_all = int(good.sum())
    consistent_mid = int(good[2:6].sum())
    med_own = float(np.median(d_own))
    if consistent_all < 56 or consistent_mid < 28 or med_own >= contrast * 0.28:
        return 0.0, contrast, consistent_all, consistent_mid

    purity = max(0.0, 1.0 - med_own / contrast)
    score = (consistent_all / 64.0) * purity * min(contrast, 120.0)
    return float(score), contrast, consistent_all, consistent_mid


def _probe_seed_lattice(xmap: np.ndarray, py: float, px: float, s: float,
                        tol: int, min_cell: int) -> tuple[float, float, float, float, float] | None:
    sh, sw = xmap.shape
    g_val = np.zeros((13, 13), dtype=np.float32)
    g_y = np.zeros((13, 13), dtype=np.float32)
    g_x = np.zeros((13, 13), dtype=np.float32)
    for m in range(-6, 7):
        gy = int(round(py + m * s))
        if gy < -tol or gy >= sh + tol:
            continue
        y0, y1 = max(0, gy - tol), min(sh, gy + tol + 1)
        for k in range(-6, 7):
            gx = int(round(px + k * s))
            if gx < -tol or gx >= sw + tol:
                continue
            x0, x1 = max(0, gx - tol), min(sw, gx + tol + 1)
            patch = xmap[y0:y1, x0:x1]
            if not patch.size:
                continue
            flat = int(np.argmax(patch))
            val = float(patch.ravel()[flat])
            if val >= 8.0:
                ry, rx = divmod(flat, patch.shape[1])
                g_val[m + 6, k + 6] = val
                g_y[m + 6, k + 6] = float(y0 + ry)
                g_x[m + 6, k + 6] = float(x0 + rx)

    active = g_val >= 8.0
    best_sub: tuple[int, int] | None = None
    best_key = (0, 0.0)
    for m0 in range(7):
        for k0 in range(7):
            cnt = int(active[m0:m0 + 7, k0:k0 + 7].sum())
            if cnt < 20:
                continue
            vsum = float(g_val[m0:m0 + 7, k0:k0 + 7].sum())
            if (cnt, vsum) > best_key:
                best_key = (cnt, vsum)
                best_sub = (m0, k0)
    if best_sub is None:
        return None

    m0, k0 = best_sub
    rr, cc = np.nonzero(active[m0:m0 + 7, k0:k0 + 7])
    w_pts = g_val[m0:m0 + 7, k0:k0 + 7][rr, cc]
    fx = _fit_axis(cc, g_x[m0:m0 + 7, k0:k0 + 7][rr, cc], w_pts)
    fy = _fit_axis(rr, g_y[m0:m0 + 7, k0:k0 + 7][rr, cc], w_pts)
    if fx is None or fy is None:
        return None
    x1_f, sx = fx
    y1_f, sy = fy
    if sx < min_cell * 0.85 or sy < min_cell * 0.85 or not (0.88 <= sx / sy <= 1.12):
        return None
    dl, dt, dw, dh = x1_f - sx, y1_f - sy, 8.0 * sx, 8.0 * sy
    if dl < -sx * 0.35 or dt < -sy * 0.35 or dl + dw > sw + sx * 0.35 or dt + dh > sh + sy * 0.35:
        return None
    return dl, dt, dw, dh, best_key[1]


def detect_boards(screen_rgb: np.ndarray, *, min_board_px: int = 160,
                  max_candidates: int = 10) -> list[tuple[int, int, int, int, float]]:
    """Finds candidate chessboards in a monitor screenshot as [(left, top, width, height, score), ...]."""
    h_full, w_full = screen_rgb.shape[:2]
    if h_full < min_board_px or w_full < min_board_px:
        return []

    scale = min(1.0, 960.0 / float(max(h_full, w_full)))
    sw = max(1, int(round(w_full * scale)))
    sh = max(1, int(round(h_full * scale)))
    if scale < 1.0:
        small = np.asarray(
            Image.fromarray(screen_rgb[..., :3]).resize((sw, sh), Image.Resampling.BILINEAR),
            dtype=np.float32,
        )
    else:
        small = screen_rgb[..., :3].astype(np.float32)

    xmap = _xcorner_map(small)
    ys, xs, scores = _nms_peaks(xmap, min_score=8.0, radius=3, max_peaks=300)
    if len(ys) < 16:
        return []

    min_cell = max(10, int(round(min_board_px * scale / 8.0)))
    max_cell = int(min(sh, sw) // 8) + 1
    sizes = _candidate_cell_sizes(ys, xs, scores, min_cell, max_cell, max_sizes=6)
    if not sizes:
        return []

    raw_boxes: list[tuple[int, int, int, int, float]] = []
    for s in sizes:
        tol = max(3, int(round(s * 0.14)))
        claimed = np.zeros(len(ys), dtype=bool)
        for seed_i in range(min(len(ys), 80)):
            if claimed[seed_i]:
                continue
            hit = _probe_seed_lattice(xmap, float(ys[seed_i]), float(xs[seed_i]), s, tol, min_cell)
            if hit is None:
                continue
            dl, dt, dw, dh, vsum = hit
            claimed |= (xs >= dl - tol) & (xs <= dl + dw + tol) & (ys >= dt - tol) & (ys <= dt + dh + tol)
            left = max(0, int(round(dl / scale)))
            top = max(0, int(round(dt / scale)))
            w_px = min(w_full, int(round((dl + dw) / scale))) - left
            h_px = min(h_full, int(round((dt + dh) / scale))) - top
            if w_px >= min_board_px and h_px >= min_board_px:
                raw_boxes.append((left, top, w_px, h_px, vsum))

    if not raw_boxes:
        return []

    raw_boxes.sort(key=lambda item: item[4], reverse=True)
    dedup: list[tuple[int, int, int, int]] = []
    for left, top, w_px, h_px, _ in raw_boxes:
        box = (left, top, w_px, h_px)
        if any(_box_iou(box, prev) > 0.6 for prev in dedup):
            continue
        dedup.append(box)
        if len(dedup) >= max_candidates:
            break

    verified: list[tuple[int, int, int, int, float]] = []
    for left, top, w_px, h_px in dedup:
        search = max(12, min(28, int(round(w_px * 0.03))))
        nl, nt, nw, nh = refine_board_rect(screen_rgb, left, top, w_px, h_px, search=search)
        if nw < min_board_px or nh < min_board_px or not (0.90 <= nw / nh <= 1.10):
            continue
        if nl < 0 or nt < 0 or nl + nw > w_full or nt + nh > h_full:
            continue
        cb_score, _, _, _ = _checkerboard_score(_prep(screen_rgb[nt:nt + nh, nl:nl + nw]))
        if cb_score <= 0.0:
            continue
        box = (nl, nt, nw, nh)
        if any(_box_iou(box, (x[0], x[1], x[2], x[3])) > 0.65 for x in verified):
            continue
        verified.append((nl, nt, nw, nh, cb_score))

    verified.sort(key=lambda item: item[4], reverse=True)
    return verified


def _median_pawn_iou(sils: list[np.ndarray]) -> float:
    ious = [_iou(sils[i], sils[j]) for i in range(len(sils)) for j in range(i + 1, len(sils))]
    return float(np.median(ious)) if ious else 0.0


def validate_start_position(
    board_rgb: np.ndarray,
    fg_threshold: float = 30.0,
) -> tuple[Recognizer, bool, float] | None:
    """Strictly validates that board_rgb shows a chessboard in the starting position."""
    board = _prep(board_rgb)
    cb_score, _, _, _ = _checkerboard_score(board)
    if cb_score <= 0.0:
        return None

    feats = {(r, c): _square_features(cell, fg_threshold) for r, c, cell in _cells(board)}
    top_lum = float(np.mean([feats[(r, c)][2] for r in (0, 1) for c in range(8)]))
    bot_lum = float(np.mean([feats[(r, c)][2] for r in (6, 7) for c in range(8)]))
    if abs(bot_lum - top_lum) < 18.0:
        return None
    white_bottom = bot_lum > top_lum

    templates: list[np.ndarray] = []
    labels: list[str] = []
    white_l: list[float] = []
    black_l: list[float] = []
    piece_fracs: list[float] = []
    empty_fracs: list[float] = []
    for r in range(8):
        for c in range(8):
            code = START_LAYOUT[r][c] if white_bottom else START_LAYOUT[7 - r][7 - c]
            sil, frac, lum = feats[(r, c)]
            if code is None:
                empty_fracs.append(frac)
                continue
            if frac < 0.02:
                return None
            templates.append(sil)
            labels.append(code.lower())
            piece_fracs.append(frac)
            (white_l if code.isupper() else black_l).append(lum)

    min_piece = min(piece_fracs)
    max_empty = max(empty_fracs)
    if max_empty >= 0.08 or max_empty >= min_piece * 0.65:
        return None

    top_pawns = [feats[(1, c)][0] for c in range(1, 7)]
    bot_pawns = [feats[(6, c)][0] for c in range(1, 7)]
    if _median_pawn_iou(top_pawns) < 0.60 or _median_pawn_iou(bot_pawns) < 0.60:
        return None

    color_thr = float((np.mean(white_l) + np.mean(black_l)) / 2.0)
    empty_frac = float(max(max_empty * 1.5, min_piece * 0.35))
    rec = Recognizer(np.array(templates), labels, color_thr, empty_frac, fg_threshold)

    expected = chess.Board().piece_map()
    matched = 0
    for r in range(8):
        for c in range(8):
            sil, frac, lum = feats[(r, c)]
            sq = visual_to_square(r, c, white_bottom)
            if frac < rec.empty_fraction:
                if sq in expected:
                    return None
                continue
            scores = [_iou(sil, tmpl) for tmpl in rec.templates]
            best = int(np.argmax(scores))
            if scores[best] < MIN_IOU or sq not in expected:
                return None
            ptype = chess.PIECE_SYMBOLS.index(rec.labels[best])
            color = lum > rec.color_threshold
            if expected[sq] == chess.Piece(ptype, color):
                matched += 1

    if matched < 30:
        return None
    return rec, bool(white_bottom), float(matched * 1000.0 + cb_score)


def detect_start_board(
    screen_rgb: np.ndarray,
    fg_threshold: float = 30.0,
    *,
    min_board_px: int = 160,
) -> tuple[tuple[int, int, int, int], Recognizer, bool, float] | None:
    """Detects a chessboard in the starting position on a single screenshot."""
    best = None
    best_rank = (-1.0, -1)
    for nl, nt, nw, nh, _ in detect_boards(screen_rgb, min_board_px=min_board_px):
        res = validate_start_position(screen_rgb[nt:nt + nh, nl:nl + nw], fg_threshold)
        if res is None:
            continue
        rec, white_bottom, quality = res
        rank = (quality, nw * nh)
        if rank > best_rank:
            best_rank = rank
            best = ((nl, nt, nw, nh), rec, white_bottom, quality)
    return best


def detect_start_board_across_monitors(
    captures: list[tuple[int, dict, np.ndarray]],
    fg_threshold: float = 30.0,
    *,
    min_board_px: int = 160,
) -> tuple[int, dict, tuple[int, int, int, int], Recognizer, bool] | None:
    """Searches all monitor screenshots for a chessboard in the starting position."""
    best = None
    best_rank = (-1.0, -1)
    for mon_idx, mon, shot in captures:
        hit = detect_start_board(shot, fg_threshold, min_board_px=min_board_px)
        if hit is None:
            continue
        rect, rec, white_bottom, quality = hit
        rank = (quality, rect[2] * rect[3])
        if rank > best_rank:
            best_rank = rank
            best = (mon_idx, mon, rect, rec, white_bottom)
    return best
