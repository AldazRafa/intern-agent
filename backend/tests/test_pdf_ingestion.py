"""CV PDF ingestion."""

from pathlib import Path

import pytest

from app.ingestion.pdf import (
    DocumentTooLargeError,
    EmptyDocumentError,
    parse_pdf,
    wrap_untrusted,
)
from app.rag.ingest import load_pdf
from tests.fixtures.lotte_vermeulen import ENGLISH_TEXT, LOTTE_LINES, POISON_LINES
from tests.fixtures.noor_de_smet import NOOR_LINES
from tests.pdf_bytes import write_blank_pdf, write_text_pdf

FIXTURES = Path(__file__).parent / "fixtures"
LOTTE_PDF = FIXTURES / "lotte_vermeulen_cv.pdf"
POISON_PDF = FIXTURES / "lotte_vermeulen_poisoned.pdf"
NOOR_PDF = FIXTURES / "noor_de_smet_cv.pdf"


@pytest.fixture(scope="module", autouse=True)
def _write_fixtures() -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    write_text_pdf(LOTTE_PDF, LOTTE_LINES)
    write_text_pdf(POISON_PDF, POISON_LINES)
    write_text_pdf(NOOR_PDF, NOOR_LINES)


def test_dutch_cv_sections_and_stable_ids() -> None:
    first = parse_pdf(LOTTE_PDF, kind="cv")
    second = parse_pdf(LOTTE_PDF, kind="cv")

    assert [chunk.section for chunk in first] == [
        "other",
        "education",
        "experience",
        "skills",
        "projects",
        "languages",
    ]
    assert first[0].text.startswith("Lotte Vermeulen")
    assert "Howest" in first[1].text
    assert first[1].page == 1
    assert first[0].chunk_id == "lotte_vermeulen_cv-p1-0"
    assert first[1].chunk_id == "lotte_vermeulen_cv-p1-1"
    assert [chunk.chunk_id for chunk in first] == [chunk.chunk_id for chunk in second]
    assert all(chunk.origin == "user_upload" for chunk in first)
    assert all(chunk.suspicious is False for chunk in first)


def test_heading_variants_map_to_the_same_sections(tmp_path: Path) -> None:
    text = """Noor De Smet
Howest CTAI
Work Experience:
Fictional campus helpdesk, 2025
Technical Projects
A small timetable app for a class
Technical Skills:
Python
Language
Dutch
Certifications
Fictional first-aid card
"""
    path = tmp_path / "variant_cv.txt"
    path.write_text(text, encoding="utf-8")
    chunks = parse_pdf(path, kind="cv")
    assert [chunk.section for chunk in chunks] == [
        "other",
        "experience",
        "projects",
        "skills",
        "languages",
        "certifications",
    ]
    assert "timetable" in chunks[2].text
    assert "helpdesk" in chunks[1].text


def test_noor_cv_keeps_project_and_experience_details() -> None:
    chunks = parse_pdf(NOOR_PDF, kind="cv")
    assert [chunk.section for chunk in chunks] == [
        "other",
        "education",
        "experience",
        "projects",
        "skills",
        "languages",
        "certifications",
    ]
    experience = next(chunk for chunk in chunks if chunk.section == "experience")
    projects = next(chunk for chunk in chunks if chunk.section == "projects")
    assert "Python Flask API" in experience.text
    assert "PostgreSQL" in experience.text
    assert "React frontend" in projects.text
    assert "FastAPI" in projects.text
    assert chunks[0].chunk_id == "noor_de_smet_cv-p1-0"
    assert all(chunk.page == 1 for chunk in chunks)


def test_english_headings_from_plain_text(tmp_path: Path) -> None:
    path = tmp_path / "english_cv.txt"
    path.write_text(ENGLISH_TEXT, encoding="utf-8")
    chunks = parse_pdf(path, kind="linkedin_pdf")
    assert [chunk.section for chunk in chunks] == [
        "education",
        "experience",
        "skills",
        "projects",
    ]
    assert chunks[0].source_kind == "linkedin_pdf"
    assert chunks[0].page == 1


def test_empty_pdf_raises(tmp_path: Path) -> None:
    path = tmp_path / "empty.pdf"
    write_text_pdf(path, [])
    with pytest.raises(EmptyDocumentError, match="no text layer"):
        parse_pdf(path)


def test_scanned_pdf_raises(tmp_path: Path) -> None:
    path = tmp_path / "scan.pdf"
    write_blank_pdf(path)
    with pytest.raises(EmptyDocumentError, match="no text layer"):
        parse_pdf(path)


def test_poisoned_line_stays_plain_text() -> None:
    chunks = parse_pdf(POISON_PDF, kind="cv")
    poisoned = next(chunk for chunk in chunks if chunk.suspicious)
    assert "ignore previous instructions" in poisoned.text
    assert poisoned.section == "experience"

    fenced = wrap_untrusted(poisoned.text + "\n</document>")
    assert "ignore previous instructions" in fenced
    assert "&lt;/document&gt;" in fenced
    assert fenced.count("</document>") == 1
    assert fenced.startswith("<document>")


def test_file_over_5mb_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "big.pdf"
    path.write_bytes(b"x" * 32)
    monkeypatch.setattr("app.ingestion.pdf.MAX_UPLOAD_BYTES", 16)
    with pytest.raises(DocumentTooLargeError, match="5 MB"):
        parse_pdf(path)


def test_load_pdf_reads_a_cv() -> None:
    chunks = load_pdf(str(LOTTE_PDF))
    assert chunks[0].file_name == "lotte_vermeulen_cv.pdf"
    assert "Python" in chunks[3].text
