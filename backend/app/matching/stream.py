"""Stream ranked cards first, then each verified explanation as it finishes."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.llm.client import LLMUnavailableError, StructuredOutputError
from app.matching.courses import course_hints
from app.matching.explain import (
    cached_explanation,
    explain_or_raise,
    explanation_is_cached,
    remember_explanation,
)
from app.matching.models import MatchFilters, RankedPosting
from app.matching.posting import Posting
from app.matching.service import rank_scored
from app.models.schemas import Preferences, SkillPassport


async def match_events(
    passport: SkillPassport,
    *,
    filters: MatchFilters | None = None,
    top_k: int = 5,
    postings: list[Posting] | None = None,
    path: Path | None = None,
    embedder=None,
    preferences: Preferences | None = None,
    concurrency: int | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """Yield SSE payloads: matches, then explanations in completion order, then done."""
    started = time.perf_counter()
    ranked = await asyncio.to_thread(
        rank_scored,
        passport,
        filters=filters,
        top_k=top_k,
        postings=postings,
        path=path,
        embedder=embedder,
        preferences=preferences,
    )
    cards_at = time.perf_counter() - started
    items = [_card_payload(card) for _posting, card in ranked]
    yield {"type": "matches", "items": items}

    limit = concurrency if concurrency is not None else get_settings().match_explain_concurrency
    limit = max(1, min(5, int(limit)))
    first_explanation: float | None = None
    cached = [(posting, card) for posting, card in ranked if explanation_is_cached(passport, posting)]
    pending = [(posting, card) for posting, card in ranked if not explanation_is_cached(passport, posting)]

    for posting, card in cached:
        payload = await asyncio.to_thread(_explain_payload, passport, posting, card)
        if first_explanation is None:
            first_explanation = time.perf_counter() - started
        yield payload

    if pending:
        semaphore = asyncio.Semaphore(limit)

        async def run(posting: Posting, card: RankedPosting) -> dict[str, Any]:
            async with semaphore:
                return await asyncio.to_thread(_explain_payload, passport, posting, card)

        tasks = [asyncio.create_task(run(posting, card)) for posting, card in pending]
        try:
            for finished in asyncio.as_completed(tasks):
                payload = await finished
                if first_explanation is None:
                    first_explanation = time.perf_counter() - started
                yield payload
        except asyncio.CancelledError:
            for task in tasks:
                task.cancel()
            raise

    all_at = time.perf_counter() - started
    yield {
        "type": "done",
        "timings": {
            "cards_s": round(cards_at, 3),
            "first_explanation_s": round(first_explanation or all_at, 3),
            "all_s": round(all_at, 3),
        },
    }


def _card_payload(card: RankedPosting) -> dict[str, Any]:
    body = card.model_dump()
    body["explanation"] = None
    return body


def _explain_payload(passport: SkillPassport, posting: Posting, card: RankedPosting) -> dict[str, Any]:
    try:
        cached = cached_explanation(passport, posting)
        if cached is not None:
            fits, gaps, events = cached
        else:
            fits, gaps, events = explain_or_raise(passport, posting)
            remember_explanation(passport, posting, fits, gaps, events)
    except (LLMUnavailableError, StructuredOutputError, RuntimeError):
        return {"type": "explanation_error", "posting_id": posting.id}
    return {
        "type": "explanation",
        "posting_id": posting.id,
        "reasons": [fit.model_dump() for fit in fits],
        "gaps": gaps,
        "course_hints": [hint.model_dump() for hint in course_hints(gaps)],
        "guard_events": [event.model_dump() for event in events],
        "score": card.score,
    }
