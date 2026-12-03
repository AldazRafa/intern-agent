"""Rank starter postings for one passport."""

from __future__ import annotations

from pathlib import Path

from app.matching.courses import course_hints
from app.matching.explain import explain_posting
from app.matching.models import MatchFilters, MatchesResponse, RankedPosting
from app.matching.posting import Posting, load_postings
from app.matching.query import passport_query
from app.matching.rankers import rank_postings
from app.matching.score import display_score, score_posting
from app.models.schemas import GuardEvent, Preferences, SkillPassport
from app.rag.embeddings import embed_texts
from app.rag.ingest import COLLECTION, ingest_postings
from app.rag.vector_store import get_collection, reset_collection


def match(
    passport: SkillPassport,
    *,
    filters: MatchFilters | None = None,
    top_k: int = 5,
    postings: list[Posting] | None = None,
    path: Path | None = None,
    embedder=None,
    explain: bool = True,
    preferences: Preferences | None = None,
) -> MatchesResponse:
    """Score every posting that passes the filters, then explain the top ones."""
    ranked = rank_scored(
        passport,
        filters=filters,
        top_k=top_k,
        postings=postings,
        path=path,
        embedder=embedder,
        preferences=preferences,
    )
    events: list[GuardEvent] = []
    matches: list[RankedPosting] = []
    for posting, card in ranked:
        if explain:
            fits, gaps, posting_events = explain_posting(passport, posting)
            events.extend(posting_events)
            card = card.model_copy(
                update={"fits": fits, "gaps": gaps, "course_hints": course_hints(gaps)}
            )
        matches.append(card)
    return MatchesResponse(matches=matches, guard_events=events)


def rank_scored(
    passport: SkillPassport,
    *,
    filters: MatchFilters | None = None,
    top_k: int = 5,
    postings: list[Posting] | None = None,
    path: Path | None = None,
    embedder=None,
    preferences: Preferences | None = None,
) -> list[tuple[Posting, RankedPosting]]:
    """Rank and score without calling the explanation model."""
    chosen = postings if postings is not None else load_postings()
    vectors = embedder or embed_texts
    _ensure_ingested(chosen, path, vectors)
    allowed = [posting for posting in chosen if _allows(posting, filters)]
    ranked = rank_postings(
        passport_query(passport),
        allowed,
        path=path,
        embedder=vectors,
        method="rrf",
    )
    scored: list[tuple[Posting, float, object]] = []
    for posting, semantic in ranked:
        breakdown = score_posting(
            passport, posting.requirements, semantic, posting=posting, preferences=preferences
        )
        scored.append((posting, semantic, breakdown))
    scored.sort(key=lambda item: (-item[2].weighted_total(), item[0].id))
    cards: list[tuple[Posting, RankedPosting]] = []
    for posting, _semantic, breakdown in scored[:top_k]:
        raw = breakdown.weighted_total()
        cards.append(
            (
                posting,
                RankedPosting(
                    id=posting.id,
                    title=posting.title,
                    company=posting.company,
                    city=posting.city,
                    country=posting.country,
                    type=posting.type,
                    url=posting.url,
                    source=posting.source,
                    requirements=posting.requirements,
                    score=raw,
                    display_score=display_score(raw, preferences_scored=preferences is not None),
                    breakdown=breakdown,
                    fits=[],
                    gaps=[],
                    course_hints=[],
                ),
            )
        )
    return cards


def _ensure_ingested(postings: list[Posting], path: Path | None, embedder) -> None:
    expected = len(postings) * 2
    collection = get_collection(COLLECTION, path=path)
    if collection.count() == expected:
        return
    reset_collection(COLLECTION, path=path)
    ingest_postings(postings, path=path, embedder=embedder)


def _allows(posting: Posting, filters: MatchFilters | None) -> bool:
    if filters is None:
        return True
    if filters.type and posting.type.casefold() != filters.type.casefold():
        return False
    if filters.city and posting.city.casefold() != filters.city.casefold():
        return False
    if filters.country and posting.country.casefold() != filters.country.casefold():
        return False
    return True
