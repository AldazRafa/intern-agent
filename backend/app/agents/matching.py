"""Matching Agent.

Score each candidate with fixed weights, then ask the LLM to rerank and
explain. Weights: 0.40 skills, 0.25 semantic, 0.15 interests, 0.10 location,
0.10 experience. The explanation must name skill gaps.
"""

from app.models import Internship, Match, Preferences, SkillPassport


def rank(
    preferences: Preferences,
    passport: SkillPassport,
    internships: list[Internship],
) -> list[Match]:
    """TODO: compute weighted scores, rerank with the LLM, and return matches."""
    raise NotImplementedError
