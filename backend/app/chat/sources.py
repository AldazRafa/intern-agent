"""The numbered sources one chat answer may cite.

Courses are retrieved with BM25 over the public CTAI catalog. Passport
skills and the chosen match come from the request, so they are untrusted
and are fenced like any other document before a model sees them.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel
from rank_bm25 import BM25Okapi

from app.matching.courses import _CATALOG, _load
from app.matching.models import RankedPosting
from app.models.schemas import SkillPassport

COURSE_K = 3
MAX_PASSPORT_SOURCES = 12
_EXCERPT = 400
_NAME_BONUS = 100.0
_WORD = re.compile(r"[a-z0-9+#.]+")
_YEARS = {
    "1ba": re.compile(r"\b(first[- ]year|year (1|one)|1ba)\b", re.IGNORECASE),
    "2ba": re.compile(r"\b(second[- ]year|year (2|two)|2ba)\b", re.IGNORECASE),
    "3ba": re.compile(r"\b(third[- ]year|year (3|three)|3ba)\b", re.IGNORECASE),
}
_STOP = frozenset(
    ["a", "an", "and", "are", "about", "at", "be", "can", "course", "courses", "cover", "covers", "do", "does", "first", "for", "from", "have", "how", "i", "in", "is", "it", "learn", "me", "my", "of", "on", "one", "or", "second", "should", "teach", "teaches", "that", "the", "third", "this", "three", "to", "two", "we", "what", "when", "where", "which", "who", "why", "will", "with", "year", "you", "your", "1", "2", "3", "1ba", "2ba", "3ba"]
)


class Source(BaseModel):
    """One thing the answer may cite as ``[n]``."""

    n: int
    kind: Literal["course", "passport", "match"]
    id: str
    label: str
    excerpt: str
    href: str | None = None


def gather(
    question: str,
    passport: SkillPassport | None,
    match: RankedPosting | None,
    *,
    catalog_path: Path | None = None,
) -> list[Source]:
    """Courses that fit the question, then the chosen match, then passport skills."""
    found = course_sources(question, catalog_path=catalog_path)
    if match is not None:
        found.append(_match_source(match))
    if passport is not None:
        found.extend(_passport_sources(passport))
    return [item.model_copy(update={"n": index}) for index, item in enumerate(found, start=1)]


def course_sources(question: str, *, k: int = COURSE_K, catalog_path: Path | None = None) -> list[Source]:
    """Top courses for the question. A course that shares no word with it is left out.

    ponytail: BM25 only. Fuse it with vectors once the catalog is ingested in Chroma (#10).
    """
    courses = _load(catalog_path or _CATALOG)
    year = _asked_year(question)
    if year:
        courses = tuple(course for course in courses if course.get("year") == year)
    asked = _keywords(question)
    if not courses or not asked:
        return []
    scores = BM25Okapi([_words(_course_text(course)) for course in courses]).get_scores(asked)
    wanted = set(asked)
    for index, course in enumerate(courses):
        name = set(_keywords(str(course.get("name", ""))))
        # A question that names the course in full must find that course first.
        if name and name <= wanted:
            scores[index] += _NAME_BONUS
    ranked = sorted(zip(scores, range(len(courses)), strict=True), key=lambda pair: (-pair[0], pair[1]))
    sources = []
    for score, index in ranked[:k]:
        if score <= 0:
            continue
        course = courses[index]
        outcomes = "; ".join(str(item.get("description", "")) for item in course.get("learning_outcomes") or [])
        excerpt = f"{course.get('year', '')}, {course.get('ects', '')} ECTS. {course.get('content', '')} Outcomes: {outcomes}"
        sources.append(
            Source(
                n=0,
                kind="course",
                id=f"course:{course.get('id', '')}",
                label=str(course.get("name", "")),
                excerpt=" ".join(excerpt.split())[:_EXCERPT],
                href=str(course.get("source_url") or "") or None,
            )
        )
    return sources


def _course_text(course: dict) -> str:
    outcomes = " ".join(str(item.get("description", "")) for item in course.get("learning_outcomes") or [])
    return f"{course.get('name', '')} {course.get('content', '')} {outcomes}"


def _words(text: str) -> list[str]:
    """Lower-case words. ``c#``, ``c++`` and ``.net`` stay whole; other punctuation is dropped."""
    return [word.rstrip(".") for word in _WORD.findall(text.lower()) if word.strip(".")]


def _keywords(text: str) -> list[str]:
    """Question words that carry meaning. Filler words would match every course."""
    return [word for word in _words(text) if word not in _STOP]


def _asked_year(question: str) -> str | None:
    """``1ba`` when the question names a year (first year, year 1, 1ba), else None."""
    for year, pattern in _YEARS.items():
        if pattern.search(question):
            return year
    return None


def _passport_sources(passport: SkillPassport) -> list[Source]:
    sources = []
    for skill in passport.skills[:MAX_PASSPORT_SOURCES]:
        first = skill.sources[0]
        level = f" ({skill.level})" if skill.level else ""
        sources.append(
            Source(
                n=0,
                kind="passport",
                id=f"passport:{skill.name}",
                label=f"Passport skill: {skill.name}{level}",
                excerpt=(first.excerpt or "")[:_EXCERPT],
            )
        )
    return sources


def _match_source(match: RankedPosting) -> Source:
    fits = "; ".join(fit.reason for fit in match.fits) or "none checked"
    gaps = ", ".join(match.gaps) or "none"
    requirements = ", ".join(match.requirements) or "not listed"
    parts = match.breakdown
    excerpt = (
        f"Shown score {round(match.display_score * 100)}%. "
        f"Parts: skills {parts.skills:.2f}, semantic {parts.semantic:.2f}, experience {parts.experience:.2f}, "
        f"interests {parts.interests:.2f}, location {parts.location:.2f}. "
        f"Requirements: {requirements}. Fits: {fits}. Missing: {gaps}."
    )
    return Source(
        n=0,
        kind="match",
        id=f"match:{match.id}",
        label=f"Match: {match.title} at {match.company}, {match.city}",
        excerpt=excerpt[: _EXCERPT * 2],
    )
