"""Application Agent (#18).

Draft CV highlights and an application email for one chosen match. The model must cite
an evidence id for every line. Code then keeps a line only when every skill and every
number of years it names is in the evidence it cites. Nothing is sent anywhere: the
student reads the draft and downloads it as markdown.
"""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

from app.guardrails.output_guard import _NOT_A_CLAIM, _YEARS, _in_text, _split, _terms
from app.guardrails.wrapping import wrap_document, wrap_external
from app.llm.client import complete_structured
from app.matching.aliases import canon
from app.matching.models import RankedPosting
from app.models.schemas import GuardEvent, SkillPassport
from app.skills.loader import load_skill

MAX_HIGHLIGHTS = 6


class Claim(BaseModel):
    text: str
    chunk_ids: list[str] = Field(default_factory=list)


class ApplicationProposal(BaseModel):
    """The model's draft. Nothing here is kept until the evidence check passes."""

    cv_highlights: list[Claim]
    email_subject: str
    email_paragraphs: list[Claim]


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


def check_claim(claim: Claim, evidence: dict[str, str], passport: SkillPassport) -> str | None:
    """Why a line is not backed by the evidence it cites, or None when it is."""
    unknown = [chunk_id for chunk_id in claim.chunk_ids if chunk_id not in evidence]
    if unknown:
        return f"cites an id that is not in the passport: {unknown[0]}"
    cited = "\n".join(evidence[chunk_id] for chunk_id in claim.chunk_ids)
    named = {canon(skill.name) for skill in passport.skills if any(s.locator in claim.chunk_ids for s in skill.sources)}
    for sentence in _split(claim.text):
        if sentence.endswith("?") or _NOT_A_CLAIM.search(sentence):
            continue
        for term in _terms(sentence, passport):
            if canon(term) not in named and not _in_text(term, cited):
                return f"{term} is not in the cited evidence"
        for number, _unit in _YEARS.findall(sentence):
            if not re.search(rf"\b{number}\s*\+?\s*(years?|yrs?|jaar)\b", cited, re.IGNORECASE):
                return f"{number} years is not in the cited evidence"
    return None


def draft_application(passport: SkillPassport, match: RankedPosting) -> tuple[ApplicationDraft, list[GuardEvent]]:
    evidence = evidence_map(passport)
    _meta, body = load_skill("cover-letter")
    posting = f"{match.title} at {match.company}, {match.city}\nRequirements: {', '.join(match.requirements) or 'not listed'}"
    facts = "\n".join(wrap_document(key, "passport", text) for key, text in evidence.items()) or "empty"
    proposal = complete_structured(f"{body}\n\nPosting:\n{wrap_external('posting', posting)}\n\nEvidence:\n{facts}", ApplicationProposal)

    dropped: list[Dropped] = []

    def keep(claims: list[Claim]) -> list[Claim]:
        kept = []
        for claim in claims:
            reason = check_claim(claim, evidence, passport)
            if reason:
                dropped.append(Dropped(text=claim.text, reason=reason))
            else:
                kept.append(claim)
        return kept

    highlights = keep(proposal.cv_highlights[:MAX_HIGHLIGHTS])
    paragraphs = keep(proposal.email_paragraphs)
    draft = ApplicationDraft(
        cv_highlights=highlights,
        email_subject=proposal.email_subject.strip(),
        email_paragraphs=paragraphs,
        dropped=dropped,
        markdown=_markdown(match, highlights, proposal.email_subject.strip(), paragraphs),
    )
    events = [GuardEvent(layer="evidence", verdict="block", detail=f"unsupported claim dropped, {item.reason}") for item in dropped]
    return draft, events


def _markdown(match: RankedPosting, highlights: list[Claim], subject: str, paragraphs: list[Claim]) -> str:
    def cite(claim: Claim) -> str:
        return f" _[{', '.join(claim.chunk_ids)}]_" if claim.chunk_ids else ""

    lines = [f"# Application: {match.title} at {match.company}", "", "## CV highlights", ""]
    lines += [f"- {claim.text}{cite(claim)}" for claim in highlights] or ["_No highlight passed the evidence check._"]
    lines += ["", "## Email", "", f"**Subject:** {subject}", ""]
    for claim in paragraphs:
        lines += [f"{claim.text}{cite(claim)}", ""]
    return "\n".join(lines).rstrip() + "\n"
