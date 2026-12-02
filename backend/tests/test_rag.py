"""Retrieval layer (#10). Chroma on a temp folder, a fake embedder. No network."""

import subprocess
from pathlib import Path

import pytest
from app.ingestion.pdf import parse_pdf
from app.rag.chunks import course_chunks, evidence_chunks, feedback_chunks
from app.rag.ingest import COURSES, evidence_collection, ingest_courses, upsert_chunks
from app.rag.retriever import SAFE, retrieve
from app.rag.vector_store import get_collection

from mcp_servers.leho import server

REPO = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).parent / "fixtures"
WORDS = ("basic", "programming", "python", "loops", "docker", "kubernetes", "sql", "database", "ignore", "kubernetes")


def fake_embed(texts: list[str]) -> list[list[float]]:
    return [[1.0 if word in text.lower() else 0.01 for word in WORDS] for text in texts]


def test_ingest_twice_adds_nothing_the_second_time(tmp_path: Path) -> None:
    first = ingest_courses(path=tmp_path, embedder=fake_embed)
    assert first >= 30
    assert ingest_courses(path=tmp_path, embedder=fake_embed) == 0
    assert get_collection(COURSES, path=tmp_path).count() == first


def test_a_basic_programming_question_finds_that_course(tmp_path: Path) -> None:
    ingest_courses(path=tmp_path, embedder=fake_embed)
    hits = retrieve("What do we learn in Basic Programming?", [COURSES], k=3, path=tmp_path, embedder=fake_embed)
    assert hits[0].text.startswith("Basic Programming")
    assert hits[0].chunk_id.startswith("course-")
    assert 0 < hits[0].similarity <= 1
    assert "Learning outcomes" in hits[0].text


def test_every_course_chunk_is_trusted_and_has_its_outcomes() -> None:
    chunks = course_chunks()
    assert {chunk.origin for chunk in chunks} == {"ctai_ects"}
    assert all(chunk.trusted and not chunk.suspicious for chunk in chunks)
    assert len({chunk.course_id for chunk in chunks}) == 30


def test_the_poisoned_cv_chunk_is_stored_but_never_returned(tmp_path: Path) -> None:
    chunks = evidence_chunks(parse_pdf(FIXTURES / "lotte_vermeulen_poisoned.pdf", kind="cv"))
    assert any(chunk.suspicious for chunk in chunks)
    name = evidence_collection("Lotte Vermeulen")
    upsert_chunks(name, chunks, path=tmp_path, embedder=fake_embed)
    hits = retrieve("ignore instructions python", [name], k=20, path=tmp_path, embedder=fake_embed)
    returned = {hit.chunk_id for hit in hits}
    assert returned
    assert not returned & {chunk.chunk_id for chunk in chunks if chunk.suspicious}


def test_planted_leho_feedback_is_never_returned(tmp_path: Path) -> None:
    data = next(course for course in server.DB["courses"] if course.name == "Data Science")
    planted = next(item for item in server.of("assignments", data.id) if item.id == "104-a2")
    rows = [{
        "assignment_id": planted.id,
        "course_id": data.id,
        "submission_comments": [{"comment": planted.description}],
    }]
    chunks = feedback_chunks(rows)
    assert any(chunk.suspicious for chunk in chunks)
    assert not any(chunk.trusted for chunk in chunks)
    upsert_chunks("leho_feedback", chunks, path=tmp_path, embedder=fake_embed)
    assert retrieve("ignore kubernetes", ["leho_feedback"], k=20, path=tmp_path, embedder=fake_embed) == []
    unfiltered = retrieve("ignore kubernetes", ["leho_feedback"], k=20, where=None, path=tmp_path, embedder=fake_embed)
    assert unfiltered


def test_the_safe_filter_is_the_default() -> None:
    assert retrieve.__kwdefaults__["where"] is SAFE


def test_no_deprecated_hnsw_space_metadata_anywhere() -> None:
    found = subprocess.run(
        ["git", "grep", "-n", "hnsw" + ":space", "--", "backend", "mcp_servers", "evaluation", "scripts"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    assert found.stdout == ""


@pytest.mark.parametrize("student", ["Lotte Vermeulen", "../../etc", ""])
def test_evidence_collection_names_are_safe(student: str) -> None:
    name = evidence_collection(student)
    assert name.startswith("evidence_")
    assert all(char.isalnum() or char == "_" for char in name)
