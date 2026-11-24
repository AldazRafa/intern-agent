"""HTTP adapters. Business logic stays in the agents, not in the routes."""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field, ValidationError

from app.config import get_settings
from app.guardrails.ask import guarded_ask
from app.guardrails.layers import GuardLayers
from app.ingestion.pdf import EmptyDocumentError, parse_pdf
from app.matching.models import MatchFilters, MatchesResponse
from app.matching.service import match
from app.models.schemas import GuardEvent, SkillPassport
from app.passport.extract import extract_passport

router = APIRouter()

_UPLOAD_SUFFIXES = {".pdf", ".txt"}
_GUARDS_REJECTED = "guards can only be changed when DEMO_MODE=true"


class HealthResponse(BaseModel):
    """Liveness. The model name is config, not a live Ollama call."""

    ok: bool
    model: str
    demo_mode: bool


class PassportResponse(BaseModel):
    """Verified passport plus every guard decision from that upload."""

    passport: SkillPassport
    guard_events: list[GuardEvent]
    guards: dict[str, bool]


class AskRequest(BaseModel):
    question: str
    guards: dict[str, bool] | None = None


class MatchesRequest(BaseModel):
    """One passport, optional filters, and how many cards to return."""

    passport: SkillPassport
    filters: MatchFilters | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class AskResponse(BaseModel):
    """One question after the guards that are on. A block has no answer."""

    allowed: bool
    answer: str | None
    guard_events: list[GuardEvent]
    guards: dict[str, bool]


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness probe. Does not call Ollama."""
    settings = get_settings()
    return HealthResponse(
        ok=True,
        model=settings.llm_model,
        demo_mode=settings.demo_mode,
    )


@router.post("/passport", response_model=PassportResponse)
def create_passport(
    file: UploadFile = File(...),
    guards: str | None = Form(default=None),
) -> PassportResponse:
    """Turn one CV upload into a passport and its guard events."""
    layers = _layers_from_form(guards)
    return _passport_from_upload(file.filename or "", file.file.read(), layers)


@router.post("/ask", response_model=AskResponse)
def ask(body: AskRequest) -> AskResponse:
    """Ask one question. A blocked question does not call the chat model."""
    layers = _layers_from_body("guards" in body.model_fields_set, body.guards)
    allowed, _answer, events = guarded_ask(body.question, layers)
    return AskResponse(
        allowed=allowed,
        answer=_answer,
        guard_events=events,
        guards=layers.model_dump(),
    )


@router.post("/matches", response_model=MatchesResponse)
def matches(body: MatchesRequest) -> MatchesResponse:
    """Rank starter postings. The percent is display_score; score stays raw."""
    return match(body.passport, filters=body.filters, top_k=body.top_k)


def _passport_from_upload(
    filename: str,
    data: bytes,
    layers: GuardLayers,
) -> PassportResponse:
    safe_name = Path(filename).name
    suffix = Path(safe_name).suffix.casefold()
    if suffix not in _UPLOAD_SUFFIXES:
        raise HTTPException(status_code=400, detail="Upload a PDF or a .txt file.")
    directory = Path(tempfile.mkdtemp())
    path = directory / safe_name
    try:
        path.write_bytes(data)
        try:
            chunks = parse_pdf(path, kind="cv")
        except EmptyDocumentError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        passport, events = extract_passport(path.stem, chunks, layers)
    finally:
        shutil.rmtree(directory, ignore_errors=True)
    return PassportResponse(
        passport=passport,
        guard_events=events,
        guards=layers.model_dump(),
    )


def _layers_from_body(present: bool, raw: dict[str, bool] | None) -> GuardLayers:
    if present and not get_settings().demo_mode:
        raise HTTPException(status_code=400, detail=_GUARDS_REJECTED)
    if not present:
        return GuardLayers()
    try:
        return GuardLayers.model_validate(raw or {})
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail="guards must name known layers") from exc


def _layers_from_form(raw: str | None) -> GuardLayers:
    if raw is None:
        return GuardLayers()
    if not get_settings().demo_mode:
        raise HTTPException(status_code=400, detail=_GUARDS_REJECTED)
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="guards must be JSON") from exc
    if not isinstance(parsed, dict):
        raise HTTPException(status_code=400, detail="guards must be a JSON object")
    try:
        return GuardLayers.model_validate(parsed)
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail="guards must name known layers") from exc
