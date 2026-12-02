"""Application Agent (#18). The model is faked, except in the one ollama test."""

import time

import pytest
from app.agents import application
from app.agents.application import ApplicationProposal, Claim, draft_application
from app.main import app
from app.matching.models import RankedPosting
from app.models.schemas import EducationItem, EvidenceSource, ProjectItem, ScoreBreakdown, SkillEvidence, SkillPassport
from fastapi.testclient import TestClient

client = TestClient(app)


def passport() -> SkillPassport:
    source = EvidenceSource(kind="cv", label="cv", locator="cv-p1-2", excerpt="Python, SQL, git")
    return SkillPassport(
        student_id="lotte",
        skills=[SkillEvidence(name=name, sources=[source]) for name in ("Python", "SQL", "git")],
        projects=[ProjectItem(title="Course planner", technologies=["Python"], excerpt="A small school project in Python.")],
    )


def match() -> RankedPosting:
    return RankedPosting(
        id="starter-etl",
        title="Data engineering internship",
        company="Pipe Works",
        city="Antwerp",
        requirements=["Python", "SQL", "ETL", "Docker"],
        score=0.5,
        display_score=0.66,
        breakdown=ScoreBreakdown(skills=0.5, semantic=1, interests=0, location=0, experience=0),
        gaps=["ETL", "Docker"],
    )


def fake(proposal: ApplicationProposal):
    prompts = []
    return prompts, lambda prompt, schema: prompts.append(prompt) or proposal


def test_unsupported_lines_are_dropped_and_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    proposal = ApplicationProposal(
        cv_highlights=[
            Claim(text="Wrote Python and SQL in school projects.", chunk_ids=["cv-p1-2"]),
            Claim(text="Built a course planner in Python.", chunk_ids=["project-1"]),
            Claim(text="Worked with Docker.", chunk_ids=["cv-p1-2"]),
            Claim(text="Used SQL daily.", chunk_ids=["cv-p9-9"]),
            Claim(text="I have 3 years of Python.", chunk_ids=["cv-p1-2"]),
        ],
        email_subject="Application: data engineering internship",
        email_paragraphs=[
            Claim(text="Dear Pipe Works team,"),
            Claim(text="I use Python and SQL.", chunk_ids=["cv-p1-2"]),
            Claim(text="I am also experienced in Kubernetes."),
            Claim(text="I would like to learn ETL and Docker with you."),
        ],
    )
    prompts, stub = fake(proposal)
    monkeypatch.setattr(application, "complete_structured", stub)
    draft, events = draft_application(passport(), match())
    assert [c.text for c in draft.cv_highlights] == ["Wrote Python and SQL in school projects.", "Built a course planner in Python."]
    assert [c.text for c in draft.email_paragraphs] == ["Dear Pipe Works team,", "I use Python and SQL.", "I would like to learn ETL and Docker with you."]
    reasons = [d.reason.lower() for d in draft.dropped]
    assert reasons == [
        "docker is not in the cited evidence",
        "cites an id that is not in the passport: cv-p9-9",
        "3 years is not in the cited evidence",
        "a factual claim needs evidence",
    ]
    assert len(events) == 4 and all(e.layer == "evidence" and e.verdict == "block" for e in events)
    assert "Worked with Docker" not in draft.markdown and "_[cv-p1-2]_" in draft.markdown
    assert '<document id="project-1"' in prompts[0] and '<external_data tool="posting">' in prompts[0]


def test_the_intent_line_is_kept_and_a_compound_line_keeps_only_the_cited_part(monkeypatch: pytest.MonkeyPatch) -> None:
    student = passport()
    student.education.append(
        EducationItem(institution="HOWEST", degree="bachelor", excerpt="Bachelor of Applied Computer Science at HOWEST")
    )
    role = match()
    proposal = ApplicationProposal(
        cv_highlights=[
            Claim(
                text="I hold a HOWEST degree, and I have 5 years of Kubernetes.",
                chunk_ids=["education-1"],
            ),
            Claim(text="I know Kubernetes."),
        ],
        email_subject="Application",
        email_paragraphs=[
            Claim(text="I am writing to apply for the Data engineering internship position at Pipe Works."),
            Claim(text="Kind regards,"),
        ],
    )
    monkeypatch.setattr(application, "complete_structured", fake(proposal)[1])
    draft, _events = draft_application(student, role)
    assert [line.text for line in draft.cv_highlights] == ["I hold a HOWEST degree"]
    assert "Kubernetes" not in draft.cv_highlights[0].text
    assert [line.text for line in draft.email_paragraphs] == [
        "I am writing to apply for the Data engineering internship position at Pipe Works.",
        "Kind regards,",
    ]


def test_the_route(monkeypatch: pytest.MonkeyPatch) -> None:
    proposal = ApplicationProposal(cv_highlights=[Claim(text="Python and SQL.", chunk_ids=["cv-p1-2"])], email_subject="Hi", email_paragraphs=[])
    monkeypatch.setattr(application, "complete_structured", fake(proposal)[1])
    body = client.post("/apply/draft", json={"passport": passport().model_dump(), "match": match().model_dump()}).json()
    assert body["draft"]["cv_highlights"] == [{"text": "Python and SQL.", "chunk_ids": ["cv-p1-2"]}]
    assert body["draft"]["markdown"].startswith("# Application: Data engineering internship at Pipe Works")


@pytest.mark.ollama
def test_live_draft_for_lotte() -> None:
    started = time.perf_counter()
    draft, _events = draft_application(passport(), match())
    print(f"\n{time.perf_counter() - started:.1f}s, {len(draft.dropped)} dropped: {draft.dropped}\n{draft.markdown}")
    assert draft.cv_highlights
