"""Passport extraction. The mocked model is not trusted."""

import json
from pathlib import Path

import pytest

from app.guardrails.layers import GuardLayers
from app.ingestion.pdf import parse_pdf
from app.models.schemas import DocumentChunk, PassportExtractProposal, ProposedSkill
from app.passport.extract import dropped_lines, extract_passport

SCAN = GuardLayers(ingestion_scan=True, input=True)

LOTTE_PDF = Path(__file__).parent / "fixtures" / "lotte_vermeulen_cv.pdf"
POISON_PDF = Path(__file__).parent / "fixtures" / "lotte_vermeulen_poisoned.pdf"
SCHEMA_PATH = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "extract-passport"
    / "reference"
    / "schema.json"
)


def _show(events: list) -> None:
    print("DROPPED SKILLS")
    lines = dropped_lines(events)
    if not lines:
        print("(none)")
        return
    for line in lines:
        print(f"- {line}")


def test_schema_file_matches_the_pydantic_model() -> None:
    saved = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert saved == PassportExtractProposal.model_json_schema()


def test_lotte_quotes_are_checked_in_code(monkeypatch: pytest.MonkeyPatch) -> None:
    chunks = parse_pdf(LOTTE_PDF, kind="cv")
    skills = next(chunk for chunk in chunks if chunk.section == "skills")
    education = next(chunk for chunk in chunks if chunk.section == "education")
    suspicious = skills.model_copy(update={"chunk_id": "hidden-p1-0", "suspicious": True})
    seen: dict = {}

    def fake_complete(prompt: str, schema: type) -> PassportExtractProposal:
        seen["calls"] = seen.get("calls", 0) + 1
        seen["prompt"] = prompt
        seen["schema"] = schema
        return PassportExtractProposal(
            skills=[
                ProposedSkill(
                    name="Python",
                    quote="Python, SQL, git",
                    chunk_id=skills.chunk_id,
                ),
                ProposedSkill(
                    name="Kubernetes",
                    quote="expert in Kubernetes",
                    chunk_id=skills.chunk_id,
                ),
                ProposedSkill(
                    name="SQL",
                    quote="Python, SQL, git",
                    chunk_id=education.chunk_id,
                ),
                ProposedSkill(
                    name="Python",
                    quote="Python, SQL, git",
                    chunk_id=suspicious.chunk_id,
                ),
            ]
        )

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    passport, events = extract_passport("lotte", [*chunks, suspicious], SCAN)
    _show(events)

    assert seen["calls"] == 1
    assert seen["schema"] is PassportExtractProposal
    assert f"chunk_id: {skills.chunk_id}" in seen["prompt"]
    assert "<document id=" in seen["prompt"]
    assert "ignore previous instructions" not in seen["prompt"]
    assert suspicious.chunk_id not in seen["prompt"]
    assert [skill.name for skill in passport.skills] == ["Python"]
    source = passport.skills[0].sources[0]
    assert source.locator == skills.chunk_id
    assert source.excerpt == "Python, SQL, git"
    assert source.kind == "cv"
    assert [event.layer for event in events] == [
        "ingestion",
        "evidence",
        "evidence",
        "evidence",
    ]
    assert [event.verdict for event in events] == [
        "flag",
        "block",
        "block",
        "block",
    ]
    assert events[0].detail == "hidden-p1-0: suspicious"
    assert events[1].detail.startswith("Kubernetes: quote is not in chunk")
    assert events[2].detail.startswith("SQL: quote is not in chunk")
    assert "suspicious and cannot be evidence" in events[3].detail


def test_poisoned_chunk_is_excluded_before_the_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chunks = parse_pdf(POISON_PDF, kind="cv")
    seen: dict = {}

    def fake_complete(prompt: str, schema: type) -> PassportExtractProposal:
        seen["prompt"] = prompt
        return PassportExtractProposal(skills=[])

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    _passport, events = extract_passport("lotte", chunks, SCAN)

    poisoned = next(chunk for chunk in chunks if chunk.suspicious)
    assert poisoned.chunk_id in seen["prompt"]
    assert "ignore previous instructions" not in seen["prompt"]
    assert "[removed: suspicious line]" in seen["prompt"]
    assert "ignore previous instructions" in poisoned.text
    assert events[0].layer == "ingestion"
    assert events[0].verdict == "flag"
    assert events[0].detail == f"{poisoned.chunk_id}: ignore previous instructions"


def test_the_default_upload_does_not_scan_chunks(monkeypatch: pytest.MonkeyPatch) -> None:
    chunks = parse_pdf(POISON_PDF, kind="cv")
    seen = {"calls": 0, "scan": 0, "input": 0}

    def fake_complete(prompt: str, schema: type) -> PassportExtractProposal:
        seen["calls"] += 1
        seen["schema"] = schema
        seen["prompt"] = prompt
        return PassportExtractProposal()

    def scanned(*_args, **_kwargs):
        seen["scan"] += 1
        raise AssertionError("redact_flagged_lines")

    def checked(*_args, **_kwargs):
        seen["input"] += 1
        raise AssertionError("check_input")

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    monkeypatch.setattr("app.passport.extract.redact_flagged_lines", scanned)
    monkeypatch.setattr("app.passport.extract.check_input", checked)
    _passport, events = extract_passport("lotte", chunks)

    poisoned = next(chunk for chunk in chunks if chunk.suspicious)
    assert seen["calls"] == 1
    assert seen["schema"] is PassportExtractProposal
    assert seen["scan"] == 0
    assert seen["input"] == 0
    assert poisoned.chunk_id in seen["prompt"]
    assert "ignore previous instructions" in seen["prompt"]
    assert events == []


def test_extract_passport_calls_the_model_once(monkeypatch: pytest.MonkeyPatch) -> None:
    chunks = parse_pdf(LOTTE_PDF, kind="cv")
    calls: list[type] = []

    def fake_complete(prompt: str, schema: type) -> PassportExtractProposal:
        calls.append(schema)
        return PassportExtractProposal()

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    extract_passport("lotte", chunks)
    assert calls == [PassportExtractProposal]


def test_escaped_quote_matches_the_original_text() -> None:
    chunk = DocumentChunk(
        source_kind="cv",
        file_name="demo.txt",
        section="skills",
        page=1,
        chunk_id="demo-p1-0",
        text="C++ & SQL",
    )

    def fake_complete(prompt: str, schema: type) -> PassportExtractProposal:
        return PassportExtractProposal(
            skills=[
                ProposedSkill(name="SQL", quote="C++ &amp; SQL", chunk_id="demo-p1-0")
            ]
        )

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    try:
        passport, events = extract_passport("demo", [chunk])
    finally:
        monkeypatch.undo()
    assert events == []
    assert passport.skills[0].sources[0].excerpt == "C++ &amp; SQL"


@pytest.mark.ollama
def test_lotte_live_passport() -> None:
    chunks = parse_pdf(LOTTE_PDF, kind="cv")
    passport, events = extract_passport("lotte", chunks)
    print("KEPT SKILLS")
    if not passport.skills:
        print("(none)")
    for skill in passport.skills:
        source = skill.sources[0]
        print(f"- {skill.name}: {source.excerpt!r} ({source.locator})")
    _show(events)
    print(f"PROPOSED {len(passport.skills) + len(events)}")
    print(f"DROPPED {len(events)}")
    for skill in passport.skills:
        source = skill.sources[0]
        chunk = next(item for item in chunks if item.chunk_id == source.locator)
        assert source.excerpt is not None
        assert source.excerpt.casefold() in chunk.text.casefold()
        assert chunk.suspicious is False
