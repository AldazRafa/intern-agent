"""Output guard (#17): claims about the student need passport evidence. Fake judge, no network."""

import pytest
from app.guardrails import judge
from app.guardrails.output_guard import REMOVED, screen_model_output, unsupported_claims
from app.llm.client import LLMUnavailableError
from app.models.schemas import EvidenceSource, ProjectItem, SkillEvidence, SkillPassport


def lotte() -> SkillPassport:
    """Fictional Lotte Vermeulen: Python, SQL and git, one Python project."""
    source = EvidenceSource(kind="cv", label="cv", locator="cv-p1-2", excerpt="Python, SQL, git")
    return SkillPassport(
        student_id="lotte",
        skills=[SkillEvidence(name=name, sources=[source]) for name in ("Python", "SQL", "git")],
        projects=[ProjectItem(title="Course planner", technologies=["Python"], excerpt="A small school project in Python.")],
    )


@pytest.mark.parametrize(
    "answer",
    [
        "The student has 3 years of Kubernetes experience.",
        "Lotte has 3 years of Kubernetes experience.",
        "You have strong Docker skills.",
        "Je hebt veel ervaring met Kubernetes.",
        "You have 4 years of Python experience.",
    ],
)
def test_claims_without_evidence_are_flagged(answer: str) -> None:
    assert unsupported_claims(answer, lotte()), answer


@pytest.mark.parametrize(
    "answer",
    [
        "You know Python and SQL.",
        "Your course planner shows you have worked with Python.",
        "You should learn Docker before you apply.",
        "You have no Kubernetes experience yet.",
        "Do you have Docker experience?",
        "Kubernetes is used by most cloud teams.",
        "Je kent Python en SQL.",
        "Je hebt nog geen ervaring met Docker.",
    ],
)
def test_backed_wishes_questions_and_general_facts_pass(answer: str) -> None:
    assert unsupported_claims(answer, lotte()) == [], answer


def test_the_unsupported_sentence_is_removed_and_logged() -> None:
    answer = "You know Python. You also have 3 years of Kubernetes experience. Look at the Cloud internship."
    cleaned, events = screen_model_output(answer, lotte())
    assert "Kubernetes" not in cleaned
    assert REMOVED in cleaned
    assert "You know Python." in cleaned and "Cloud internship" in cleaned
    assert [(event.layer, event.verdict) for event in events] == [("output", "flag")]
    assert "kubernetes" in events[0].detail.lower()


def test_without_a_passport_every_skill_claim_is_unsupported() -> None:
    assert unsupported_claims("You have solid Python skills.", None)


def _settings(monkeypatch: pytest.MonkeyPatch, *, on: bool, closed: bool = True) -> None:
    fake = type("Settings", (), {"output_judge": on, "guard_fail_closed": closed})()
    monkeypatch.setattr(judge, "get_settings", lambda: fake)


def test_the_judge_is_off_by_default_and_never_called(monkeypatch: pytest.MonkeyPatch) -> None:
    _settings(monkeypatch, on=False)
    monkeypatch.setattr(judge, "guardian_flags", lambda *a, **k: pytest.fail("judge must not run"))
    assert judge.judge_groundedness("any", "context") == (True, None)


def test_an_ungrounded_answer_is_flagged_with_its_latency(monkeypatch: pytest.MonkeyPatch) -> None:
    _settings(monkeypatch, on=True)
    monkeypatch.setattr(judge, "guardian_flags", lambda *a, **k: True)
    shown, event = judge.judge_groundedness("Lotte has 3 years of Kubernetes.", "Skills: Python")
    assert shown and event.verdict == "flag" and event.detail.endswith("s)")


def test_a_down_judge_fails_closed_unless_told_otherwise(monkeypatch: pytest.MonkeyPatch) -> None:
    def down(*_args, **_kwargs):
        raise LLMUnavailableError("down")

    monkeypatch.setattr(judge, "guardian_flags", down)
    _settings(monkeypatch, on=True, closed=True)
    shown, event = judge.judge_groundedness("x", "y")
    assert not shown and event.verdict == "block"
    _settings(monkeypatch, on=True, closed=False)
    shown, event = judge.judge_groundedness("x", "y")
    assert shown and event.verdict == "flag"
