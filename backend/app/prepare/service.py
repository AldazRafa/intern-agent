"""Prepare for one chosen match. The model writes questions and feedback; code checks them."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.guardrails.input_guard import check_input
from app.guardrails.output_guard import screen_model_output
from app.guardrails.wrapping import wrap_document, wrap_external
from app.llm.client import LLMUnavailableError, StructuredOutputError, complete, complete_structured
from app.matching.aliases import canon, text_covers
from app.matching.models import RankedPosting
from app.models.schemas import GuardEvent, SkillPassport
from app.skills.loader import load_skill

MAX_QUESTIONS = 5
COURSE_FLOOR = 0.6


class CourseCover(BaseModel):
    course_id: str
    name: str
    chunk_id: str
    similarity: float


class GapPlan(BaseModel):
    gap: str
    courses: list[CourseCover] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)


class Question(BaseModel):
    question: str
    requirement: str


class QuestionDraft(BaseModel):
    questions: list[Question] = Field(default_factory=list)


def gap_plans(match: RankedPosting, passport: SkillPassport, retrieve_courses=None) -> list[GapPlan]:
    """Each gap with the CTAI courses that cover it (vector search, #10) and the passport projects that mention it."""
    finder = retrieve_courses or _courses_for
    plans = []
    for gap in match.gaps:
        projects = [
            project.title
            for project in passport.projects
            if text_covers(gap, " ".join([project.title, project.description or "", *project.technologies, project.excerpt]))
        ]
        plans.append(GapPlan(gap=gap, courses=finder(gap) or _hints(match, gap), projects=projects))
    return plans


def _courses_for(gap: str) -> list[CourseCover]:
    from app.rag.ingest import COURSES, ingest_courses
    from app.rag.retriever import retrieve
    from app.rag.vector_store import get_collection

    try:
        if get_collection(COURSES).count() == 0:
            ingest_courses()
        hits = retrieve(f"Which course teaches {gap}?", [COURSES], k=4)
    except (LLMUnavailableError, RuntimeError):
        return []
    found: dict[str, CourseCover] = {}
    for hit in hits:
        course_id = str(hit.metadata.get("course_id", ""))
        if hit.similarity >= COURSE_FLOOR and course_id and course_id not in found:
            found[course_id] = CourseCover(
                course_id=course_id, name=hit.text.split(" (")[0], chunk_id=hit.chunk_id, similarity=round(hit.similarity, 3)
            )
    return list(found.values())[:2]


def _hints(match: RankedPosting, gap: str) -> list[CourseCover]:
    """The matcher's keyword course hints, when vector search is not available."""
    return [
        CourseCover(course_id=hint.course_id, name=hint.course_name, chunk_id=hint.outcome_code, similarity=0.0)
        for hint in match.course_hints
        if canon(hint.skill) == canon(gap)
    ]


def interview_questions(
    match: RankedPosting, passport: SkillPassport, previous: list[str] | None = None
) -> tuple[list[Question], list[GuardEvent]]:
    """One new question. A question whose requirement is not in the posting is dropped by code."""
    asked = [item.strip() for item in (previous or []) if item.strip()]
    if len(asked) >= MAX_QUESTIONS:
        return [], []
    _meta, body = load_skill("interview-prep")
    already = "\n".join(f"- {item}" for item in asked) or "none"
    prompt = f"{body}\n\nWrite exactly one new question. Do not repeat:\n{already}\n\n{_posting(match)}\n\n{_passport(passport)}"
    try:
        draft = complete_structured(prompt, QuestionDraft)
    except (LLMUnavailableError, StructuredOutputError) as exc:
        return [], [GuardEvent(layer="evidence", verdict="flag", detail=f"questions unavailable: {type(exc).__name__}")]
    wanted = {canon(requirement): requirement for requirement in match.requirements}
    seen = {item.casefold() for item in asked}
    kept, events = [], []
    for item in draft.questions[: MAX_QUESTIONS * 2]:
        text = item.question.strip()
        if text.casefold() in seen:
            events.append(GuardEvent(layer="evidence", verdict="block", detail="question repeats an earlier one"))
            continue
        requirement = wanted.get(canon(item.requirement))
        if requirement is None:
            events.append(GuardEvent(layer="evidence", verdict="block", detail=f"question cites no posting requirement: {item.requirement[:60]}"))
            continue
        kept.append(Question(question=text, requirement=requirement))
        break
    return kept, events


def answer_feedback(
    question: str, answer: str, match: RankedPosting, passport: SkillPassport
) -> tuple[bool, str | None, list[GuardEvent]]:
    """Feedback on one practice answer. The answer passes the input guard; the feedback passes the evidence check."""
    allowed, event = check_input(answer, source="prepare")
    events = [event]
    if not allowed:
        return False, None, events
    _meta, body = load_skill("answer-feedback")
    prompt = (
        f"{_posting(match)}\n\n{_passport(passport)}\n\nInterview question: {question}\n\n"
        f"The student's answer:\n{wrap_external('answer', answer)}"
    )
    text = complete(prompt, system=body).content
    cleaned, claim_events = screen_model_output(text, passport)
    return True, cleaned, events + claim_events


def _posting(match: RankedPosting) -> str:
    text = f"{match.title} at {match.company}, {match.city}\nRequirements: {', '.join(match.requirements) or 'not listed'}"
    return "Posting:\n" + wrap_external("posting", text)


def _passport(passport: SkillPassport) -> str:
    lines = [f"Skill: {skill.name} ({skill.level or 'level not stated'}): {skill.sources[0].excerpt or ''}" for skill in passport.skills]
    lines += [f"Project: {project.title}: {project.excerpt}" for project in passport.projects]
    lines += [f"Experience: {item.organization}, {item.role or ''}: {item.excerpt}" for item in passport.experience]
    return "Student passport:\n" + wrap_document("passport", "passport", "\n".join(lines) or "empty")
