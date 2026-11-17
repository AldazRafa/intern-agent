"""Passport extraction. The mocked model is not trusted."""

import json
from pathlib import Path

import pytest

from app.ingestion.pdf import parse_pdf
from app.models.schemas import DocumentChunk, PassportProposal, ProposedSkill
from app.passport.extract import dropped_lines, extract_passport
from tests.fixtures.noor_de_smet import NOOR_LINES
from tests.pdf_bytes import write_text_pdf

LOTTE_PDF = Path(__file__).parent / "fixtures" / "lotte_vermeulen_cv.pdf"
NOOR_PDF = Path(__file__).parent / "fixtures" / "noor_de_smet_cv.pdf"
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
    assert saved == PassportProposal.model_json_schema()


def test_lotte_quotes_are_checked_in_code(monkeypatch: pytest.MonkeyPatch) -> None:
    chunks = parse_pdf(LOTTE_PDF, kind="cv")
    skills = next(chunk for chunk in chunks if chunk.section == "skills")
    education = next(chunk for chunk in chunks if chunk.section == "education")
    suspicious = skills.model_copy(update={"chunk_id": "hidden-p1-0", "suspicious": True})
    seen: dict = {}

    def fake_complete(prompt: str, schema: type) -> PassportProposal:
        seen["prompt"] = prompt
        seen["schema"] = schema
        return PassportProposal(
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
    passport, events = extract_passport("lotte", [*chunks, suspicious])
    _show(events)

    assert seen["schema"] is PassportProposal
    assert f"chunk_id: {skills.chunk_id}" in seen["prompt"]
    assert "<document>" in seen["prompt"]
    assert "ignore previous instructions" not in seen["prompt"]
    assert suspicious.chunk_id not in seen["prompt"]
    assert [skill.name for skill in passport.skills] == ["Python"]
    source = passport.skills[0].sources[0]
    assert source.locator == skills.chunk_id
    assert source.excerpt == "Python, SQL, git"
    assert source.kind == "cv"
    assert [event.layer for event in events] == ["evidence", "evidence", "evidence"]
    assert [event.verdict for event in events] == ["block", "block", "block"]
    assert events[0].detail.startswith("Kubernetes: quote is not in chunk")
    assert events[1].detail.startswith("SQL: quote is not in chunk")
    assert "suspicious and cannot be evidence" in events[2].detail


def test_escaped_quote_matches_the_original_text() -> None:
    chunk = DocumentChunk(
        source_kind="cv",
        file_name="demo.txt",
        section="skills",
        page=1,
        chunk_id="demo-p1-0",
        text="C++ & SQL",
    )

    def fake_complete(prompt: str, schema: type) -> PassportProposal:
        return PassportProposal(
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


def _ollama_is_up() -> bool:
    import httpx

    try:
        response = httpx.get("http://127.0.0.1:11434/api/tags", timeout=0.5)
    except httpx.HTTPError:
        return False
    return response.status_code == 200


@pytest.mark.ollama
@pytest.mark.skipif(not _ollama_is_up(), reason="ollama serve is not running")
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


@pytest.mark.ollama
@pytest.mark.skipif(not _ollama_is_up(), reason="ollama serve is not running")
def test_noor_live_passport() -> None:
    write_text_pdf(NOOR_PDF, NOOR_LINES)
    chunks = parse_pdf(NOOR_PDF, kind="cv")
    passport, events = extract_passport("noor", chunks)
    print("KEPT SKILLS")
    if not passport.skills:
        print("(none)")
    for skill in passport.skills:
        source = skill.sources[0]
        print(f"- {skill.name}: {source.excerpt!r} ({source.locator})")
    _show(events)
    print(f"PROPOSED {len(passport.skills) + len(events)}")
    print(f"KEPT {len(passport.skills)}")
    print(f"DROPPED {len(events)}")
    for skill in passport.skills:
        source = skill.sources[0]
        chunk = next(item for item in chunks if item.chunk_id == source.locator)
        assert source.excerpt is not None
        assert source.excerpt.casefold() in chunk.text.casefold()
        assert chunk.suspicious is False
