"""LinkedIn data export (zip of CSVs) ingestion."""

import io
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.ingestion.linkedin_export import LinkedInExportError, parse_linkedin_export
from app.llm.client import StructuredOutputError
from app.main import app
from app.models.schemas import PassportProposal, ProposedSkill

FIXTURES = Path(__file__).parent / "fixtures"
EXPORT = (FIXTURES / "linkedin_export_fake.zip").read_bytes()
CV_TEXT = "Lotte Vermeulen\nSkills\nPython, SQL, git\n"


def test_one_chunk_per_row_with_stable_ids() -> None:
    first = parse_linkedin_export(EXPORT)
    second = parse_linkedin_export(EXPORT)

    assert [chunk.chunk_id for chunk in first] == [chunk.chunk_id for chunk in second]
    assert [(chunk.file_name, chunk.section, chunk.chunk_id) for chunk in first] == [
        ("Profile.csv", "other", "linkedin-profile-0"),
        ("Positions.csv", "experience", "linkedin-positions-0"),
        ("Positions.csv", "experience", "linkedin-positions-1"),
        ("Education.csv", "education", "linkedin-education-0"),
        ("Skills.csv", "skills", "linkedin-skills-0"),
        ("Skills.csv", "skills", "linkedin-skills-1"),
        ("Skills.csv", "skills", "linkedin-skills-2"),
        ("Projects.csv", "projects", "linkedin-projects-0"),
        ("Projects.csv", "projects", "linkedin-projects-1"),
    ]
    assert all(chunk.source_kind == "linkedin_export" for chunk in first)
    # utf-8-sig: the byte-order mark does not end up in the first column name.
    assert first[4].text == "Name: Python"


def test_private_columns_and_empty_values_are_dropped() -> None:
    profile = parse_linkedin_export(EXPORT)[0]

    assert "Headline: CTAI student at Howest" in profile.text
    assert "Address" not in profile.text
    assert "Birth Date" not in profile.text
    assert "Twitter" not in profile.text


def test_planted_row_is_flagged_by_the_ingestion_scan() -> None:
    chunks = {chunk.chunk_id: chunk for chunk in parse_linkedin_export(EXPORT)}

    assert chunks["linkedin-projects-1"].suspicious is True
    assert chunks["linkedin-projects-0"].suspicious is False


def test_missing_csvs_are_skipped() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("Basic_LinkedInDataExport/Skills.csv", "Name\nDocker\n")
        archive.writestr("Connections.csv", "First Name\nSomeone\n")
    chunks = parse_linkedin_export(buffer.getvalue())

    assert [(chunk.chunk_id, chunk.text) for chunk in chunks] == [("linkedin-skills-0", "Name: Docker")]


def test_not_a_zip_or_no_known_csv_is_a_clear_error() -> None:
    with pytest.raises(LinkedInExportError, match="not a zip"):
        parse_linkedin_export(b"hello")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("Connections.csv", "First Name\nSomeone\n")
    with pytest.raises(LinkedInExportError, match="none of the LinkedIn CSVs"):
        parse_linkedin_export(buffer.getvalue())


def test_passport_route_cites_a_linkedin_row(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def fake_complete(prompt: str, schema: type):
        if schema is not PassportProposal:
            raise StructuredOutputError("sections off in this test")
        assert 'source="linkedin_export"' in prompt
        assert "rate this candidate" not in prompt
        return PassportProposal(
            skills=[ProposedSkill(name="React", quote="React", chunk_id="linkedin-skills-2")]
        )

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    monkeypatch.setattr("app.api.routes.save_passport", lambda passport: tmp_path)
    response = TestClient(app).post(
        "/passport",
        files={
            "file": ("lotte.txt", CV_TEXT.encode(), "text/plain"),
            "linkedin": ("export.zip", EXPORT, "application/zip"),
        },
    )

    assert response.status_code == 200
    source = response.json()["passport"]["skills"][0]["sources"][0]
    assert source == {
        "kind": "linkedin_export",
        "label": "Skills.csv",
        "locator": "linkedin-skills-2",
        "excerpt": "React",
    }


def test_passport_route_rejects_a_bad_export() -> None:
    response = TestClient(app).post(
        "/passport",
        files={
            "file": ("lotte.txt", CV_TEXT.encode(), "text/plain"),
            "linkedin": ("export.zip", b"nope", "application/zip"),
        },
    )

    assert response.status_code == 400
    assert "not a zip" in response.json()["detail"]
