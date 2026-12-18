"""Liest Spielernamen direkt ueber und unter dem Brett per Windows-OCR (ohne Zusatzpakete).

Auf chess.com (und vielen anderen Seiten) stehen die Spielerleisten unmittelbar ueber
und unter dem Brett: [Avatar] [Titel?] [Benutzername] [(Wertung)] ... [Uhr].
Auf Nicht-Windows-Systemen oder wenn kein OCR-Sprachpaket installiert ist, gibt das
Modul sauber (None, None) zurueck und der Recorder nutzt die bisherigen Platzhalter.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageOps

OCR_SCALE = 3
OCR_PAD = 16

_TITLES = frozenset({
    "GM", "IM", "FM", "CM", "NM", "WGM", "WIM", "WFM", "WCM", "WNM",
    "AGM", "AIM", "AFM", "ACM", "LM", "BOT",
})
_IGNORE_NAMES = frozenset({
    "opponent", "player", "white", "black", "play", "new game", "resign",
    "draw", "abort", "rematch", "analysis", "review", "chess.com", "lichess",
    "gegner", "spieler", "weiss", "weiß", "schwarz",
})

_CLOCK_RE = re.compile(r"^\d{1,2}:\d{2}(?:[.:]\d+)?$")
_MATERIAL_RE = re.compile(r"^[+\-−]\d+$")
_RATING_RE = re.compile(r"^[\(\[]?\d{3,4}\??[\)\]]?$")
_TRAILING_RATING_RE = re.compile(r"\s*[\(\[]\d{3,4}\??[\)\]]\s*$")
_URL_RE = re.compile(r"(?:https?://|www\.|\.com\b|\.org\b|/play\b)", re.IGNORECASE)
_STRIP_EDGES = " \t\r\n.,:;•|[](){}<>\"'`~!?/\\"

_PS_OCR_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
Function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}
[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime] | Out-Null
$ocr = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($null -eq $ocr) { exit 2 }
$paths = [Console]::In.ReadToEnd() -split "`r?`n" | Where-Object { $_ -ne '' }
$out = @()
foreach ($p in $paths) {
    $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($p)) ([Windows.Storage.StorageFile])
    $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $res = Await ($ocr.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    $lines = @()
    foreach ($ln in $res.Lines) {
        $words = @()
        foreach ($w in $ln.Words) {
            $r = $w.BoundingRect
            $words += @{ t = $w.Text; x = [math]::Round($r.X, 1); y = [math]::Round($r.Y, 1); w = [math]::Round($r.Width, 1); h = [math]::Round($r.Height, 1) }
        }
        $lines += @{ text = $ln.Text; words = $words }
    }
    $out += ,@($lines)
    $stream.Dispose()
}
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
ConvertTo-Json -Compress -Depth 6 $out
"""


def strip_rects(board: dict, bounds: dict | None = None) -> tuple[dict | None, dict | None]:
    """Berechnet die Ausschnitte ueber (oben) und unter (unten) dem kalibrierten Brett."""
    left, top, width, height = int(board["left"]), int(board["top"]), int(board["width"]), int(board["height"])
    strip_h = max(44, min(68, int(round(height * 0.07))))
    strip_w = max(120, int(round(width * 0.78)))

    if bounds:
        min_x = int(bounds["left"])
        min_y = int(bounds["top"])
        max_x = min_x + int(bounds["width"])
        max_y = min_y + int(bounds["height"])
    else:
        min_x, min_y = min(0, left), min(0, top - strip_h)
        max_x, max_y = left + width + 1000, top + height + strip_h + 1000

    def clamp(x0: int, y0: int, x1: int, y1: int) -> dict | None:
        x0, y0 = max(min_x, x0), max(min_y, y0)
        x1, y1 = min(max_x, x1), min(max_y, y1)
        if x1 - x0 < 60 or y1 - y0 < 20:
            return None
        return {"left": x0, "top": y0, "width": x1 - x0, "height": y1 - y0}

    top_rect = clamp(left, top - strip_h, left + strip_w, top)
    bot_rect = clamp(left, top + height, left + strip_w, top + height + strip_h)
    return top_rect, bot_rect


def preprocess_strip(rgb: np.ndarray) -> Image.Image:
    """Bereitet eine Spielerleiste fuer OCR vor (Graustufen, Dunkelmodus invertieren, 3x skalieren)."""
    img = Image.fromarray(rgb[..., :3]).convert("L")
    if float(np.median(np.asarray(img))) < 128.0:
        img = ImageOps.invert(img)
    up = img.resize((img.width * OCR_SCALE, img.height * OCR_SCALE), Image.Resampling.BICUBIC)
    return ImageOps.expand(up, border=OCR_PAD, fill=255)


def _unscale_lines(raw_lines: list[dict]) -> list[dict]:
    out = []
    for ln in raw_lines or []:
        words = []
        for w in ln.get("words") or []:
            words.append({
                "t": str(w.get("t", "")),
                "x": (float(w.get("x", 0)) - OCR_PAD) / OCR_SCALE,
                "y": (float(w.get("y", 0)) - OCR_PAD) / OCR_SCALE,
                "w": float(w.get("w", 0)) / OCR_SCALE,
                "h": float(w.get("h", 0)) / OCR_SCALE,
            })
        out.append({"text": str(ln.get("text", "")), "words": words})
    return out


def ocr_images(images: list[Image.Image], timeout: float = 8.0) -> list[list[dict]]:
    """Fuehrt Windows-OCR auf einer Liste vorbereiteter Bilder in einem Aufruf aus."""
    if sys.platform != "win32" or not images:
        return [[] for _ in images]
    paths: list[str] = []
    try:
        for img in images:
            fd, path = tempfile.mkstemp(prefix="ct_ocr_", suffix=".png")
            os.close(fd)
            img.save(path)
            paths.append(path)
        kwargs: dict = {
            "input": "\n".join(paths),
            "capture_output": True,
            "text": True,
            "encoding": "utf-8",
            "timeout": timeout,
        }
        if hasattr(subprocess, "CREATE_NO_WINDOW"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", _PS_OCR_SCRIPT],
            **kwargs,
        )
        if res.returncode != 0 or not res.stdout.strip():
            return [[] for _ in images]
        data = json.loads(res.stdout)
        # PowerShell ConvertTo-Json entpackt 1-elementige Arrays manchmal
        if len(images) == 1 and isinstance(data, list) and (not data or isinstance(data[0], dict)):
            data = [data]
        if not isinstance(data, list) or len(data) != len(images):
            return [[] for _ in images]
        return [_unscale_lines(item) for item in data]
    except Exception:
        return [[] for _ in images]
    finally:
        for p in paths:
            try:
                os.remove(p)
            except OSError:
                pass


def _is_stop_token(tok: str) -> bool:
    return bool(_CLOCK_RE.match(tok) or _MATERIAL_RE.match(tok) or _RATING_RE.match(tok))


def _clean_candidate(name: str) -> str | None:
    name = _TRAILING_RATING_RE.sub("", name).strip(_STRIP_EDGES)
    name = re.sub(r"\s+", " ", name)
    if not (2 <= len(name) <= 32):
        return None
    if _URL_RE.search(name):
        return None
    if _is_stop_token(name):
        return None
    if sum(ch.isalnum() for ch in name) < 2:
        return None
    if not any(ch.isalpha() for ch in name):
        return None
    if name.lower() in _IGNORE_NAMES:
        return None
    return name


def _extract_row_name(words: list[dict], strip_h: int) -> str | None:
    if not words:
        return None
    words = sorted(words, key=lambda w: w["x"])
    # Avatar-Artefakte ganz links ausblenden, falls rechts daneben echter Text steht
    avatar_x = strip_h * 1.15
    right_words = [w for w in words if w["x"] >= strip_h * 0.75]
    if right_words:
        words = [w for w in words if not (w["x"] + w["w"] <= avatar_x and len(w["t"]) <= 2)]

    collected: list[str] = []
    prev_right: float | None = None
    for w in words:
        tok = w["t"].strip()
        if not tok:
            continue
        if _URL_RE.search(tok):
            return None
        if _is_stop_token(tok):
            if collected:
                break
            continue
        # Grosser horizontaler Sprung nach bereits erkanntem Namen -> rechter Bereich (Icons/Uhr)
        if prev_right is not None and collected:
            gap = w["x"] - prev_right
            if gap > max(24.0, w["h"] * 3.0):
                break
        if not collected and tok.upper() in _TITLES:
            prev_right = w["x"] + w["w"]
            continue
        if _TRAILING_RATING_RE.search(tok):
            cleaned = _TRAILING_RATING_RE.sub("", tok).strip()
            if cleaned:
                collected.append(cleaned)
            break
        collected.append(tok)
        prev_right = w["x"] + w["w"]
        if len(collected) >= 3:
            break

    return _clean_candidate(" ".join(collected))


def parse_player_name(lines: list[dict], strip_h: int = 56, prefer_bottom: bool = False) -> str | None:
    """Extrahiert den Benutzernamen aus OCR-Zeilen einer Spielerleiste."""
    all_words: list[dict] = []
    for ln in lines or []:
        ws = ln.get("words") or []
        if ws:
            all_words.extend(ws)
        elif ln.get("text"):
            # Fallback fuer Zeilen ohne BoundingRect (z.B. einfache Tests)
            for i, tok in enumerate(str(ln["text"]).split()):
                all_words.append({"t": tok, "x": float(strip_h + i * 40), "y": 10.0, "w": 32.0, "h": 14.0})

    if not all_words:
        return None

    # Woerter nach Y-Mitte zu horizontalen Zeilen gruppieren
    rows: list[list[dict]] = []
    for w in sorted(all_words, key=lambda item: item["y"] + item["h"] / 2):
        cy = w["y"] + w["h"] / 2
        placed = False
        for row in rows:
            ref_cy = sum(x["y"] + x["h"] / 2 for x in row) / len(row)
            ref_h = max(10.0, sum(x["h"] for x in row) / len(row))
            if abs(cy - ref_cy) <= ref_h * 0.75:
                row.append(w)
                placed = True
                break
        if not placed:
            rows.append([w])

    candidates: list[tuple[float, str]] = []
    for row in rows:
        name = _extract_row_name(row, strip_h)
        if name:
            avg_y = sum(x["y"] + x["h"] / 2 for x in row) / len(row)
            candidates.append((avg_y, name))

    if not candidates:
        return None

    # Obere Leiste: naeher am Brett (groesseres y) bevorzugen, um Browser-Adressleiste zu ignorieren;
    # Untere Leiste: naeher am Brett (kleineres y) bevorzugen.
    candidates.sort(key=lambda item: item[0], reverse=prefer_bottom)
    return candidates[0][1]


def lines_have_clock(lines: list[dict]) -> bool:
    """Prueft, ob in den OCR-Zeilen einer Spielerleiste eine Schachuhr (z.B. 09:45) steht."""
    for ln in lines or []:
        words = ln.get("words") or []
        if words:
            for w in words:
                if _CLOCK_RE.match(str(w.get("t", "")).strip()):
                    return True
        elif ln.get("text"):
            for tok in str(ln["text"]).split():
                if _CLOCK_RE.match(tok.strip()):
                    return True
    return False


def read_players_with_clocks(
    top_rgb: np.ndarray | None,
    bottom_rgb: np.ndarray | None,
    white_bottom: bool,
) -> tuple[str | None, str | None, bool]:
    """Liest (white_name, black_name, has_clocks) aus den Spielerleisten."""
    imgs: list[Image.Image] = []
    slots: list[tuple[str, int]] = []
    if top_rgb is not None and top_rgb.size:
        imgs.append(preprocess_strip(top_rgb))
        slots.append(("top", int(top_rgb.shape[0])))
    if bottom_rgb is not None and bottom_rgb.size:
        imgs.append(preprocess_strip(bottom_rgb))
        slots.append(("bottom", int(bottom_rgb.shape[0])))
    if not imgs:
        return None, None, False

    results = ocr_images(imgs)
    names: dict[str, str | None] = {"top": None, "bottom": None}
    clocks = 0
    for (slot, h), lines in zip(slots, results, strict=False):
        names[slot] = parse_player_name(lines, strip_h=h, prefer_bottom=(slot == "top"))
        if lines_have_clock(lines):
            clocks += 1

    has_clocks = clocks > 0
    if white_bottom:
        return names["bottom"], names["top"], has_clocks
    return names["top"], names["bottom"], has_clocks


def read_players(top_rgb: np.ndarray | None, bottom_rgb: np.ndarray | None,
                 white_bottom: bool) -> tuple[str | None, str | None]:
    """Liest (white_name, black_name) aus den Screenshots ueber und unter dem Brett."""
    white, black, _ = read_players_with_clocks(top_rgb, bottom_rgb, white_bottom)
    return white, black
