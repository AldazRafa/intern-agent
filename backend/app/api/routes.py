"""HTTP adapters. Business logic stays in the agents, not in the routes."""

from __future__ import annotations

import io
import json
import shutil
import tempfile
from pathlib import Path

from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field, ValidationError, field_validator

from app.chat.stream import ChatRequest, chat_events
from app import outfit
from app.agents.application import ApplicationDraft, draft_application, draft_events
from app.agents.orchestrator import TurnResult, resume, run_turn
from app.config import get_settings
from app.data.loader import load_postings as load_job_postings
from app.guardrails.ask import guarded_ask
from app.guardrails.layers import GuardLayers
from app.ingestion.pdf import EmptyDocumentError, parse_pdf
from app.integrations import irail, leho
from app.integrations.github_evidence import GitHubError, GitHubRateLimited, check_user, github_chunks
from app.integrations.mcp_status import mcp_up
from app.llm.client import LLMUnavailableError, StructuredOutputError, ollama_status, provider_status
from app.llm.warmup import status as warmup_status
from app.matching.models import MatchFilters, MatchesResponse, RankedPosting
from app.matching.service import match
from app.matching.explain import explain_or_raise, remember_explanation
from app.matching.courses import course_hints
from app.matching.stream import match_events
from app.models.schemas import DocumentChunk, GuardEvent, Preferences, SkillPassport
from app.onboarding.intent_builder import CHOICES, collect_preferences, load_preferences, save_preferences
from app.passport.extract import extract_passport
from app.prepare.service import GapPlan, Question, answer_feedback, gap_plans, interview_questions
from app.passport.store import save_passport
from app.tracker import STATUSES, Application, load_applications, save_application

router = APIRouter()

_UPLOAD_SUFFIXES = {".pdf", ".txt"}
_GUARDS_REJECTED = "guards can only be changed when DEMO_MODE=true"


class HealthResponse(BaseModel):
    """Liveness. The model name is config. Ollama is only asked when ``deep`` is set."""

    ok: bool
    model: str
    demo_mode: bool
    # llm_provider from settings, and who actually answered the last chat call.
    provider: str = "ollama"
    active_provider: str = "ollama"
    fallback_reason: str | None = None
    ollama: bool | None = None
    model_ready: bool | None = None
    mcp: dict[str, bool] | None = None
    warm: dict[str, bool] | None = None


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


class CoursesResponse(BaseModel):
    """The CTAI catalog, read through the LEHO MCP server."""

    via: Literal["leho-mcp"] = "leho-mcp"
    tool: str
    courses: list[leho.Course]
    guard_events: list[GuardEvent]


class OutcomesResponse(BaseModel):
    via: Literal["leho-mcp"] = "leho-mcp"
    tool: str
    outcomes: list[leho.Outcome]
    guard_events: list[GuardEvent]


class AskResponse(BaseModel):
    """One question after the guards that are on. A block has no answer."""

    allowed: bool
    answer: str | None
    guard_events: list[GuardEvent]
    guards: dict[str, bool]


@router.get("/health", response_model=HealthResponse, response_model_exclude_none=True)
def health(deep: bool = False) -> HealthResponse:
    """Liveness probe. It calls Ollama only for ``?deep=true``."""
    settings = get_settings()
    configured, active, reason = provider_status(settings)
    # The badge names the model that last answered. The status does not record Haiku vs Sonnet,
    # so a Claude answer is reported as the main chat model.
    model = settings.claude_api_model if active == "claude" else settings.llm_model
    body = HealthResponse(
        ok=True,
        model=model,
        demo_mode=settings.demo_mode,
        provider=configured,
        active_provider=active,
        fallback_reason=reason,
        warm=warmup_status() or None,
    )
    if deep:
        body.ollama, body.model_ready = ollama_status()
        body.mcp = {"leho": mcp_up(settings.leho_mcp_url), "internships": mcp_up(settings.internships_mcp_url)}
    return body


@router.get("/github/check")
def github_check(username: str = "") -> dict[str, str]:
    """Whether a public GitHub user exists. A failed check does not block the CV upload."""
    return {"status": check_user(username)}


@router.post("/passport", response_model=PassportResponse)
def create_passport(
    file: UploadFile = File(...),
    guards: str | None = Form(default=None),
    github: str | None = Form(default=None),
) -> PassportResponse:
    """Turn one CV upload, plus an optional GitHub username, into a passport and its guard events."""
    layers = _layers_from_form(guards)
    extra = []
    if github and github.strip():
        try:
            extra += github_chunks(github)
        except GitHubRateLimited as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc
        except GitHubError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _passport_from_upload(file.filename or "", file.file.read(), layers, extra)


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


@router.post("/chat/stream")
def chat_stream(body: ChatRequest) -> StreamingResponse:
    """Answer one question from retrieved sources, as server-sent events."""
    layers = _layers_from_body("guards" in body.model_fields_set, body.guards)

    def events():
        for name, data in chat_events(body, layers):
            yield f"event: {name}\ndata: {json.dumps(data)}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


class AgentTurnRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    thread_id: str | None = Field(default=None, max_length=64)


class AgentResumeRequest(BaseModel):
    thread_id: str = Field(min_length=1, max_length=64)
    approve: bool


@router.post("/agent/turn", response_model=TurnResult)
def agent_turn(body: AgentTurnRequest) -> TurnResult:
    """One copilot turn with tools. A write tool comes back as ``pending`` until approved."""
    return run_turn(body.message, body.thread_id)


@router.post("/agent/resume", response_model=TurnResult)
def agent_resume(body: AgentResumeRequest) -> TurnResult:
    """Approve or reject the pending write tool of a thread."""
    return resume(body.thread_id, body.approve)


class PrepareRequest(BaseModel):
    passport: SkillPassport
    match: RankedPosting
    previous: list[str] = Field(default_factory=list, max_length=5)


class PrepareResponse(BaseModel):
    gaps: list[GapPlan]
    questions: list[Question]
    guard_events: list[GuardEvent]


class FeedbackRequest(PrepareRequest):
    question: str = Field(min_length=1, max_length=500)
    answer: str = Field(min_length=1, max_length=3000)


class FeedbackResponse(BaseModel):
    allowed: bool
    feedback: str | None
    guard_events: list[GuardEvent]


@router.post("/prepare/plan", response_model=PrepareResponse)
def prepare_plan(body: PrepareRequest) -> PrepareResponse:
    """Gaps with the courses and projects that cover them, and likely interview questions (#27)."""
    questions, events = interview_questions(body.match, body.passport, body.previous)
    return PrepareResponse(gaps=gap_plans(body.match, body.passport), questions=questions, guard_events=events)


@router.post("/prepare/feedback", response_model=FeedbackResponse)
def prepare_feedback(body: FeedbackRequest) -> FeedbackResponse:
    """Feedback on one practice answer. A blocked answer gets no feedback."""
    allowed, feedback, events = answer_feedback(body.question, body.answer, body.match, body.passport)
    return FeedbackResponse(allowed=allowed, feedback=feedback, guard_events=events)


class ApplyResponse(BaseModel):
    draft: ApplicationDraft
    guard_events: list[GuardEvent]


@router.post("/apply/draft", response_model=ApplyResponse)
def apply_draft(body: PrepareRequest) -> ApplyResponse:
    """CV highlights and an email for one match. Lines the passport does not back are dropped (#18). Nothing is sent."""
    try:
        draft, events = draft_application(body.passport, body.match)
    except (LLMUnavailableError, StructuredOutputError) as exc:
        raise HTTPException(status_code=503, detail=f"The draft is not available: {type(exc).__name__}") from exc
    return ApplyResponse(draft=draft, guard_events=events)


@router.post("/drafts/stream")
def drafts_stream(body: PrepareRequest) -> StreamingResponse:
    """Type the application draft, then run the same evidence check as POST /apply/draft."""

    def events():
        for payload in draft_events(body.passport, body.match):
            yield f"data: {json.dumps(payload, default=str)}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


class TripRequest(BaseModel):
    from_station: str = Field(min_length=2, max_length=60)
    to_station: str = Field(min_length=2, max_length=60)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    interview_time: str = Field(pattern=r"^\d{2}:\d{2}$")


class TripResponse(BaseModel):
    via: Literal["irail-mcp"] = "irail-mcp"
    plan: dict
    guard_events: list[GuardEvent]


@router.post("/prepare/trip", response_model=TripResponse)
def prepare_trip(body: TripRequest) -> TripResponse:
    """A train that arrives 20 minutes before the interview, and a backup, from live iRail data (#46)."""
    try:
        plan, events = irail.plan_trip(body.from_station, body.to_station, body.date, body.interview_time)
    except irail.TripUnavailable as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return TripResponse(plan=plan, guard_events=events)


class OutfitStatus(BaseModel):
    enabled: bool


class OutfitRequest(BaseModel):
    dress_code: Literal["formal", "business casual", "smart casual", "casual"]
    style: str = ""
    fit: Literal["women", "men", "neutral"] = "neutral"

    @field_validator("style", mode="before")
    @classmethod
    def _limit_style(cls, value: object) -> str:
        if value is None:
            return ""
        if not isinstance(value, str):
            raise ValueError("style must be a string")
        cleaned = outfit.clean_style(value)
        if len(cleaned) > 80:
            raise ValueError("style must be at most 80 characters")
        return cleaned


@router.get("/outfit/status", response_model=OutfitStatus)
def outfit_status() -> OutfitStatus:
    """Whether the optional outfit board is on (OUTFIT_IMAGES=1)."""
    return OutfitStatus(enabled=get_settings().outfit_images)


@router.post("/outfit/board")
def outfit_board(body: OutfitRequest) -> Response:
    """A labelled, AI-generated flat-lay outfit board as JPEG (#26). Off by default."""
    if not get_settings().outfit_images:
        raise HTTPException(status_code=404, detail="outfit images are off, set OUTFIT_IMAGES=1")
    try:
        board, _seconds = outfit.generate_board(body.dress_code, body.style, fit=body.fit)
    except ImportError as exc:
        raise HTTPException(status_code=503, detail="install requirements-outfit.txt") from exc
    buffer = io.BytesIO()
    board.save(buffer, "JPEG", quality=85)
    return Response(buffer.getvalue(), media_type="image/jpeg", headers={"X-AI-Generated": "true"})


@router.post("/matches", response_model=MatchesResponse)
def matches(body: MatchesRequest) -> MatchesResponse:
    """Rank the collected job snapshot. Evaluation keeps its separate starter dataset."""
    return match(
        body.passport,
        postings=load_job_postings(),
        filters=body.filters,
        top_k=body.top_k,
        preferences=load_preferences(),
    )


@router.post("/matches/stream")
async def matches_stream(body: MatchesRequest) -> StreamingResponse:
    """Rank first, then stream each verified explanation as it finishes."""

    async def events():
        async for payload in match_events(
            body.passport,
            postings=load_job_postings(),
            filters=body.filters,
            top_k=body.top_k,
            preferences=load_preferences(),
        ):
            yield f"data: {json.dumps(payload, default=str)}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


class ExplainOneRequest(BaseModel):
    passport: SkillPassport
    posting_id: str


@router.post("/matches/explain")
def explain_one_match(body: ExplainOneRequest) -> dict:
    """Re-run the verified explanation for one posting already on screen."""
    posting = next((item for item in load_job_postings() if item.id == body.posting_id), None)
    if posting is None:
        raise HTTPException(status_code=404, detail="Unknown posting.")
    try:
        fits, gaps, events = explain_or_raise(body.passport, posting)
        remember_explanation(body.passport, posting, fits, gaps, events)
    except (LLMUnavailableError, StructuredOutputError, RuntimeError):
        return {"type": "explanation_error", "posting_id": posting.id}
    return {
        "type": "explanation",
        "posting_id": posting.id,
        "reasons": [fit.model_dump() for fit in fits],
        "gaps": gaps,
        "course_hints": [hint.model_dump() for hint in course_hints(gaps)],
        "guard_events": [event.model_dump() for event in events],
    }


class MatchOptionsResponse(BaseModel):
    cities: list[str]


@router.get("/matches/options", response_model=MatchOptionsResponse)
def match_options() -> MatchOptionsResponse:
    """City choices from the same snapshot used by POST /matches."""
    return MatchOptionsResponse(cities=sorted({p.city for p in load_job_postings() if p.city.strip()}, key=str.casefold))


class PreferencesResponse(BaseModel):
    """The saved wizard answers (null before the first save) and the fixed lists to pick from."""

    preferences: Preferences | None
    choices: dict[str, list[str]]


@router.get("/preferences", response_model=PreferencesResponse)
def get_preferences() -> PreferencesResponse:
    return PreferencesResponse(preferences=load_preferences(), choices={k: list(v) for k, v in CHOICES.items()})


@router.put("/preferences", response_model=PreferencesResponse)
def put_preferences(body: dict) -> PreferencesResponse:
    """Save the Intent Builder answers (#11). Only values from the fixed lists are accepted."""
    try:
        preferences = collect_preferences(body)
    except (ValueError, ValidationError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    save_preferences(preferences)
    return PreferencesResponse(preferences=preferences, choices={k: list(v) for k, v in CHOICES.items()})


class ApplicationsResponse(BaseModel):
    applications: list[Application]
    statuses: list[str] = list(STATUSES)


class TrackRequest(Application):
    """One status change from the Applications screen, sent only after the student confirmed it."""

    approved: Literal[True]


@router.get("/applications", response_model=ApplicationsResponse)
def applications() -> ApplicationsResponse:
    """The tracked postings, oldest change first."""
    return ApplicationsResponse(applications=load_applications())


@router.put("/applications", response_model=ApplicationsResponse)
def track(body: TrackRequest) -> ApplicationsResponse:
    """Save a posting or change its status (#22). Without ``approved: true`` it is a 422."""
    return ApplicationsResponse(applications=save_application(Application(**body.model_dump(exclude={"approved"}))))


@router.get("/courses", response_model=CoursesResponse)
def courses(year: Literal["1ba", "2ba", "3ba"] | None = None) -> CoursesResponse:
    """List the public CTAI courses through the LEHO MCP tool ``list_courses``."""
    rows, events = _leho(lambda: leho.list_courses(year))
    return CoursesResponse(tool="list_courses", courses=rows, guard_events=events)


@router.get("/courses/{course_id}/outcomes", response_model=OutcomesResponse)
def course_outcomes(course_id: str) -> OutcomesResponse:
    """Learning outcomes of one course through ``get_course_outcomes``."""
    rows, events = _leho(lambda: leho.course_outcomes(course_id))
    return OutcomesResponse(tool="get_course_outcomes", outcomes=rows, guard_events=events)


def _leho(call):
    """Turn LEHO client failures into HTTP answers the dashboard can show."""
    try:
        return call()
    except leho.LehoBlocked as exc:
        raise HTTPException(status_code=400, detail=f"Blocked by the tool guard: {exc}") from exc
    except leho.LehoNotFound as exc:
        raise HTTPException(status_code=404, detail="That course is not in the catalog.") from exc
    except leho.LehoUnavailable as exc:
        raise HTTPException(
            status_code=502,
            detail="The LEHO MCP server is not reachable. Start it with: python mcp_servers/leho/server.py",
        ) from exc


def _passport_from_upload(
    filename: str,
    data: bytes,
    layers: GuardLayers,
    extra: list[DocumentChunk] | None = None,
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
        passport, events = extract_passport(path.stem, chunks + (extra or []), layers)
        # The MCP tools and the agent work for "the current student": the last upload on this machine.
        save_passport(passport)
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
