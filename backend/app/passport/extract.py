"""Turn CV chunks into a passport. The model proposes. Code checks the quote."""

from __future__ import annotations

import logging
import unicodedata

from app.guardrails.input_guard import check_input
from app.guardrails.layers import GuardLayers
from app.guardrails.scan import redact_flagged_lines
from app.guardrails.wrapping import wrap_document
from app.ingestion.pdf import is_section_heading
from app.llm.client import (
    LLMUnavailableError,
    StructuredOutputError,
    complete_structured,
)
from app.models.schemas import (
    DocumentChunk,
    EducationItem,
    EvidenceSource,
    ExperienceItem,
    GuardEvent,
    PassportProposal,
    ProjectItem,
    ProposedEducation,
    ProposedExperience,
    ProposedProject,
    ProposedSkill,
    SectionsProposal,
    SkillEvidence,
    SkillPassport,
)
from app.skills.loader import load_skill

logger = logging.getLogger(__name__)

MAX_SECTION_ITEMS = 10
MAX_EXCERPT_CHARS = 300
_SECTION_NAMES = ("education", "projects", "experience")
_BUILDING_WORDS = frozenset({"built", "trained", "developed"})
_LIST_BULLETS = "•·∙●◦‣⁃"
_DASHES = str.maketrans(
    {
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2015": "-",
        "\u2212": "-",
    }
)
_QUOTES = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201a": "'",
        "\u201b": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u201e": '"',
        "\u201f": '"',
        "\u00ab": '"',
        "\u00bb": '"',
    }
)
_BULLETS = str.maketrans(
    {
        "\u2022": " ",
        "\u00b7": " ",
        "\u2219": " ",
        "\u25cf": " ",
        "\u25e6": " ",
        "\u2023": " ",
        "\u2043": " ",
    }
)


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
    education, projects, experience, section_events = _sections(usable, chunks, active)
    proposal = complete_structured(
        _prompt(usable, active, "extract-passport"),
        PassportProposal,
    )
    passport, dropped = _verify(student_id, proposal, chunks, active)
    passport.education = education
    passport.projects = projects
    passport.experience = experience
    return passport, blocked + dropped + section_events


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


def _prompt(
    chunks: list[DocumentChunk],
    layers: GuardLayers,
    skill_name: str,
    *,
    with_section: bool = False,
) -> str:
    _metadata, body = load_skill(skill_name)
    parts = [body, ""]
    for chunk in chunks:
        parts.append(f"chunk_id: {chunk.chunk_id}")
        if with_section:
            parts.append(f"section: {chunk.section}")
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
    seen: set[str] = set()
    for skill in proposal.skills:
        reason = _reject_reason(skill, by_id, layers)
        if reason is None:
            _append_skill(skill, by_id, kept, seen)
            continue
        if reason == "skill name is a section heading":
            parts = _skill_list_items(skill.quote)
            if parts:
                for part in parts:
                    candidate = ProposedSkill(
                        name=part,
                        quote=skill.quote,
                        chunk_id=skill.chunk_id,
                    )
                    part_reason = _reject_reason(candidate, by_id, layers)
                    if part_reason is None and not _quote_in_text(part, skill.quote):
                        part_reason = "skill is not in the excerpt"
                    if part_reason is None:
                        _append_skill(candidate, by_id, kept, seen)
                        continue
                    dropped.append(_block(part, part_reason))
                continue
        dropped.append(_block(skill.name, reason))
    return SkillPassport(student_id=student_id, skills=kept), dropped


def _append_skill(
    skill: ProposedSkill,
    by_id: dict[str, DocumentChunk],
    kept: list[SkillEvidence],
    seen: set[str],
) -> None:
    folded = _normalise(skill.name)
    if folded in seen:
        return
    seen.add(folded)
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


def _skill_list_items(quote: str) -> list[str]:
    """Split a heading's excerpt when it is a list. Otherwise return nothing."""
    if "," in quote:
        parts = quote.split(",")
    elif "|" in quote:
        parts = quote.split("|")
    elif any(mark in quote for mark in _LIST_BULLETS):
        parts = quote.translate(str.maketrans({mark: "\n" for mark in _LIST_BULLETS})).splitlines()
    else:
        return []
    items: list[str] = []
    for part in parts:
        text = part.strip()
        if ":" in text:
            head, tail = text.split(":", 1)
            if is_section_heading(head):
                text = tail.strip()
        text = text.strip(" \t•·∙●◦‣⁃|-–—*")
        if text.casefold().startswith("and "):
            text = text[4:].strip()
        if text:
            items.append(text)
    return items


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
    """Unescape, then compare case, space, dashes, bullets, quotes, and ligatures.

    The match is still exact after that cleanup. ``ﬁ`` and ``fi`` are the same
    word. An en dash and a hyphen are the same mark.
    """
    value = value.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    value = unicodedata.normalize("NFKC", value)
    value = value.translate(_DASHES).translate(_QUOTES).translate(_BULLETS)
    return " ".join(value.casefold().split())


def _sections(
    usable: list[DocumentChunk],
    chunks: list[DocumentChunk],
    layers: GuardLayers,
) -> tuple[list[EducationItem], list[ProjectItem], list[ExperienceItem], list[GuardEvent]]:
    """Second call. A failure keeps the skills and records one flag.

    A heading that came back empty is retried once. The parser already stored
    that heading as ``chunk.section`` via ``is_section_heading``.
    """
    headed = _headed_sections(chunks)
    if not headed:
        return [], [], [], []
    proposal = _call_sections(usable, layers, "")
    if proposal is None:
        return [], [], [], [_sections_unavailable()]
    retried = _retry_empty(proposal, usable, layers, headed)
    education, projects, experience, events = _keep_all(proposal, chunks, layers, headed)
    still_empty = _empty_headed(
        headed,
        {"education": education, "projects": projects, "experience": experience},
    )
    if still_empty and not retried:
        logger.info("sections retry: %s", ", ".join(still_empty))
        reminder = _retry_reminder(still_empty)
        retried_proposal = _call_sections(usable, layers, reminder)
        if retried_proposal is not None:
            for name in still_empty:
                setattr(proposal, name, getattr(retried_proposal, name))
            education, projects, experience, events = _keep_all(
                proposal, chunks, layers, headed
            )
    return education, projects, experience, events


def _call_sections(
    usable: list[DocumentChunk],
    layers: GuardLayers,
    reminder: str,
) -> SectionsProposal | None:
    relevant = [chunk for chunk in usable if chunk.section in _SECTION_NAMES]
    prompt = _prompt(relevant, layers, "extract-sections", with_section=True)
    if reminder:
        prompt = f"{prompt}\n\n{reminder}"
    try:
        proposal = complete_structured(prompt, SectionsProposal)
    except (StructuredOutputError, LLMUnavailableError):
        logger.info("sections call failed")
        return None
    if not isinstance(proposal, SectionsProposal):
        logger.info("sections call failed")
        return None
    return proposal


def _retry_empty(
    proposal: SectionsProposal,
    usable: list[DocumentChunk],
    layers: GuardLayers,
    headed: set[str],
) -> bool:
    """Retry once when the model returned nothing for a heading that is present."""
    missing = _empty_headed(
        headed,
        {
            "education": proposal.education,
            "projects": proposal.projects,
            "experience": proposal.experience,
        },
    )
    if not missing:
        return False
    logger.info("sections retry: %s", ", ".join(missing))
    retried = _call_sections(usable, layers, _retry_reminder(missing))
    if retried is not None:
        for name in missing:
            setattr(proposal, name, getattr(retried, name))
    return True


def _empty_headed(headed: set[str], lists: dict[str, list]) -> list[str]:
    return [name for name in _SECTION_NAMES if name in headed and not lists[name]]


def _retry_reminder(missing: list[str]) -> str:
    return (
        "Reminder: these CV headings are present and you returned no usable items: "
        + ", ".join(missing)
        + ". Copy each item from that heading's chunk. "
        + "The excerpt must contain the institution and the degree, the project title, "
        + "or the organization. Do not invent any."
    )


def _keep_all(
    proposal: SectionsProposal,
    chunks: list[DocumentChunk],
    layers: GuardLayers,
    headed: set[str],
) -> tuple[list[EducationItem], list[ProjectItem], list[ExperienceItem], list[GuardEvent]]:
    education, education_events = _keep_education(proposal.education, chunks, layers, headed)
    projects, project_events = _keep_projects(proposal.projects, chunks, layers, headed)
    experience, experience_events = _keep_experience(
        proposal.experience, chunks, layers, headed
    )
    return (
        education,
        projects,
        experience,
        education_events + project_events + experience_events,
    )


def _sections_unavailable() -> GuardEvent:
    return GuardEvent(layer="evidence", verdict="flag", detail="sections unavailable")


def _headed_sections(chunks: list[DocumentChunk]) -> set[str]:
    return {chunk.section for chunk in chunks if chunk.section in _SECTION_NAMES}


def _keep_education(
    proposed: list[ProposedEducation],
    chunks: list[DocumentChunk],
    layers: GuardLayers,
    headed: set[str],
) -> tuple[list[EducationItem], list[GuardEvent]]:
    if "education" not in headed:
        return [], _absent("education", proposed)
    kept: list[EducationItem] = []
    dropped: list[GuardEvent] = []
    for item in proposed:
        label = item.degree.strip() or item.institution.strip() or "education"
        excerpt, reason = _excerpt_for_fields(
            item.chunk_id,
            item.excerpt,
            [(item.institution, "institution"), (item.degree, "degree")],
            chunks,
            layers,
        )
        if excerpt is None:
            dropped.append(_block(label, reason or "excerpt was rejected"))
            continue
        reason = _reject_label(item.degree, chunks)
        if reason is not None:
            dropped.append(_block(label, reason))
            continue
        kept.append(
            EducationItem(
                institution=item.institution.strip(),
                degree=item.degree.strip(),
                field=_quoted_or_none(item.field, excerpt),
                start=_quoted_or_none(item.start, excerpt),
                end=_quoted_or_none(item.end, excerpt),
                excerpt=excerpt,
            )
        )
    return _dedupe_education(kept), dropped


def _keep_projects(
    proposed: list[ProposedProject],
    chunks: list[DocumentChunk],
    layers: GuardLayers,
    headed: set[str],
) -> tuple[list[ProjectItem], list[GuardEvent]]:
    from_experience = "projects" not in headed
    kept: list[ProjectItem] = []
    dropped: list[GuardEvent] = []
    for item in proposed:
        if from_experience and not _building_experience_bullet(item, chunks):
            dropped.append(_flag("no project section"))
            continue
        label = item.title.strip() or "project"
        excerpt, reason = _excerpt_for_fields(
            item.chunk_id,
            item.excerpt,
            [(item.title, "title")],
            chunks,
            layers,
        )
        if excerpt is None:
            dropped.append(_block(label, reason or "excerpt was rejected"))
            continue
        reason = _reject_label(item.title, chunks)
        if reason is not None:
            dropped.append(_block(label, reason))
            continue
        technologies = [
            tech.strip()
            for tech in item.technologies
            if tech.strip() and _quote_in_text(tech, excerpt)
        ]
        kept.append(
            ProjectItem(
                title=item.title.strip(),
                description=_quoted_or_none(item.description, excerpt),
                technologies=technologies,
                excerpt=excerpt,
            )
        )
    return _dedupe_projects(kept), dropped


def _keep_experience(
    proposed: list[ProposedExperience],
    chunks: list[DocumentChunk],
    layers: GuardLayers,
    headed: set[str],
) -> tuple[list[ExperienceItem], list[GuardEvent]]:
    if "experience" not in headed:
        return [], _absent("experience", proposed)
    kept: list[ExperienceItem] = []
    dropped: list[GuardEvent] = []
    for item in proposed:
        label = item.organization.strip() or "experience"
        excerpt, reason = _excerpt_for_fields(
            item.chunk_id,
            item.excerpt,
            [(item.organization, "organization")],
            chunks,
            layers,
        )
        if excerpt is None:
            dropped.append(_block(label, reason or "excerpt was rejected"))
            continue
        kept.append(
            ExperienceItem(
                organization=item.organization.strip(),
                role=_quoted_or_none(item.role, excerpt),
                start=_quoted_or_none(item.start, excerpt),
                end=_quoted_or_none(item.end, excerpt),
                description=_quoted_or_none(item.description, excerpt),
                excerpt=excerpt,
            )
        )
    return _dedupe_experience(kept), dropped


def _building_experience_bullet(
    item: ProposedProject,
    chunks: list[DocumentChunk],
) -> bool:
    """A project may be an experience bullet that says what the student built."""
    by_id = {chunk.chunk_id: chunk for chunk in chunks}
    chunk = by_id.get(item.chunk_id)
    if chunk is None or chunk.section != "experience":
        return False
    words = {word.strip(".,;:()[]") for word in _normalise(item.excerpt).split()}
    return bool(words & _BUILDING_WORDS)


def _absent(kind: str, proposed: list) -> list[GuardEvent]:
    if not proposed:
        return []
    return [_block(kind, f"no {kind} section in the CV")]


def _checked_excerpt(
    chunk_id: str,
    excerpt: str,
    chunks: list[DocumentChunk],
    layers: GuardLayers,
) -> tuple[str | None, str | None]:
    """Return the stored excerpt, or a reason. The quote is checked in full, then clipped."""
    by_id = {chunk.chunk_id: chunk for chunk in chunks}
    chunk = by_id.get(chunk_id)
    if chunk is None:
        return None, f"chunk_id {chunk_id} was not in the document"
    if layers.ingestion_scan:
        redacted, removed = redact_flagged_lines(chunk.text)
        if removed:
            if not _quote_in_text(excerpt, redacted):
                return None, f"excerpt is only in a removed line of chunk {chunk_id}"
        elif chunk.suspicious:
            return None, f"chunk {chunk_id} is suspicious and cannot be evidence"
    if not _quote_in_text(excerpt, chunk.text):
        return None, f"excerpt is not in chunk {chunk_id}"
    return _clip(excerpt), None


def _reject_label(label: str, chunks: list[DocumentChunk]) -> str | None:
    """A degree or project title. The four-word skill rule does not apply here."""
    folded = _normalise(label)
    if not folded:
        return "label is empty"
    if len(folded.split()) > 12:
        return "label is longer than 12 words"
    if folded == _candidate_name(chunks):
        return "label is the candidate's name"
    if is_section_heading(label):
        return "label is a section heading"
    return None


def _excerpt_for_fields(
    chunk_id: str,
    excerpt: str,
    required: list[tuple[str, str]],
    chunks: list[DocumentChunk],
    layers: GuardLayers,
) -> tuple[str | None, str | None]:
    """Keep a quote that contains the required words.

    The model's excerpt must be in the chunk. When a short chunk also contains
    the institution, degree, title, or organization, that whole chunk is stored
    so the quote still supports the label.
    """
    stored, reason = _checked_excerpt(chunk_id, excerpt, chunks, layers)
    if stored is None:
        return None, reason
    for value, what in required:
        if not value.strip():
            return None, f"{what} is empty"
    source = _evidence_text(
        next(chunk for chunk in chunks if chunk.chunk_id == chunk_id),
        layers,
    )
    for value, what in required:
        if not _quote_in_text(value, source):
            return None, f"{what} is not in the excerpt"
    if all(_quote_in_text(value, stored) for value, _what in required):
        return stored, None
    whole = _clip(source)
    if all(_quote_in_text(value, whole) for value, _what in required):
        return whole, None
    missing = next(
        what for value, what in required if not _quote_in_text(value, whole)
    )
    return None, f"{missing} is not in the excerpt"


def _evidence_text(chunk: DocumentChunk, layers: GuardLayers) -> str:
    if layers.ingestion_scan:
        redacted, removed = redact_flagged_lines(chunk.text)
        if removed:
            return redacted
    return chunk.text


def _quoted_or_none(value: str | None, excerpt: str) -> str | None:
    if value is None or not value.strip():
        return None
    if _quote_in_text(value, excerpt):
        return value.strip()
    return None


def _clip(excerpt: str) -> str:
    text = " ".join(excerpt.split())
    if len(text) <= MAX_EXCERPT_CHARS:
        return text
    return text[:MAX_EXCERPT_CHARS].rstrip()


def _dedupe_education(items: list[EducationItem]) -> list[EducationItem]:
    return _dedupe(
        items,
        lambda item: f"{_normalise(item.institution)}\n{_normalise(item.degree)}",
    )


def _dedupe_projects(items: list[ProjectItem]) -> list[ProjectItem]:
    return _dedupe(items, lambda item: _normalise(item.title))


def _dedupe_experience(items: list[ExperienceItem]) -> list[ExperienceItem]:
    return _dedupe(
        items,
        lambda item: f"{_normalise(item.organization)}\n{_normalise(item.role or '')}",
    )


def _dedupe(items: list, key_of) -> list:
    chosen: dict[str, object] = {}
    order: list[str] = []
    for item in items:
        key = key_of(item)
        current = chosen.get(key)
        if current is None:
            chosen[key] = item
            order.append(key)
            continue
        if len(item.excerpt) > len(current.excerpt):
            chosen[key] = item
    return [chosen[key] for key in order][:MAX_SECTION_ITEMS]


def _block(label: str, reason: str) -> GuardEvent:
    return GuardEvent(layer="evidence", verdict="block", detail=f"{label}: {reason}")


def _flag(detail: str) -> GuardEvent:
    return GuardEvent(layer="evidence", verdict="flag", detail=detail)
