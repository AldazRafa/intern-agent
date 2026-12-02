"""Weighted score. MATCH_WEIGHTS stay frozen.

Without saved preferences, interests and location stay 0 and are left out of
the displayed percent. With preferences, both are 0 or 1 and their weights
count in the percent.
"""

from __future__ import annotations

import re

from app.data.clean_vacancies import role_domain
from app.matching.aliases import same_skill, text_covers
from app.matching.posting import Posting
from app.matching.query import experience_text
from app.models.schemas import MATCH_WEIGHTS, Preferences, ScoreBreakdown, SkillPassport

# Skills, semantic and experience. A perfect score with no preferences is 0.75.
MAX_POSSIBLE = (
    MATCH_WEIGHTS["skills"] + MATCH_WEIGHTS["semantic"] + MATCH_WEIGHTS["experience"]
)
# Wizard labels on the left, the spellings in data/jobs/postings.json on the right.
_CITY_ALIASES = {
    "antwerp": "antwerpen",
    "antwerpen": "antwerpen",
    "bruges": "brugge",
    "brugge": "brugge",
    "brussels": "brussel",
    "brussel": "brussel",
    "bruxelles": "brussel",
    "ghent": "gent",
    "gent": "gent",
    "gand": "gent",
    "leuven": "leuven",
    "louvain": "leuven",
}
_REMOTE = re.compile(r"\b(remote|homeoffice|home office|anywhere|telework|télétravail|teletravail)\b", re.I)


def possible_total(*, preferences_scored: bool = False) -> float:
    """Sum the weights of the parts that were actually scored."""
    total = MAX_POSSIBLE
    if preferences_scored:
        total += MATCH_WEIGHTS["interests"] + MATCH_WEIGHTS["location"]
    return total


def display_score(raw: float, *, preferences_scored: bool = False) -> float:
    """Scale the raw weighted total onto 0..1 for the percent in the UI."""
    maximum = possible_total(preferences_scored=preferences_scored)
    if maximum <= 0:
        return 0.0
    scaled = raw / maximum
    if scaled < 0:
        return 0.0
    if scaled > 1:
        return 1.0
    return scaled


def _share(requirements: list[str], hits: int) -> float:
    if not requirements:
        return 0.0
    return hits / len(requirements)


def _canonical_city(name: str) -> str:
    folded = name.casefold().strip()
    return _CITY_ALIASES.get(folded, folded)


def _is_remote(posting: Posting) -> bool:
    return _REMOTE.search(f"{posting.city} {posting.title}") is not None


def _location_score(posting: Posting | None, preferences: Preferences | None) -> float:
    if preferences is None or posting is None:
        return 0.0
    if preferences.remote_ok and _is_remote(posting):
        return 1.0
    city = _canonical_city(posting.city)
    chosen = {_canonical_city(name) for name in preferences.locations}
    if city and city in chosen:
        return 1.0
    return 0.0


def _interest_score(posting: Posting | None, preferences: Preferences | None) -> float:
    """1 when the title's role domain is one of the chosen domains. The wizard has no interests list."""
    if preferences is None or posting is None:
        return 0.0
    domain = role_domain(posting.title)
    if domain and domain in preferences.domains:
        return 1.0
    return 0.0


def score_posting(
    passport: SkillPassport,
    requirements: list[str],
    semantic: float,
    posting: Posting | None = None,
    preferences: Preferences | None = None,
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
        interests=_interest_score(posting, preferences),
        location=_location_score(posting, preferences),
        experience=_share(requirements, experience_hits),
    )
