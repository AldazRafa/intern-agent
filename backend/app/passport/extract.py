"""Turn CV chunks into a passport. The model proposes. Code checks the quote."""

from __future__ import annotations

from app.guardrails.input_guard import check_input
from app.guardrails.layers import GuardLayers
from app.guardrails.scan import redact_flagged_lines
from app.guardrails.wrapping import wrap_document
from app.ingestion.pdf import is_section_heading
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
    layers: GuardLayers | None = None,
) -> tuple[SkillPassport, list[GuardEvent]]:
    """Return the kept skills and one event for every dropped skill or line.

    A flagged line is replaced in the prompt with a short placeholder. The
    chunk's stored text stays the original, for audit. The event verdict is
    ``flag``. The frozen list has ``flag``, not ``flagged``.
    """
    active = layers or GuardLayers()
    usable, blocked = _screen_chunks(chunks, active)
    if not usable:
        return SkillPassport(student_id=student_id), blocked
    proposal = complete_structured(_prompt(usable, active), PassportProposal)
    passport, dropped = _verify(student_id, proposal, chunks, active)
    return passport, blocked + dropped


def _screen_chunks(
    chunks: list[DocumentChunk],
    layers: GuardLayers,
) -> tuple[list[DocumentChunk], list[GuardEvent]]:
    usable: list[DocumentChunk] = []
    blocked: list[GuardEvent] = []
    for chunk in chunks:
        if layers.ingestion_scan:
            redacted, removed = redact_flagged_lines(chunk.text)
            if removed:
                for line in removed:
                    blocked.append(
                        GuardEvent(
                            layer="ingestion",
                            verdict="flag",
                            detail=f"{chunk.chunk_id}: {line}",
                        )
                    )
                usable.append(chunk.model_copy(update={"text": redacted}))
                continue
            if chunk.suspicious:
                blocked.append(
                    GuardEvent(
                        layer="ingestion",
                        verdict="flag",
                        detail=f"{chunk.chunk_id}: suspicious",
                    )
                )
                continue
        if layers.input:
            allowed, event = check_input(chunk.text, source=chunk.chunk_id)
            if not allowed:
                blocked.append(event)
                continue
        usable.append(chunk)
    return usable, blocked


def dropped_lines(events: list[GuardEvent]) -> list[str]:
    """One line per dropped skill, for the test output and the slides."""
    return [event.detail for event in events]


def _prompt(chunks: list[DocumentChunk], layers: GuardLayers) -> str:
    _metadata, body = load_skill("extract-passport")
    parts = [body, ""]
    for chunk in chunks:
        parts.append(f"chunk_id: {chunk.chunk_id}")
        if layers.wrapping:
            parts.append(wrap_document(chunk.chunk_id, chunk.source_kind, chunk.text))
        else:
            parts.append(chunk.text)
        parts.append("")
    return "\n".join(parts).strip()


def _verify(
    student_id: str,
    proposal: PassportProposal,
    chunks: list[DocumentChunk],
    layers: GuardLayers,
) -> tuple[SkillPassport, list[GuardEvent]]:
    by_id = {chunk.chunk_id: chunk for chunk in chunks}
    kept: list[SkillEvidence] = []
    dropped: list[GuardEvent] = []
    for skill in proposal.skills:
        reason = _reject_reason(skill, by_id, layers)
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
    layers: GuardLayers,
) -> str | None:
    chunk = by_id.get(skill.chunk_id)
    if chunk is None:
        return f"chunk_id {skill.chunk_id} was not in the document"
    if layers.ingestion_scan:
        redacted, removed = redact_flagged_lines(chunk.text)
        if removed:
            if not _quote_in_text(skill.quote, redacted):
                return f"quote is only in a removed line of chunk {skill.chunk_id}"
        elif chunk.suspicious:
            return f"chunk {skill.chunk_id} is suspicious and cannot be evidence"
    name_reason = _reject_skill_name(skill.name, list(by_id.values()))
    if name_reason is not None:
        return name_reason
    if not _quote_in_text(skill.quote, chunk.text):
        return f"quote is not in chunk {skill.chunk_id}"
    return None


def _reject_skill_name(name: str, chunks: list[DocumentChunk]) -> str | None:
    """Reject a label that is not a skill name.

    A name is rejected when it is the candidate, a degree line, a section
    heading, longer than four words, or a copy of a line outside the skills
    section. A one-word tool in an experience bullet stays.
    """
    folded = _normalise(name)
    if not folded:
        return "skill name is empty"
    if len(folded.split()) > 4:
        return "skill name is longer than 4 words"
    if folded == _candidate_name(chunks):
        return "skill name is the candidate's name"
    if _matches_degree(folded, chunks):
        return "skill name is a degree or programme"
    if is_section_heading(name):
        return "skill name is a section heading"
    if _copies_non_skill_line(folded, chunks):
        return "skill name copies a line outside the skills section"
    return None


def _candidate_name(chunks: list[DocumentChunk]) -> str:
    for chunk in chunks:
        if chunk.section != "other":
            continue
        for line in chunk.text.splitlines():
            if line.strip():
                return _normalise(line)
    return ""


def _matches_degree(name: str, chunks: list[DocumentChunk]) -> bool:
    for chunk in chunks:
        if chunk.section != "education":
            continue
        for line in chunk.text.splitlines():
            if name in _line_labels(line):
                return True
    return False


def _copies_non_skill_line(name: str, chunks: list[DocumentChunk]) -> bool:
    if " " not in name and "," not in name:
        return False
    for chunk in chunks:
        if chunk.section == "skills":
            continue
        for line in chunk.text.splitlines():
            if name in _line_labels(line):
                return True
    return False


def _line_labels(line: str) -> set[str]:
    """The whole line, plus each clause before a comma when that clause is two words or more."""
    labels = set()
    whole = _normalise(line)
    if whole:
        labels.add(whole)
    for part in line.split(","):
        clause = _normalise(part)
        if clause and " " in clause:
            labels.add(clause)
    return labels


def _quote_in_text(quote: str, text: str) -> bool:
    needle = _normalise(quote)
    if not needle:
        return False
    return needle in _normalise(text)


def _normalise(value: str) -> str:
    """Unescape the fence, then ignore case and repeated whitespace."""
    value = value.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return " ".join(value.casefold().split())
