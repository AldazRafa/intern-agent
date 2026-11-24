"""Heading lists, quote cleanup, and projects taken from experience bullets."""

from pathlib import Path

import pytest

from app.ingestion.pdf import parse_pdf
from app.models.schemas import (
    DocumentChunk,
    PassportProposal,
    ProposedExperience,
    ProposedProject,
    ProposedSkill,
    SectionsProposal,
)
from app.passport.extract import extract_passport

FIXTURE = Path(__file__).parent / "fixtures" / "two_column_cv.txt"
SKILLS_LINE = "Technical Skills: Python, Docker, FastAPI"
JOB_LINE = "Student Administrative Assistant Sept 2025 – Present"
JOB_QUOTE = "Student Administrative Assistant Sept 2025 - Present"


def _chunk(section: str, text: str, chunk_id: str) -> DocumentChunk:
    return DocumentChunk(
        source_kind="cv",
        file_name="mila.txt",
        section=section,  # type: ignore[arg-type]
        page=1,
        chunk_id=chunk_id,
        text=text,
    )


def _skills(names: list[str], quote: str, chunk_id: str) -> PassportProposal:
    return PassportProposal(
        skills=[
            ProposedSkill(name=name, quote=quote, chunk_id=chunk_id) for name in names
        ]
    )


def test_two_column_fixture_splits_the_skill_list_and_keeps_a_built_project(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = FIXTURE.read_text(encoding="utf-8")
    assert SKILLS_LINE in text
    assert "\nProjects\n" not in text
    chunks = parse_pdf(FIXTURE, kind="cv")
    assert "projects" not in {chunk.section for chunk in chunks}
    experience = next(chunk for chunk in chunks if chunk.section == "experience")
    assert SKILLS_LINE in experience.text
    assert "Built a small timetable app for a class" in experience.text

    def fake_complete(prompt: str, schema: type):
        if schema is PassportProposal:
            return PassportProposal(
                skills=[
                    ProposedSkill(
                        name="Technical Skills",
                        quote=SKILLS_LINE,
                        chunk_id=experience.chunk_id,
                    )
                ]
            )
        return SectionsProposal(
            experience=[
                ProposedExperience(
                    organization="Howest",
                    role="Student Administrative Assistant",
                    start="Sept 2025",
                    end="Present",
                    excerpt=JOB_QUOTE,
                    chunk_id=experience.chunk_id,
                )
            ],
            projects=[
                ProposedProject(
                    title="timetable app",
                    excerpt="Built a small timetable app for a class",
                    chunk_id=experience.chunk_id,
                ),
                ProposedProject(
                    title="Picnic roster",
                    excerpt=JOB_QUOTE,
                    chunk_id=experience.chunk_id,
                ),
            ],
        )

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    passport, events = extract_passport("mila", chunks)

    assert [skill.name for skill in passport.skills] == ["Python", "Docker", "FastAPI"]
    assert passport.projects[0].title == "timetable app"
    assert "Built a small timetable app" in passport.projects[0].excerpt
    assert [item.title for item in passport.projects] == ["timetable app"]
    job = passport.experience[0]
    assert job.role == "Student Administrative Assistant"
    assert job.start == "Sept 2025"
    assert job.end == "Present"
    flags = [event for event in events if event.detail == "no project section"]
    assert len(flags) == 1
    assert flags[0].verdict == "flag"


@pytest.mark.parametrize(
    ("quote", "names"),
    [
        ("Python, Docker, FastAPI", ["Python", "Docker", "FastAPI"]),
        ("Python | Docker", ["Python", "Docker"]),
        ("• Python", ["Python"]),
    ],
)
def test_heading_lists_split_into_skills(
    monkeypatch: pytest.MonkeyPatch,
    quote: str,
    names: list[str],
) -> None:
    skills = _chunk("skills", quote, "cv-p1-1")

    def fake_complete(prompt: str, schema: type):
        if schema is SectionsProposal:
            return SectionsProposal()
        return _skills(["Skills"], quote, skills.chunk_id)

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    passport, events = extract_passport("mila", [skills])

    assert [skill.name for skill in passport.skills] == names
    assert all(event.detail != "Skills: skill name is a section heading" for event in events)


def test_a_long_list_item_is_still_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    quote = "Python, one two three four five"
    skills = _chunk("skills", quote, "cv-p1-1")

    def fake_complete(prompt: str, schema: type):
        if schema is SectionsProposal:
            return SectionsProposal()
        return _skills(["Technical Skills"], quote, skills.chunk_id)

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    passport, events = extract_passport("mila", [skills])

    assert [skill.name for skill in passport.skills] == ["Python"]
    assert any("longer than 4 words" in event.detail for event in events)


def test_a_heading_without_a_list_is_still_dropped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    skills = _chunk("skills", "Python", "cv-p1-1")

    def fake_complete(prompt: str, schema: type):
        if schema is SectionsProposal:
            return SectionsProposal()
        return _skills(["Certifications"], "Python", skills.chunk_id)

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    passport, events = extract_passport("mila", [skills])

    assert passport.skills == []
    assert events[0].detail == "Certifications: skill name is a section heading"


def test_quotes_match_after_dashes_bullets_and_ligatures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    text = "Proficient in o\ufb03ce\n\u201cPython\u201d \u2022 Docker"
    skills = _chunk("skills", text, "cv-p1-1")

    def fake_complete(prompt: str, schema: type):
        if schema is SectionsProposal:
            return SectionsProposal()
        return PassportProposal(
            skills=[
                ProposedSkill(name="office", quote="office", chunk_id=skills.chunk_id),
                ProposedSkill(name="Python", quote='"Python"', chunk_id=skills.chunk_id),
                ProposedSkill(name="Docker", quote="Docker", chunk_id=skills.chunk_id),
            ]
        )

    monkeypatch.setattr("app.passport.extract.complete_structured", fake_complete)
    passport, _events = extract_passport("mila", [skills])

    assert [skill.name for skill in passport.skills] == ["office", "Python", "Docker"]
