"""Weighted score. MATCH_WEIGHTS stay frozen; two weights are unused in v1."""

from __future__ import annotations

from app.matching.aliases import same_skill, text_covers
from app.matching.query import experience_text
from app.models.schemas import MATCH_WEIGHTS, ScoreBreakdown, SkillPassport

# Interests and location have no passport fields yet, so a perfect v1 score is
# skills + semantic + experience.
MAX_POSSIBLE = (
    MATCH_WEIGHTS["skills"] + MATCH_WEIGHTS["semantic"] + MATCH_WEIGHTS["experience"]
)


def display_score(raw: float) -> float:
    """Scale the raw weighted total onto 0..1 for the percent in the UI."""
    if MAX_POSSIBLE <= 0:
        return 0.0
    scaled = raw / MAX_POSSIBLE
    if scaled < 0:
        return 0.0
    if scaled > 1:
        return 1.0
    return scaled


def _share(requirements: list[str], hits: int) -> float:
    if not requirements:
        return 0.0
    return hits / len(requirements)


def score_posting(
    passport: SkillPassport,
    requirements: list[str],
    semantic: float,
) -> ScoreBreakdown:
    skill_names = [skill.name for skill in passport.skills]
    skill_hits = sum(
        1
        for requirement in requirements
        if any(same_skill(requirement, name) for name in skill_names)
    )
    worked = experience_text(passport)
    experience_hits = sum(
        1 for requirement in requirements if text_covers(requirement, worked)
    )
    return ScoreBreakdown(
        skills=_share(requirements, skill_hits),
        semantic=max(0.0, min(1.0, semantic)),
        interests=0.0,
        location=0.0,
        experience=_share(requirements, experience_hits),
    )
