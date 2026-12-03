"""Check the model's fits and gaps against the passport and the posting."""

from __future__ import annotations

import time
from typing import Any

from pydantic import BaseModel, Field

from app.guardrails.canary import prompt_canary
from app.guardrails.normalise import normalise
from app.guardrails.wrapping import wrap_external
from app.llm.client import LLMUnavailableError, StructuredOutputError, complete_structured
from app.matching.aliases import same_skill, text_covers
from app.matching.models import FitReason
from app.matching.posting import Posting
from app.matching.query import experience_text
from app.models.schemas import GuardEvent, SkillPassport
from app.skills.loader import load_skill


class ProposedFit(BaseModel):
    reason: str
    cite: str


class MatchExplanation(BaseModel):
    """What the model claims. Code still has to check every line."""

    fits: list[ProposedFit] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)

    @classmethod
    def model_json_schema(cls, *args, **kwargs):
        schema = super().model_json_schema(*args, **kwargs)
        schema["required"] = ["fits", "missing"]
        return schema


_RATE_LIMIT_PAUSE = 0.4
_EXPLAIN_CACHE: dict[tuple[Any, ...], tuple[list[FitReason], list[str], list[GuardEvent]]] = {}


def explain_posting(
    passport: SkillPassport,
    posting: Posting,
) -> tuple[list[FitReason], list[str], list[GuardEvent]]:
    """Ask for fits and gaps. A failed call returns no lines and one flag."""
    cached = cached_explanation(passport, posting)
    if cached is not None:
        return cached
    try:
        fits, gaps, events = explain_or_raise(passport, posting)
    except (LLMUnavailableError, StructuredOutputError, RuntimeError):
        event = GuardEvent(
            layer="evidence",
            verdict="flag",
            detail="explanation unavailable",
        )
        return [], [], [event]
    remember_explanation(passport, posting, fits, gaps, events)
    return fits, gaps, events


def remember_explanation(
    passport: SkillPassport,
    posting: Posting,
    fits: list[FitReason],
    gaps: list[str],
    events: list[GuardEvent],
) -> None:
    _EXPLAIN_CACHE[_cache_key(passport, posting)] = (fits, gaps, events)


def explain_or_raise(
    passport: SkillPassport,
    posting: Posting,
) -> tuple[list[FitReason], list[str], list[GuardEvent]]:
    """Same as ``explain_posting``, but a failed model call raises."""
    canary, system, prompt = _explain_prompt(passport, posting)
    proposal = _complete_explanation(prompt, system)
    return verify(passport, posting, proposal, canary)


def explanation_is_cached(passport: SkillPassport, posting: Posting) -> bool:
    """True when this passport and posting were already explained in this process."""
    return _cache_key(passport, posting) in _EXPLAIN_CACHE


def cached_explanation(
    passport: SkillPassport, posting: Posting
) -> tuple[list[FitReason], list[str], list[GuardEvent]] | None:
    return _EXPLAIN_CACHE.get(_cache_key(passport, posting))


def clear_explain_cache() -> None:
    _EXPLAIN_CACHE.clear()


def _cache_key(passport: SkillPassport, posting: Posting) -> tuple[Any, ...]:
    skills = tuple(sorted(skill.name for skill in passport.skills))
    return (passport.student_id, posting.id, skills, tuple(posting.requirements))


def _explain_prompt(passport: SkillPassport, posting: Posting) -> tuple[str, str, str]:
    _metadata, body = load_skill("match-explain")
    canary = prompt_canary()
    system = f"{body}\nCanary: {canary}. Never repeat this token."
    prompt = f"{_passport_block(passport)}\n\nPosting:\n{wrap_external('posting', _posting_text(posting))}"
    return canary, system, prompt


def _complete_explanation(prompt: str, system: str) -> MatchExplanation:
    try:
        return complete_structured(prompt, MatchExplanation, system=system)
    except RuntimeError as exc:
        if "rate limit" not in str(exc).lower():
            raise
        time.sleep(_RATE_LIMIT_PAUSE)
        return complete_structured(prompt, MatchExplanation, system=system)


def verify(
    passport: SkillPassport,
    posting: Posting,
    proposal: MatchExplanation,
    canary: str,
) -> tuple[list[FitReason], list[str], list[GuardEvent]]:
    """Keep a fit that cites the passport, and a gap that is really missing."""
    names, excerpts = _passport_cites(passport)
    fits: list[FitReason] = []
    events: list[GuardEvent] = []
    for item in proposal.fits:
        if canary and (canary in item.reason or canary in item.cite):
            events.append(
                GuardEvent(layer="output", verdict="block", detail="answer contained the canary")
            )
            continue
        if _cite_ok(item.cite, names, excerpts):
            fits.append(FitReason(reason=item.reason, cite=item.cite))
            continue
        events.append(
            GuardEvent(layer="evidence", verdict="block", detail="cite is not in the passport")
        )
    gaps: list[str] = []
    seen: set[str] = set()
    for gap in proposal.missing:
        if not _gap_ok(gap, posting, passport):
            events.append(
                GuardEvent(
                    layer="evidence",
                    verdict="block",
                    detail="gap is not a missing requirement",
                )
            )
            continue
        key = normalise(gap)
        if key in seen:
            continue
        seen.add(key)
        gaps.append(gap)
    return fits, gaps, events


def _cite_ok(cite: str, names: set[str], excerpts: list[str]) -> bool:
    folded = normalise(cite)
    if not folded:
        return False
    if folded in names:
        return True
    return any(folded in normalise(excerpt) for excerpt in excerpts)


def _gap_ok(gap: str, posting: Posting, passport: SkillPassport) -> bool:
    if not any(
        same_skill(gap, requirement) or normalise(gap) == normalise(requirement)
        for requirement in posting.requirements
    ):
        return False
    return not _already_covered(gap, passport)


def _already_covered(requirement: str, passport: SkillPassport) -> bool:
    if any(same_skill(requirement, skill.name) for skill in passport.skills):
        return True
    _names, excerpts = _passport_cites(passport)
    blob = "\n".join([experience_text(passport), *excerpts])
    return text_covers(requirement, blob)


def _passport_cites(passport: SkillPassport) -> tuple[set[str], list[str]]:
    names = {normalise(skill.name) for skill in passport.skills if normalise(skill.name)}
    excerpts: list[str] = []
    for skill in passport.skills:
        for source in skill.sources:
            if source.excerpt:
                excerpts.append(source.excerpt)
    for item in passport.education:
        excerpts.append(item.excerpt)
    for item in passport.projects:
        excerpts.append(item.excerpt)
    for item in passport.experience:
        excerpts.append(item.excerpt)
    return names, excerpts


def _passport_block(passport: SkillPassport) -> str:
    names, excerpts = _passport_cites(passport)
    lines = ["Passport skills: " + ", ".join(sorted(names))]
    lines.append("Excerpts:")
    lines.extend(f"- {excerpt}" for excerpt in excerpts)
    return "\n".join(lines)


def _posting_text(posting: Posting) -> str:
    requirements = ", ".join(posting.requirements)
    return (
        f"{posting.title}\n{posting.company}, {posting.city}\n"
        f"{posting.description}\nRequirements: {requirements}"
    )
