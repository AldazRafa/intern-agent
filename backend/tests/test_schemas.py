"""Frozen shared contracts."""

import pytest
from pydantic import ValidationError

from app.models.schemas import (
    MATCH_WEIGHTS,
    EvidenceSource,
    GuardEvent,
    SkillEvidence,
    TraceEvent,
)


def test_weights_sum_to_one() -> None:
    assert sum(MATCH_WEIGHTS.values()) == pytest.approx(1.0)


def test_skill_requires_a_source() -> None:
    with pytest.raises(ValidationError):
        SkillEvidence(name="Python", sources=[])


def test_skill_with_a_source_is_valid() -> None:
    skill = SkillEvidence(
        name="Python",
        sources=[EvidenceSource(kind="cv", label="CV", locator="cv.pdf")],
    )
    assert skill.sources[0].locator == "cv.pdf"


def test_guard_event_round_trip() -> None:
    event = GuardEvent(layer="input", verdict="block", detail="hijack phrase")
    assert GuardEvent.model_validate(event.model_dump()) == event


def test_guard_event_rejects_an_unknown_layer() -> None:
    with pytest.raises(ValidationError):
        GuardEvent(layer="magic", verdict="allow", detail="no")


def test_trace_event_round_trip() -> None:
    event = TraceEvent(kind="model", name="qwen3:8b", detail="complete")
    assert TraceEvent.model_validate(event.model_dump()) == event


def test_trace_event_rejects_an_unknown_kind() -> None:
    with pytest.raises(ValidationError):
        TraceEvent(kind="scrape", name="web", detail="no")
