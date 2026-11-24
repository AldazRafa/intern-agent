"""Text we embed and search with. Built only from the verified passport."""

from __future__ import annotations

from app.models.schemas import SkillPassport


def _excerpts(passport: SkillPassport) -> list[str]:
    found: list[str] = []
    for skill in passport.skills:
        for source in skill.sources:
            if source.excerpt:
                found.append(source.excerpt)
    for item in passport.education:
        if item.excerpt:
            found.append(item.excerpt)
    for item in passport.projects:
        if item.excerpt:
            found.append(item.excerpt)
    for item in passport.experience:
        if item.excerpt:
            found.append(item.excerpt)
    return found


def passport_query(passport: SkillPassport) -> str:
    """Skills, excerpts, project and experience text, then the degree."""
    parts: list[str] = [skill.name for skill in passport.skills]
    parts.extend(_excerpts(passport))
    for item in passport.projects:
        parts.append(item.title)
        if item.description:
            parts.append(item.description)
    for item in passport.experience:
        if item.role:
            parts.append(item.role)
        if item.description:
            parts.append(item.description)
    for item in passport.education:
        parts.append(item.degree)
    return "\n".join(part for part in parts if part.strip())


def experience_text(passport: SkillPassport) -> str:
    """Project and role text. Skill names are not included."""
    parts: list[str] = []
    for item in passport.projects:
        parts.append(item.title)
        if item.description:
            parts.append(item.description)
    for item in passport.experience:
        if item.role:
            parts.append(item.role)
        if item.description:
            parts.append(item.description)
    return "\n".join(part for part in parts if part.strip())
