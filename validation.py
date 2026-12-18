"""Boundary input validation schemas for HTTP API requests."""
from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any

import chess

import accounts
import analysis
import hotkeys
import i18n

MAX_BODY_BYTES = 5_000_000


class ValidationError(ValueError):
    """Raised when an incoming HTTP request fails schema or boundary validation."""


@dataclass(frozen=True)
class ImportRequest:
    pgn: str


@dataclass(frozen=True)
class AnalyzeRequest:
    preset: str


@dataclass(frozen=True)
class AccountsRequest:
    lichess_user: str
    chesscom_user: str
    sync_limit: int
    auto_analyze: bool
    sync: bool


@dataclass(frozen=True)
class ConfigRequest:
    language: str


@dataclass(frozen=True)
class HotkeysRequest:
    reset: bool
    hotkeys: dict[str, str] | None


@dataclass(frozen=True)
class CourseProgressRequest:
    reset: bool
    course_id: str | None
    lesson_id: str | None
    completed: bool


@dataclass(frozen=True)
class EvalRequest:
    fen: str
    multipv: int


def parse_json_object(raw_bytes: bytes) -> dict[str, Any]:
    """Parses raw request bytes and guarantees a JSON object dictionary."""
    if not raw_bytes:
        return {}
    try:
        parsed = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as ex:
        raise ValidationError("Invalid JSON payload") from ex
    if not isinstance(parsed, dict):
        raise ValidationError("Expected a JSON object")
    return parsed


def parse_content_length(header_val: str | None, max_bytes: int = MAX_BODY_BYTES) -> int:
    if not header_val:
        return 0
    try:
        length = int(header_val)
    except ValueError as ex:
        raise ValidationError("Invalid Content-Length") from ex
    if length < 0:
        raise ValidationError("Negative Content-Length")
    if length > max_bytes:
        raise ValidationError(i18n.t("err.too_big"))
    return length


def validate_import_request(body: dict[str, Any]) -> ImportRequest:
    pgn = body.get("pgn", "")
    if not isinstance(pgn, str) or not pgn.strip():
        raise ValidationError(i18n.t("err.no_pgn"))
    return ImportRequest(pgn=pgn)


def validate_analyze_request(body: dict[str, Any]) -> AnalyzeRequest:
    preset = body.get("preset", "normal")
    if not isinstance(preset, str) or preset not in analysis.PRESETS:
        raise ValidationError(i18n.t("err.bad_preset"))
    return AnalyzeRequest(preset=preset)


def validate_accounts_request(body: dict[str, Any], defaults: dict[str, Any]) -> AccountsRequest:
    try:
        li = accounts.clean_username(body.get("lichess_user", defaults.get("lichess_user", "")))
        cc = accounts.clean_username(body.get("chesscom_user", defaults.get("chesscom_user", "")))
    except ValueError as ex:
        raise ValidationError(str(ex)) from ex
    raw_limit = body.get("sync_limit", defaults.get("sync_limit", 50))
    if isinstance(raw_limit, bool):
        limit = 50
    else:
        try:
            limit = max(5, min(200, int(raw_limit)))
        except (TypeError, ValueError):
            limit = 50
    auto_an = bool(body.get("auto_analyze", defaults.get("auto_analyze", True)))
    sync = bool(body.get("sync", True))
    return AccountsRequest(
        lichess_user=li,
        chesscom_user=cc,
        sync_limit=limit,
        auto_analyze=auto_an,
        sync=sync,
    )


def validate_config_request(body: dict[str, Any]) -> ConfigRequest:
    lang = body.get("language", "auto")
    if not isinstance(lang, str) or (lang != "auto" and lang not in i18n.CODES):
        raise ValidationError("language")
    return ConfigRequest(language=lang)


def validate_hotkeys_request(body: dict[str, Any]) -> HotkeysRequest:
    if body.get("reset"):
        return HotkeysRequest(reset=True, hotkeys=None)
    raw = body.get("hotkeys")
    if not isinstance(raw, dict):
        raise ValidationError("hotkeys")
    cleaned: dict[str, str] = {}
    for k, v in raw.items():
        if k not in hotkeys.ACTIONS or not isinstance(v, str):
            raise ValidationError(f"hotkey:{k}")
        norm = hotkeys.normalize(v)
        if norm is None:
            raise ValidationError(f"hotkey:{k}")
        cleaned[k] = norm
    return HotkeysRequest(reset=False, hotkeys=cleaned)


def validate_course_progress_request(body: dict[str, Any]) -> CourseProgressRequest:
    if body.get("reset"):
        cid = body.get("course_id")
        if cid is not None and not isinstance(cid, str):
            raise ValidationError("course_id")
        return CourseProgressRequest(reset=True, course_id=cid, lesson_id=None, completed=False)
    lid = body.get("lesson_id")
    if not isinstance(lid, str) or not lid.strip():
        raise ValidationError(i18n.t("err.not_found"))
    return CourseProgressRequest(
        reset=False,
        course_id=None,
        lesson_id=lid,
        completed=bool(body.get("completed", True)),
    )


def validate_eval_request(body: dict[str, Any]) -> EvalRequest:
    fen = body.get("fen")
    if not isinstance(fen, str) or not fen.strip():
        raise ValidationError(i18n.t("err.bad_fen"))
    try:
        chess.Board(fen)
    except Exception as ex:
        raise ValidationError(i18n.t("err.bad_fen")) from ex
    raw_mpv = body.get("multipv", 3)
    if isinstance(raw_mpv, bool):
        raise ValidationError("multipv")
    try:
        mpv = max(1, min(5, int(raw_mpv)))
    except (TypeError, ValueError) as ex:
        raise ValidationError("multipv") from ex
    return EvalRequest(fen=fen, multipv=mpv)
