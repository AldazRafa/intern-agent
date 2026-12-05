"""Application Agent (#18).

Draft CV highlights and an application email for one chosen match. The model must cite
an evidence id for every line. Code then keeps a line only when every skill and every
number of years it names is in the evidence it cites. Nothing is sent anywhere: the
student reads the draft and downloads it as markdown.
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Iterator
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from app.agents.draft_parse import DraftJsonStream
from app.guardrails.output_guard import _NOT_A_CLAIM, _YEARS, _in_text, _split, _terms, screen_model_output
from app.guardrails.wrapping import wrap_document, wrap_external
from app.llm.client import LLMUnavailableError, StructuredOutputError, complete_structured, stream_structured
from app.matching.aliases import canon
from app.matching.models import RankedPosting, ScoreBreakdown
from app.models.schemas import GuardEvent, SkillPassport
from app.skills.loader import load_skill

MAX_HIGHLIGHTS = 6
DRAFT_MAX_TOKENS = 2048
DRAFT_FAILED = "Couldn't write the draft, try again"
_REPAIR = (
    "Return JSON with all required fields in this order: "
    "email_subject, email_paragraphs, cv_highlights. "
    "The previous output was incomplete. JSON only."
)
_log = logging.getLogger(__name__)
_GREETING = re.compile(r"^(dear|hello|hi)\b", re.IGNORECASE)
_CLOSING = re.compile(r"^(kind regards|best regards|sincerely|yours sincerely|thank you|thanks)\b", re.IGNORECASE)
_CLAUSE = re.compile(r"\s*;\s*|\s*,\s+and\s+", re.IGNORECASE)
_THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


class Claim(BaseModel):
    text: str
    chunk_ids: list[str] = Field(default_factory=list)


class ApplicationProposal(BaseModel):
    """The model's draft. Nothing here is kept until the evidence check passes.

    Field order is the JSON order: subject first so a token cutoff cannot drop it.
    """

    email_subject: str
    email_paragraphs: list[Claim]
    cv_highlights: list[Claim]

    @classmethod
    def model_json_schema(cls, *args: Any, **kwargs: Any) -> dict[str, Any]:
        schema = super().model_json_schema(*args, **kwargs)
        order = ("email_subject", "email_paragraphs", "cv_highlights")
        properties = schema.get("properties") or {}
        schema["required"] = list(order)
        schema["properties"] = {key: properties[key] for key in order if key in properties}
        return schema


class Dropped(BaseModel):
    text: str
    reason: str


class ApplicationDraft(BaseModel):
    cv_highlights: list[Claim]
    email_subject: str
    email_paragraphs: list[Claim]
    dropped: list[Dropped]
    markdown: str


def evidence_map(passport: SkillPassport) -> dict[str, str]:
    """Evidence id -> text. Skills use their chunk id; sections have none stored, so they get an item id."""
    found: dict[str, list[str]] = {}
    for skill in passport.skills:
        for source in skill.sources:
            found.setdefault(source.locator, []).append(f"{skill.name}: {source.excerpt or ''}")
    for prefix, items in (("education", passport.education), ("project", passport.projects), ("experience", passport.experience)):
        for number, item in enumerate(items, start=1):
            found[f"{prefix}-{number}"] = [item.excerpt, *getattr(item, "technologies", [])]
    return {key: "\n".join(lines) for key, lines in found.items()}


def check_claim(claim: Claim, evidence: dict[str, str], passport: SkillPassport, match: RankedPosting | None = None) -> str | None:
    """Why a line is not backed by the evidence it cites, or None when it is."""
    revised, reason = revise_claim(claim, evidence, passport, match or _blank_match())
    if revised is None:
        return reason
    claim.text = revised.text
    return None


def revise_claim(
    claim: Claim, evidence: dict[str, str], passport: SkillPassport, match: RankedPosting
) -> tuple[Claim | None, str | None]:
    """Keep the clauses that are backed, or that are a greeting, closing, or the posting's intent line."""
    kept: list[str] = []
    first_reason: str | None = None
    for clause in _clauses(claim.text):
        reason = _clause_problem(clause, claim, evidence, passport, match)
        if reason:
            first_reason = first_reason or reason
        else:
            kept.append(clause)
    if not kept:
        return None, first_reason or "not backed by the cited evidence"
    text = kept[0] if len(kept) == 1 else ", and ".join(kept)
    return Claim(text=text, chunk_ids=claim.chunk_ids), first_reason if len(kept) < len(_clauses(claim.text)) else None


def _clauses(text: str) -> list[str]:
    parts: list[str] = []
    for sentence in _split(text) or [text.strip()]:
        parts.extend(part.strip() for part in _CLAUSE.split(sentence) if part.strip())
    return parts or [text.strip()]


def _allowed_without_evidence(clause: str, match: RankedPosting) -> bool:
    text = clause.strip()
    if _GREETING.match(text) or _CLOSING.match(text):
        return True
    role = re.escape(match.title.strip())
    company = re.escape(match.company.strip())
    return re.fullmatch(rf"I am writing to apply for the {role} position at {company}\.?", text, re.IGNORECASE) is not None


def _clause_problem(clause: str, claim: Claim, evidence: dict[str, str], passport: SkillPassport, match: RankedPosting) -> str | None:
    if clause.endswith("?") or _NOT_A_CLAIM.search(clause) or _allowed_without_evidence(clause, match):
        return None
    unknown = [chunk_id for chunk_id in claim.chunk_ids if chunk_id not in evidence]
    if unknown:
        return f"cites an id that is not in the passport: {unknown[0]}"
    if not claim.chunk_ids:
        return "a factual claim needs evidence"
    cited = "\n".join(evidence[chunk_id] for chunk_id in claim.chunk_ids)
    named = {canon(skill.name) for skill in passport.skills if any(source.locator in claim.chunk_ids for source in skill.sources)}
    for term in _terms(clause, passport):
        if canon(term) not in named and not _in_text(term, cited):
            return f"{term} is not in the cited evidence"
    for number, _unit in _YEARS.findall(clause):
        if not re.search(rf"\b{number}\s*\+?\s*(years?|yrs?|jaar)\b", cited, re.IGNORECASE):
            return f"{number} years is not in the cited evidence"
    return None


def _blank_match() -> RankedPosting:
    return RankedPosting(
        id="none",
        title="",
        company="",
        city="",
        requirements=[],
        score=0,
        display_score=0,
        breakdown=ScoreBreakdown(skills=0, semantic=0, interests=0, location=0, experience=0),
    )


def draft_application(passport: SkillPassport, match: RankedPosting) -> tuple[ApplicationDraft, list[GuardEvent]]:
    proposal = complete_structured(_draft_prompt(passport, match), ApplicationProposal)
    return draft_from_proposal(proposal, passport, match)


def draft_from_proposal(
    proposal: ApplicationProposal, passport: SkillPassport, match: RankedPosting
) -> tuple[ApplicationDraft, list[GuardEvent]]:
    evidence = evidence_map(passport)
    dropped: list[Dropped] = []

    def keep(claims: list[Claim]) -> list[Claim]:
        kept = []
        for claim in claims:
            revised, reason = revise_claim(claim, evidence, passport, match)
            if reason:
                dropped.append(Dropped(text=claim.text, reason=reason))
            if revised is not None:
                kept.append(revised)
        return kept

    highlights = keep(proposal.cv_highlights[:MAX_HIGHLIGHTS])
    paragraphs = keep(proposal.email_paragraphs)
    subject = proposal.email_subject.strip()
    draft = ApplicationDraft(
        cv_highlights=highlights,
        email_subject=subject,
        email_paragraphs=paragraphs,
        dropped=dropped,
        markdown=_markdown(match, highlights, subject, paragraphs),
    )
    cleaned, leak_events = screen_model_output(draft.markdown, passport)
    if cleaned != draft.markdown:
        draft = draft.model_copy(update={"markdown": cleaned})
    events = [GuardEvent(layer="evidence", verdict="block", detail=f"unsupported claim dropped, {item.reason}") for item in dropped]
    events.extend(leak_events)
    return draft, events


def evidence_lines(
    proposal: ApplicationProposal, passport: SkillPassport, match: RankedPosting
) -> list[dict[str, Any]]:
    """One row per model line, after the same check ``draft_from_proposal`` uses."""
    evidence = evidence_map(passport)
    rows: list[dict[str, Any]] = []
    for claim in [*proposal.cv_highlights[:MAX_HIGHLIGHTS], *proposal.email_paragraphs]:
        revised, reason = revise_claim(claim, evidence, passport, match)
        rows.append(
            {
                "line": claim.text,
                "supported": revised is not None and reason is None,
                "source": ", ".join(revised.chunk_ids) if revised and revised.chunk_ids else (reason or ""),
            }
        )
    return rows


def draft_events(passport: SkillPassport, match: RankedPosting) -> Iterator[dict[str, Any]]:
    """Yield subject/paragraph/highlight events, then evidence and done."""
    started = time.perf_counter()
    first_token_ms: float | None = None
    raw = ""
    visible = ""
    parser = DraftJsonStream()
    stop_reason_out: list[str | None] = []
    try:
        for piece in stream_structured(
            _draft_prompt(passport, match),
            ApplicationProposal,
            max_tokens=DRAFT_MAX_TOKENS,
            stop_reason_out=stop_reason_out,
        ):
            raw += piece
            shown = _visible_text(raw)
            if len(shown) <= len(visible):
                continue
            visible = shown
            for event in parser.push(visible):
                if first_token_ms is None and event["type"] != "fallback":
                    first_token_ms = (time.perf_counter() - started) * 1000
                yield event
        for event in parser.push(visible, end=True):
            if first_token_ms is None and event["type"] != "fallback":
                first_token_ms = (time.perf_counter() - started) * 1000
            yield event
        stop_reason = stop_reason_out[-1] if stop_reason_out else None
        if stop_reason == "max_tokens":
            _log.warning("draft stream stop_reason=max_tokens; output was cut off")
        else:
            _log.info("draft stream stop_reason=%s", stop_reason)
        generated_at = time.perf_counter()
        try:
            proposal = _proposal_from_stream(visible)
        except (ValidationError, StructuredOutputError, json.JSONDecodeError):
            yield {"type": "error", "message": DRAFT_FAILED}
            return
        draft, events = draft_from_proposal(proposal, passport, match)
        evidence_ms = (time.perf_counter() - generated_at) * 1000
        yield {
            "type": "evidence",
            "lines": evidence_lines(proposal, passport, match),
            "draft": draft.model_dump(),
            "guard_events": [event.model_dump() for event in events],
        }
        yield {
            "type": "done",
            "timings": {
                "first_token_ms": round(first_token_ms or 0),
                "total_ms": round((time.perf_counter() - started) * 1000),
                "evidence_ms": round(evidence_ms),
            },
        }
    except (LLMUnavailableError, StructuredOutputError, RuntimeError) as exc:
        yield {"type": "error", "message": str(exc) or type(exc).__name__}


def _draft_prompt(passport: SkillPassport, match: RankedPosting) -> str:
    evidence = evidence_map(passport)
    _meta, body = load_skill("cover-letter")
    posting = f"{match.title} at {match.company}, {match.city}\nRequirements: {', '.join(match.requirements) or 'not listed'}"
    facts = "\n".join(wrap_document(key, "passport", text) for key, text in evidence.items()) or "empty"
    return f"{body}\n\nPosting:\n{wrap_external('posting', posting)}\n\nEvidence:\n{facts}"


def _visible_text(raw: str) -> str:
    text = _THINK.sub("", raw)
    open_at = text.lower().rfind("<think>")
    if open_at >= 0:
        return text[:open_at]
    return text


def _proposal_from_stream(visible: str) -> ApplicationProposal:
    """Parse only after the stream has ended. Retry once if required fields are missing."""
    blob = visible
    try:
        blob = _json_blob(visible)
        return ApplicationProposal.model_validate_json(blob)
    except (ValidationError, StructuredOutputError):
        _log.warning("draft JSON missing required fields; retrying once")
        return complete_structured(
            f"{_REPAIR}\n\n{wrap_external('draft', blob[:4000])}",
            ApplicationProposal,
        )


def _json_blob(text: str) -> str:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise StructuredOutputError("The draft was not valid JSON.")
    return text[start : end + 1]


def _markdown(match: RankedPosting, highlights: list[Claim], subject: str, paragraphs: list[Claim]) -> str:
    def cite(claim: Claim) -> str:
        return f" _[{', '.join(claim.chunk_ids)}]_" if claim.chunk_ids else ""

    lines = [f"# Application: {match.title} at {match.company}", "", "## CV highlights", ""]
    lines += [f"- {claim.text}{cite(claim)}" for claim in highlights] or ["_No highlight passed the evidence check._"]
    lines += ["", "## Email", "", f"**Subject:** {subject}", ""]
    for claim in paragraphs:
        lines += [f"{claim.text}{cite(claim)}", ""]
    return "\n".join(lines).rstrip() + "\n"
