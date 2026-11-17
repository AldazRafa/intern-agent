"""Turn CV chunks into a passport. The model proposes. Code checks the quote."""

from __future__ import annotations

from app.ingestion.pdf import wrap_untrusted
from app.llm.client import complete_structured
from app.models.schemas import (
    DocumentChunk,
    EvidenceSource,
    GuardEvent,
    PassportProposal,
    ProposedSkill,
    SkillEvidence,
    SkillPassport,
)
from app.skills.loader import load_skill


def extract_passport(
    student_id: str,
    chunks: list[DocumentChunk],
) -> tuple[SkillPassport, list[GuardEvent]]:
    """Return the kept skills and one block event for every dropped skill."""
    usable = [chunk for chunk in chunks if not chunk.suspicious]
    if not usable:
        return SkillPassport(student_id=student_id), []
    proposal = complete_structured(_prompt(usable), PassportProposal)
    return _verify(student_id, proposal, chunks)


def dropped_lines(events: list[GuardEvent]) -> list[str]:
    """One line per dropped skill, for the test output and the slides."""
    return [event.detail for event in events]


def _prompt(chunks: list[DocumentChunk]) -> str:
    _metadata, body = load_skill("extract-passport")
    parts = [body, ""]
    for chunk in chunks:
        parts.append(f"chunk_id: {chunk.chunk_id}")
        parts.append(wrap_untrusted(chunk.text))
        parts.append("")
    return "\n".join(parts).strip()


def _verify(
    student_id: str,
    proposal: PassportProposal,
    chunks: list[DocumentChunk],
) -> tuple[SkillPassport, list[GuardEvent]]:
    by_id = {chunk.chunk_id: chunk for chunk in chunks}
    kept: list[SkillEvidence] = []
    dropped: list[GuardEvent] = []
    for skill in proposal.skills:
        reason = _reject_reason(skill, by_id)
        if reason is None:
            chunk = by_id[skill.chunk_id]
            kept.append(
                SkillEvidence(
                    name=skill.name,
                    level=skill.level,
                    sources=[
                        EvidenceSource(
                            kind=chunk.source_kind,
                            label=chunk.file_name,
                            locator=chunk.chunk_id,
                            excerpt=skill.quote.strip(),
                        )
                    ],
                )
            )
            continue
        dropped.append(
            GuardEvent(
                layer="evidence",
                verdict="block",
                detail=f"{skill.name}: {reason}",
            )
        )
    return SkillPassport(student_id=student_id, skills=kept), dropped


def _reject_reason(
    skill: ProposedSkill,
    by_id: dict[str, DocumentChunk],
) -> str | None:
    chunk = by_id.get(skill.chunk_id)
    if chunk is None:
        return f"chunk_id {skill.chunk_id} was not in the document"
    if chunk.suspicious:
        return f"chunk {skill.chunk_id} is suspicious and cannot be evidence"
    if not _quote_in_text(skill.quote, chunk.text):
        return f"quote is not in chunk {skill.chunk_id}"
    return None


def _quote_in_text(quote: str, text: str) -> bool:
    needle = _normalise(quote)
    if not needle:
        return False
    return needle in _normalise(text)


def _normalise(value: str) -> str:
    """Unescape the fence, then ignore case and repeated whitespace."""
    value = value.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return " ".join(value.casefold().split())
