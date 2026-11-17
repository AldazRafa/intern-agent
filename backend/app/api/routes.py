"""HTTP adapters. Business logic stays in the agents, not in the routes."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from app.config import get_settings
from app.guardrails.ask import guarded_ask
from app.ingestion.pdf import EmptyDocumentError, parse_pdf
from app.models.schemas import GuardEvent, SkillPassport
from app.passport.extract import extract_passport

router = APIRouter()

_UPLOAD_SUFFIXES = {".pdf", ".txt"}


class HealthResponse(BaseModel):
    """Liveness. The model name is config, not a live Ollama call."""

    ok: bool
    model: str


class PassportResponse(BaseModel):
    """Verified passport plus every guard decision from that upload."""

    passport: SkillPassport
    guard_events: list[GuardEvent]


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    """One question after the input guard. A block has no answer."""

    allowed: bool
    answer: str | None
    guard_events: list[GuardEvent]


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness probe. Does not call Ollama."""
    return HealthResponse(ok=True, model=get_settings().llm_model)


@router.post("/passport", response_model=PassportResponse)
def create_passport(file: UploadFile = File(...)) -> PassportResponse:
    """Turn one CV upload into a passport and its guard events."""
    return _passport_from_upload(file.filename or "", file.file.read())


@router.post("/ask", response_model=AskResponse)
def ask(body: AskRequest) -> AskResponse:
    """Ask one question. A blocked question does not call the model."""
    allowed, event, completion = guarded_ask(body.question)
    answer = None if completion is None else completion.content
    return AskResponse(allowed=allowed, answer=answer, guard_events=[event])


def _passport_from_upload(filename: str, data: bytes) -> PassportResponse:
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
        passport, events = extract_passport(path.stem, chunks)
    finally:
        shutil.rmtree(directory, ignore_errors=True)
    return PassportResponse(passport=passport, guard_events=events)
