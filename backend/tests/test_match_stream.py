"""Streaming match explanations. The LLM is always faked."""

from __future__ import annotations

import asyncio
import json
import time

import pytest
from fastapi.testclient import TestClient

from app.llm.client import StructuredOutputError
from app.main import app
from app.matching.explain import (
    MatchExplanation,
    ProposedFit,
    clear_explain_cache,
    remember_explanation,
)
from app.matching.models import FitReason, RankedPosting
from app.matching.posting import load_postings
from app.matching.stream import match_events
from app.models.schemas import EvidenceSource, ScoreBreakdown, SkillEvidence, SkillPassport
from app.matching.score import display_score

client = TestClient(app)
_WORDS = ("python", "sql", "flower", "bread")


@pytest.fixture(autouse=True)
def _empty_cache() -> None:
    clear_explain_cache()
    yield
    clear_explain_cache()


def _embed(texts: list[str]) -> list[list[float]]:
    vectors = []
    for text in texts:
        folded = text.lower()
        vectors.append([1.0 if word in folded else 0.01 for word in _WORDS])
    return vectors


def _skill(name: str, excerpt: str = "Python, SQL, git") -> SkillEvidence:
    return SkillEvidence(
        name=name,
        sources=[EvidenceSource(kind="cv", label="cv", locator="cv", excerpt=excerpt)],
    )


def _passport() -> SkillPassport:
    return SkillPassport(student_id="lotte", skills=[_skill("Python"), _skill("SQL")])


def _pair():
    wanted = {"starter-data-python", "starter-florist"}
    return [posting for posting in load_postings() if posting.id in wanted]


def _collect(tmp_path, **kwargs):
    async def go():
        events = []
        async for event in match_events(
            _passport(),
            postings=_pair(),
            path=tmp_path,
            embedder=_embed,
            top_k=2,
            **kwargs,
        ):
            events.append(event)
        return events

    return asyncio.run(go())


def _fit(posting_id: str) -> tuple[list[FitReason], list[str], list]:
    return [FitReason(reason=f"Python on the CV for {posting_id}", cite="Python")], [], []


def test_explanations_arrive_in_completion_order(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake(passport, posting):
        delay = {"starter-data-python": 0.08, "starter-florist": 0.02}[posting.id]
        time.sleep(delay)
        return _fit(posting.id)

    monkeypatch.setattr("app.matching.stream.explain_or_raise", fake)
    events = _collect(tmp_path, concurrency=5)
    kinds = [event["type"] for event in events]
    assert kinds[0] == "matches"
    assert events[0]["items"][0]["explanation"] is None
    assert {item["id"] for item in events[0]["items"]} == {"starter-data-python", "starter-florist"}
    explanations = [event for event in events if event["type"] == "explanation"]
    assert [event["posting_id"] for event in explanations] == ["starter-florist", "starter-data-python"]
    assert events[-1]["type"] == "done"
    assert events[-1]["timings"]["all_s"] - events[-1]["timings"]["cards_s"] < 0.25


def test_one_failure_does_not_stop_the_others(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake(passport, posting):
        if posting.id == "starter-florist":
            raise StructuredOutputError("no")
        return _fit(posting.id)

    monkeypatch.setattr("app.matching.stream.explain_or_raise", fake)
    events = _collect(tmp_path, concurrency=5)
    kinds = {event["type"] for event in events}
    assert "explanation_error" in kinds
    assert "explanation" in kinds
    error = next(event for event in events if event["type"] == "explanation_error")
    assert error["posting_id"] == "starter-florist"
    ok = next(event for event in events if event["type"] == "explanation")
    assert ok["posting_id"] == "starter-data-python"
    assert events[-1]["type"] == "done"


def test_cached_explanations_are_emitted_before_slow_ones(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    florist = next(item for item in _pair() if item.id == "starter-florist")
    remember_explanation(_passport(), florist, *_fit(florist.id))

    def fake(passport, posting):
        time.sleep(0.06)
        return _fit(posting.id)

    monkeypatch.setattr("app.matching.stream.explain_or_raise", fake)
    events = _collect(tmp_path, concurrency=5)
    explanations = [event for event in events[1:] if event["type"] in {"explanation", "explanation_error"}]
    assert explanations[0]["posting_id"] == "starter-florist"
    assert explanations[0]["type"] == "explanation"
    assert explanations[1]["posting_id"] == "starter-data-python"


def test_rate_limit_retries_once(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.matching.explain import _complete_explanation

    calls = {"n": 0}

    def flaky(prompt, schema, system=None, **_kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("The Claude API rate limit was hit; try again in a minute.")
        return MatchExplanation(fits=[ProposedFit(reason="Python on the CV", cite="Python")], missing=[])

    monkeypatch.setattr("app.matching.explain.complete_structured", flaky)
    monkeypatch.setattr("app.matching.explain._RATE_LIMIT_PAUSE", 0)
    proposal = _complete_explanation("prompt", "system")
    assert calls["n"] == 2
    assert proposal.fits[0].cite == "Python"


def test_matches_route_is_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    breakdown = ScoreBreakdown(skills=1, semantic=0, interests=0, location=0, experience=0)
    raw = breakdown.weighted_total()

    def fake(_passport, **_kwargs):
        from app.matching.models import MatchesResponse

        return MatchesResponse(
            matches=[
                RankedPosting(
                    id="starter-data-python",
                    title="Data internship",
                    company="North Sea Analytics",
                    city="Kortrijk",
                    score=raw,
                    display_score=display_score(raw),
                    breakdown=breakdown,
                )
            ],
            guard_events=[],
        )

    monkeypatch.setattr("app.api.routes.match", fake)
    response = client.post("/matches", json={"passport": {"student_id": "lotte", "skills": []}})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"matches", "guard_events"}
    assert body["matches"][0]["id"] == "starter-data-python"


def test_stream_route_sends_data_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake(*_args, **_kwargs):
        yield {"type": "matches", "items": []}
        yield {"type": "done", "timings": {"cards_s": 0, "first_explanation_s": 0, "all_s": 0}}

    monkeypatch.setattr("app.api.routes.match_events", fake)
    response = client.post("/matches/stream", json={"passport": {"student_id": "lotte", "skills": []}})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    payloads = [json.loads(block[6:]) for block in response.text.split("\n\n") if block.startswith("data: ")]
    assert payloads[0]["type"] == "matches"
    assert payloads[-1]["type"] == "done"
    dumped = response.text.lower()
    assert "thinking" not in dumped
    assert "<think>" not in dumped
