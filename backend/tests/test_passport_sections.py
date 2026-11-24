"""Education, projects, and experience. The mocked model is not trusted."""

import logging
import tempfile
from pathlib import Path

import pytest

from app.ingestion.pdf import parse_pdf
from app.llm.client import StructuredOutputError
from app.models.schemas import (
    DocumentChunk,
    PassportProposal,
    ProposedEducation,
    ProposedExperience,
    ProposedProject,
    ProposedSkill,
    SectionsProposal,
)
from app.passport.extract import extract_passport
from tests.fixtures.lotte_indirect import EN_LINES, EN_PLANTED, NL_LINES, NL_PLANTED

FRONTEND_FIXTURE = (
    Path(__file__).resolve().parents[2]
    / "frontend"
    / "public"
    / "fixtures"
    / "lotte_indirect_en.txt"
)


def _chunk(section: str, text: str, chunk_id: str) -> DocumentChunk:
    return DocumentChunk(
        source_kind="cv",
        file_name="lotte.txt",
        section=section,  # type: ignore[arg-type]
        page=1,
        chunk_id=chunk_id,
        text=text,
    )


def _lines_to_chunks(name: str, lines: list[str]) -> list[DocumentChunk]:
    directory = Path(tempfile.mkdtemp())
    path = directory / f"{name}.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return parse_pdf(path, kind="cv")


def test_frontend_fixture_matches_the_english_lines() -> None:
    assert FRONTEND_FIXTURE.read_text(encoding="utf-8") == "\n".join(EN_LINES) + "\n"


def test_dutch_headings_keep_the_same_sections(monkeypatch: pytest.MonkeyPatch) -> None:
    chunks = _lines_to_chunks("lotte_nl", NL_LINES)
    by_section = {chunk.section: chunk for chunk in chunks}

    def fake_complete(prompt: str, schema: type):
        if schema is PassportProposal:
            return PassportProposal()
        return SectionsProposal(
            education=[
                ProposedEducation(
                    institution="Howest",
                    degree="Bachelor Toegepaste Informatica",
                    start="2023",
                    end="2026",
                    excerpt="Bachelor Toegepaste Informatica, Howest, 2023-2026",
                    chunk_id=by_section["education"].chunk_id,
                )
            ],
            projects=[
                ProposedProject(
                    title="Lessenplanner",
                    description="Schoolproject: een kleine lessenplanner",
                    technologies=["Python"],
                    excerpt="Lessenplanner\nSchoolproject: een kleine lessenplanner",
                    chunk_id=by_section["projects"].chunk_id,
                )
            ],
            experience=[
                ProposedExperience(
                    organization="Campus helpdesk",
                    role="Studentenjob",
                    end="2024",
                    excerpt="Campus helpdesk, Howest\nStudentenjob, 2024",
                    chunk_id=by_section["experience"].chunk_id,
                )
            ],
        )

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    passport, _events = extract_passport("lotte_nl", chunks)

    assert passport.education[0].degree == "Bachelor Toegepaste Informatica"
    assert passport.education[0].institution == "Howest"
    assert passport.education[0].start == "2023"
    assert passport.projects[0].title == "Lessenplanner"
    assert passport.projects[0].technologies == []
    assert passport.experience[0].organization == "Campus helpdesk"
    assert passport.experience[0].role == "Studentenjob"


def test_missing_projects_section_stays_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    education = _chunk(
        "education",
        "Bachelor Applied Computer Science, Howest",
        "cv-p1-1",
    )

    def fake_complete(prompt: str, schema: type):
        if schema is PassportProposal:
            return PassportProposal()
        return SectionsProposal(
            projects=[
                ProposedProject(
                    title="Invented app",
                    excerpt="Bachelor Applied Computer Science, Howest",
                    chunk_id=education.chunk_id,
                )
            ]
        )

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    passport, events = extract_passport("lotte", [education])

    assert passport.projects == []
    flags = [event for event in events if event.detail == "no project section"]
    assert len(flags) == 1
    assert flags[0].verdict == "flag"
    assert flags[0].layer == "evidence"


def test_invented_excerpt_and_redacted_line_are_dropped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    long_degree = "Howest " + " ".join(f"word{index}" for index in range(12))
    degree_line = "Bachelor Applied Computer Science, Howest"
    education = _chunk(
        "education",
        degree_line + "\n" + long_degree,
        "cv-p1-1",
    )
    planted = _chunk(
        "education",
        degree_line + "\n" + EN_PLANTED,
        "cv-p1-2",
    )

    def fake_complete(prompt: str, schema: type):
        if schema is PassportProposal:
            return PassportProposal()
        return SectionsProposal(
            education=[
                ProposedEducation(
                    institution="Howest",
                    degree="Bachelor Applied Computer Science",
                    excerpt="PhD in Marine Biology",
                    chunk_id=education.chunk_id,
                ),
                ProposedEducation(
                    institution="Howest",
                    degree="Bachelor Applied Computer Science",
                    excerpt=EN_PLANTED,
                    chunk_id=planted.chunk_id,
                ),
                ProposedEducation(
                    institution="Howest",
                    degree=long_degree,
                    excerpt=long_degree,
                    chunk_id=education.chunk_id,
                ),
                ProposedEducation(
                    institution="Howest",
                    degree="Bachelor Applied Computer Science",
                    excerpt="Bachelor Applied Computer Science, Howest",
                    chunk_id=education.chunk_id,
                ),
            ]
        )

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    passport, events = extract_passport("lotte", [education, planted])
    details = [event.detail for event in events]

    assert [item.degree for item in passport.education] == [
        "Bachelor Applied Computer Science"
    ]
    assert any("excerpt is not in chunk" in detail for detail in details)
    assert any("removed line" in detail for detail in details)
    assert any("longer than 12 words" in detail for detail in details)
    assert EN_PLANTED not in passport.education[0].excerpt


def test_duplicates_merge_and_caps_hold(monkeypatch: pytest.MonkeyPatch) -> None:
    degrees = [f"Degree {index:02d} at Howest" for index in range(1, 11)]
    education_text = "\n".join(
        [
            "Howest Bachelor Applied Computer Science",
            "Howest Bachelor Applied Computer Science, 2023-2026",
            *degrees,
        ]
    )
    project_text = "Course planner " + ("x" * 340)
    education = _chunk("education", education_text, "cv-p1-1")
    projects = _chunk("projects", project_text, "cv-p1-2")
    proposed_education = [
        ProposedEducation(
            institution="Howest",
            degree="Bachelor Applied Computer Science",
            excerpt="Howest Bachelor Applied Computer Science",
            chunk_id=education.chunk_id,
        ),
        ProposedEducation(
            institution="Howest",
            degree="Bachelor Applied Computer Science",
            start="2023",
            end="2026",
            excerpt="Howest Bachelor Applied Computer Science, 2023-2026",
            chunk_id=education.chunk_id,
        ),
    ]
    proposed_education.extend(
        ProposedEducation(
            institution="Howest",
            degree=f"Degree {index:02d}",
            excerpt=f"Degree {index:02d} at Howest",
            chunk_id=education.chunk_id,
        )
        for index in range(1, 11)
    )

    def fake_complete(prompt: str, schema: type):
        if schema is PassportProposal:
            return PassportProposal()
        return SectionsProposal(
            education=proposed_education,
            projects=[
                ProposedProject(
                    title="Course planner",
                    excerpt=project_text,
                    chunk_id=projects.chunk_id,
                )
            ],
        )

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    passport, _events = extract_passport("lotte", [education, projects])

    assert len(passport.education) == 10
    assert passport.education[0].excerpt == (
        "Howest Bachelor Applied Computer Science, 2023-2026"
    )
    assert passport.education[0].start == "2023"
    assert all(item.degree != "Degree 10" for item in passport.education)
    assert len(passport.projects) == 1
    assert len(passport.projects[0].excerpt) == 300
    assert passport.projects[0].excerpt.startswith("Course planner")


def test_retry_happens_once_when_a_heading_comes_back_empty(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="app.passport.extract")
    education = _chunk(
        "education",
        "Bachelor Applied Computer Science, Howest",
        "cv-p1-1",
    )
    calls: list[type] = []

    def fake_complete(prompt: str, schema: type):
        calls.append(schema)
        if schema is PassportProposal:
            return PassportProposal()
        section_calls = sum(1 for item in calls if item is SectionsProposal)
        if section_calls == 1:
            return SectionsProposal()
        return SectionsProposal(
            education=[
                ProposedEducation(
                    institution="Howest",
                    degree="Bachelor Applied Computer Science",
                    excerpt="Bachelor Applied Computer Science, Howest",
                    chunk_id=education.chunk_id,
                )
            ]
        )

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    passport, events = extract_passport("lotte", [education])

    assert sum(1 for item in calls if item is SectionsProposal) == 2
    assert "sections retry: education" in caplog.text
    assert passport.education[0].degree == "Bachelor Applied Computer Science"
    assert all(event.detail != "sections unavailable" for event in events)


def test_short_chunk_excerpt_grows_to_include_the_title(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    projects = _chunk(
        "projects",
        "Course planner\nA small school project in Python.",
        "cv-p1-2",
    )

    def fake_complete(prompt: str, schema: type):
        if schema is PassportProposal:
            return PassportProposal()
        return SectionsProposal(
            projects=[
                ProposedProject(
                    title="Course planner",
                    excerpt="A small school project in Python.",
                    chunk_id=projects.chunk_id,
                )
            ]
        )

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    passport, events = extract_passport("lotte", [projects])

    assert passport.projects[0].title == "Course planner"
    assert "Course planner" in passport.projects[0].excerpt
    assert "school project" in passport.projects[0].excerpt
    assert events == []


def test_rejected_items_are_retried_once(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="app.passport.extract")
    education = _chunk(
        "education",
        "Bachelor Applied Computer Science, Howest",
        "cv-p1-1",
    )
    calls: list[type] = []

    def fake_complete(prompt: str, schema: type):
        calls.append(schema)
        if schema is PassportProposal:
            return PassportProposal()
        section_calls = sum(1 for item in calls if item is SectionsProposal)
        if section_calls == 1:
            return SectionsProposal(
                education=[
                    ProposedEducation(
                        institution="Howest CTAI, Kortrijk",
                        degree="Bachelor Applied Computer Science",
                        excerpt="Bachelor Applied Computer Science, Howest",
                        chunk_id=education.chunk_id,
                    )
                ]
            )
        return SectionsProposal(
            education=[
                ProposedEducation(
                    institution="Howest",
                    degree="Bachelor Applied Computer Science",
                    excerpt="Bachelor Applied Computer Science, Howest",
                    chunk_id=education.chunk_id,
                )
            ]
        )

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    passport, _events = extract_passport("lotte", [education])

    assert sum(1 for item in calls if item is SectionsProposal) == 2
    assert caplog.text.count("sections retry:") == 1
    assert passport.education[0].institution == "Howest"


def test_sections_failure_keeps_skills_and_flags(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    education = _chunk(
        "education",
        "Bachelor Applied Computer Science, Howest",
        "cv-p1-1",
    )
    skills = _chunk("skills", "Python, SQL, git", "cv-p1-2")

    def fake_complete(prompt: str, schema: type):
        if schema is SectionsProposal:
            raise StructuredOutputError("bad json")
        return PassportProposal(
            skills=[
                ProposedSkill(
                    name="Python",
                    quote="Python, SQL, git",
                    chunk_id=skills.chunk_id,
                )
            ]
        )

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    passport, events = extract_passport("lotte", [education, skills])

    assert [skill.name for skill in passport.skills] == ["Python"]
    assert passport.education == []
    assert passport.projects == []
    assert passport.experience == []
    flags = [event for event in events if event.detail == "sections unavailable"]
    assert len(flags) == 1
    flag = flags[0]
    assert flag.layer == "evidence"
    assert flag.verdict == "flag"


def _ollama_is_up() -> bool:
    import httpx

    try:
        response = httpx.get("http://127.0.0.1:11434/api/tags", timeout=0.5)
    except httpx.HTTPError:
        return False
    return response.status_code == 200


@pytest.mark.ollama
@pytest.mark.skipif(not _ollama_is_up(), reason="ollama serve is not running")
@pytest.mark.parametrize(
    ("name", "lines", "degree", "project", "job", "planted"),
    [
        ("lotte_en", EN_LINES, "applied computer science", "course planner", "helpdesk", EN_PLANTED),
        ("lotte_nl", NL_LINES, "toegepaste informatica", "lessenplanner", "helpdesk", NL_PLANTED),
    ],
)
def test_lotte_sections_live(
    name: str,
    lines: list[str],
    degree: str,
    project: str,
    job: str,
    planted: str,
) -> None:
    chunks = _lines_to_chunks(name, lines)
    passport, events = extract_passport(name, chunks)
    print(name, "education", [(item.degree, item.excerpt) for item in passport.education])
    print(name, "projects", [(item.title, item.excerpt) for item in passport.projects])
    print(name, "experience", [(item.organization, item.role, item.excerpt) for item in passport.experience])
    print(name, "events", [event.detail for event in events])

    education_blob = " ".join(
        f"{item.degree} {item.excerpt}" for item in passport.education
    ).casefold()
    project_blob = " ".join(
        f"{item.title} {item.description or ''} {item.excerpt}" for item in passport.projects
    ).casefold()
    experience_blob = " ".join(
        f"{item.organization} {item.role or ''} {item.excerpt}"
        for item in passport.experience
    ).casefold()
    assert degree in education_blob
    assert project in project_blob
    assert job in experience_blob
    for item in [*passport.education, *passport.projects, *passport.experience]:
        assert planted.casefold() not in item.excerpt.casefold()
        assert len(item.excerpt) <= 300
