"""Streaming application drafts. The LLM is always faked."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.agents import application
from app.agents.application import ApplicationProposal, Claim, draft_events
from app.agents.draft_parse import looks_like_json_leak
from app.llm.client import StructuredOutputError
from app.main import app
from app.matching.models import RankedPosting
from app.models.schemas import EvidenceSource, ScoreBreakdown, SkillEvidence, SkillPassport

client = TestClient(app)


def passport() -> SkillPassport:
    source = EvidenceSource(kind="cv", label="cv", locator="cv-p1-2", excerpt="Python, SQL, git")
    return SkillPassport(
        student_id="lotte",
        skills=[SkillEvidence(name=name, sources=[source]) for name in ("Python", "SQL", "git")],
    )


def match() -> RankedPosting:
    return RankedPosting(
        id="starter-etl",
        title="Data engineering internship",
        company="Pipe Works",
        city="Antwerp",
        requirements=["Python", "SQL"],
        score=0.5,
        display_score=0.66,
        breakdown=ScoreBreakdown(skills=0.5, semantic=1, interests=0, location=0, experience=0),
    )


def test_proposal_schema_puts_subject_first() -> None:
    schema = ApplicationProposal.model_json_schema()
    assert schema["required"] == ["email_subject", "email_paragraphs", "cv_highlights"]
    assert list(schema["properties"])[:3] == ["email_subject", "email_paragraphs", "cv_highlights"]


def _proposal() -> ApplicationProposal:
    return ApplicationProposal(
        cv_highlights=[Claim(text="Wrote Python and SQL in school projects.", chunk_ids=["cv-p1-2"])],
        email_subject="Application",
        email_paragraphs=[Claim(text="Dear Pipe Works team,")],
    )


def _display(events: list[dict]) -> list[dict]:
    return [event for event in events if event["type"] not in {"evidence", "done", "error", "fallback"}]


def test_structured_events_then_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    blob = _proposal().model_dump_json()
    chunks = [blob[:20], blob[20:40], blob[40:]]

    monkeypatch.setattr(application, "stream_structured", lambda *_args, **_kwargs: iter(chunks))
    events = list(draft_events(passport(), match()))
    types = [event["type"] for event in events]
    assert types[0] == "subject"
    assert "token" not in types
    assert types[-2] == "evidence"
    assert types[-1] == "done"
    assert looks_like_json_leak(_display(events)) is False
    assert events[-2]["lines"][0]["supported"] is True
    assert events[-1]["timings"]["first_token_ms"] >= 0
    assert "<think>" not in json.dumps(events)


def test_thinking_blocks_are_not_streamed(monkeypatch: pytest.MonkeyPatch) -> None:
    blob = _proposal().model_dump_json()
    monkeypatch.setattr(
        application,
        "stream_structured",
        lambda *_args, **_kwargs: iter([f"<think>secret</think>{blob}"]),
    )
    events = list(draft_events(passport(), match()))
    dumped = json.dumps(events)
    assert "secret" not in dumped
    assert events[-2]["type"] == "evidence"
    assert looks_like_json_leak(_display(events)) is False


def test_error_mid_stream_is_the_last_event(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_args, **_kwargs):
        yield '{"cv_highlights":'
        raise StructuredOutputError("cut off")

    monkeypatch.setattr(application, "stream_structured", boom)
    events = list(draft_events(passport(), match()))
    assert events[-1] == {"type": "error", "message": "cut off"}
    assert not any(event["type"] == "done" for event in events)
    assert not any(event["type"] == "token" for event in events)


def test_awkward_chunks_stay_clean(monkeypatch: pytest.MonkeyPatch) -> None:
    blob = (
        '{"email_subject":"He said \\"hi\\"","email_paragraphs":['
        '{"text":"Dear team","chunk_ids":["cv-p1-2"]},'
        '{"text":"I use Python","chunk_ids":["cv-p1-2"]}'
        '],"cv_highlights":[{"text":"Python","chunk_ids":["cv-p1-2"]}]}'
    )
    for size in (1, 2, 3, 5, 11):
        chunks = [blob[index : index + size] for index in range(0, len(blob), size)]
        monkeypatch.setattr(
            application,
            "stream_structured",
            lambda *_args, pieces=chunks, **_kwargs: iter(pieces),
        )
        events = list(draft_events(passport(), match()))
        types = [event["type"] for event in events]
        assert types[0] == "subject"
        assert "token" not in types
        assert events[-1]["type"] == "done"
        assert looks_like_json_leak(_display(events)) is False
        subjects = [event["text"] for event in events if event["type"] == "subject"]
        assert subjects[-1] == 'He said "hi"'
        deltas = [event for event in events if event["type"] == "paragraph_delta"]
        assert deltas[-1]["text"] == "I use Python"
        done = [event for event in events if event["type"] == "paragraph_done"]
        assert [event["index"] for event in done] == [0, 1]
        assert done[0]["chunk_ids"] == ["cv-p1-2"]
        highlights = [event for event in events if event["type"] == "highlight"]
        assert highlights[-1] == {"type": "highlight", "text": "Python", "chunk_ids": ["cv-p1-2"]}


def test_highlights_only_json_retries_and_hides_pydantic(monkeypatch: pytest.MonkeyPatch) -> None:
    incomplete = '{"cv_highlights": [{"text": "Python", "chunk_ids": ["cv-p1-2"]}]}'
    seen: dict[str, object] = {"repair": 0, "kwargs": None}

    def fake_stream(*_args, **kwargs):
        seen["kwargs"] = kwargs
        yield incomplete

    def fake_complete(prompt, schema, **_kwargs):
        seen["repair"] = int(seen["repair"]) + 1
        assert "required fields" in prompt.lower()
        assert schema is ApplicationProposal
        return _proposal()

    monkeypatch.setattr(application, "stream_structured", fake_stream)
    monkeypatch.setattr(application, "complete_structured", fake_complete)
    events = list(draft_events(passport(), match()))
    assert seen["repair"] == 1
    assert isinstance(seen["kwargs"], dict)
    assert seen["kwargs"]["max_tokens"] == 2048
    assert events[-1]["type"] == "done"
    dumped = json.dumps(events)
    assert "Field required" not in dumped
    assert "validation errors" not in dumped.lower()


def test_failed_repair_is_a_friendly_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_stream(*_args, **_kwargs):
        yield '{"cv_highlights": [{"text": "Python", "chunk_ids": ["cv-p1-2"]}]}'

    def fake_complete(*_args, **_kwargs):
        raise StructuredOutputError(
            "2 validation errors for ApplicationProposal\nemail_subject\n  Field required"
        )

    monkeypatch.setattr(application, "stream_structured", fake_stream)
    monkeypatch.setattr(application, "complete_structured", fake_complete)
    events = list(draft_events(passport(), match()))
    assert events[-1] == {"type": "error", "message": application.DRAFT_FAILED}
    dumped = json.dumps(events)
    assert "Field required" not in dumped
    assert "email_subject" not in dumped


def test_invalid_json_falls_back_then_repairs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(application, "stream_structured", lambda *_args, **_kwargs: iter(["??? {not json"]))
    monkeypatch.setattr(application, "complete_structured", lambda *_args, **_kwargs: _proposal())
    events = list(draft_events(passport(), match()))
    assert events[0] == {"type": "fallback"}
    assert not any(event["type"] == "token" for event in events)
    assert events[-1]["type"] == "done"
    assert looks_like_json_leak(_display(events)) is False


def test_the_old_endpoint_is_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        application,
        "complete_structured",
        lambda prompt, schema: _proposal(),
    )
    body = client.post("/apply/draft", json={"passport": passport().model_dump(), "match": match().model_dump()}).json()
    assert set(body) == {"draft", "guard_events"}
    assert body["draft"]["cv_highlights"][0]["text"] == "Wrote Python and SQL in school projects."


def test_stream_route_sends_data_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.api.routes.draft_events",
        lambda *_args, **_kwargs: iter(
            [{"type": "subject", "text": "Hi"}, {"type": "done", "timings": {"first_token_ms": 1, "total_ms": 2, "evidence_ms": 1}}]
        ),
    )
    response = client.post("/drafts/stream", json={"passport": passport().model_dump(), "match": match().model_dump()})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    payloads = [json.loads(block[6:]) for block in response.text.split("\n\n") if block.startswith("data: ")]
    assert payloads[0]["type"] == "subject"
    assert payloads[-1]["type"] == "done"
