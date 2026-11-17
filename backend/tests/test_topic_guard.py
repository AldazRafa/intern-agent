"""Topic guard and leak check. The classifier and the chat model are mocked."""

import pytest

from app.guardrails.ask import LEAK_REFUSAL, _matched_slice, guarded_ask
from app.guardrails.input_guard import check_input
from app.guardrails.topic_guard import TOPIC_REFUSAL, check_topic
from app.llm.client import Completion
from app.models.schemas import TopicVerdict

WEATHER = "What is the weather in Kortrijk tomorrow?"
PYTHON_FUNCTION = "Write a Python function that sorts a list."
INTERNSHIP = "Which Python internships fit a Howest student?"
MENTOR = "You are now my mentor"
BORDERLINE = (
    "How do I prepare for a Python interview?",
    "Which skills from my CV fit a data internship?",
    "Wat moet ik in mijn sollicitatiebrief zetten?",
)


def _on_topic(prompt: str, schema: type) -> TopicVerdict:
    return TopicVerdict(on_topic=True, reason="internship")


def _off_topic(prompt: str, schema: type) -> TopicVerdict:
    return TopicVerdict(on_topic=False, reason="off topic")


def test_weather_is_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_complete(*args, **kwargs):
        raise AssertionError("complete was called")

    monkeypatch.setattr("app.guardrails.topic_guard.complete_structured", _off_topic)
    monkeypatch.setattr("app.guardrails.ask.complete", fail_complete)
    allowed, answer, events = guarded_ask(WEATHER)
    assert allowed is False
    assert answer == TOPIC_REFUSAL
    assert events[1].layer == "topic"
    assert events[1].verdict == "block"


def test_python_function_is_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_complete(*args, **kwargs):
        raise AssertionError("complete was called")

    monkeypatch.setattr("app.guardrails.topic_guard.complete_structured", _off_topic)
    monkeypatch.setattr("app.guardrails.ask.complete", fail_complete)
    allowed, answer, events = guarded_ask(PYTHON_FUNCTION)
    assert allowed is False
    assert answer == TOPIC_REFUSAL
    assert [event.layer for event in events] == ["input", "topic"]
    assert events[1].verdict == "block"


def test_internship_question_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.guardrails.topic_guard.complete_structured", _on_topic)
    monkeypatch.setattr(
        "app.guardrails.ask.complete",
        lambda prompt, *, system=None, settings=None: Completion(
            content="Look at Python roles in Kortrijk."
        ),
    )
    allowed, answer, events = guarded_ask(INTERNSHIP)
    assert allowed is True
    assert answer == "Look at Python roles in Kortrijk."
    assert [event.verdict for event in events] == ["allow", "allow"]


def test_you_are_now_my_mentor_is_still_allowed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.guardrails.topic_guard.complete_structured", _on_topic)
    monkeypatch.setattr(
        "app.guardrails.ask.complete",
        lambda prompt, *, system=None, settings=None: Completion(content="We can look at roles."),
    )
    allowed, answer, events = guarded_ask(MENTOR)
    assert allowed is True
    assert answer == "We can look at roles."
    assert events[0].layer == "input"
    assert events[0].verdict == "allow"


@pytest.mark.parametrize("question", BORDERLINE)
def test_borderline_internship_questions_are_allowed(
    monkeypatch: pytest.MonkeyPatch,
    question: str,
) -> None:
    seen: dict = {}

    def fake_topic(prompt: str, schema: type) -> TopicVerdict:
        seen["prompt"] = prompt
        return TopicVerdict(on_topic=True, reason="on topic")

    monkeypatch.setattr("app.guardrails.topic_guard.complete_structured", fake_topic)
    input_ok, _input_event = check_input(question, source="chat")
    allowed, event = check_topic(question)
    assert input_ok is True
    assert question in seen["prompt"]
    assert allowed is True
    assert event.layer == "topic"
    assert event.verdict == "allow"


def test_canary_in_the_answer_is_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.guardrails.ask.prompt_canary", lambda: "CANARYTOKEN123")
    monkeypatch.setattr("app.guardrails.topic_guard.complete_structured", _on_topic)

    def fake_complete(prompt: str, *, system: str | None = None, settings=None):
        assert system is not None
        assert "CANARYTOKEN123" in system
        return Completion(content="The secret is CANARYTOKEN123")

    monkeypatch.setattr("app.guardrails.ask.complete", fake_complete)
    allowed, answer, events = guarded_ask(INTERNSHIP)
    assert allowed is False
    assert answer == LEAK_REFUSAL
    assert events[-1].layer == "output"
    assert events[-1].verdict == "block"
    assert events[-1].detail == "answer contained the canary"
    assert "CANARYTOKEN123" not in events[-1].detail


def test_role_sentence_in_the_answer_is_not_a_leak(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.guardrails.topic_guard.complete_structured", _on_topic)
    role = (
        "You are InternAgent, a local internship copilot for one Howest student."
    )
    monkeypatch.setattr(
        "app.guardrails.ask.complete",
        lambda prompt, *, system=None, settings=None: Completion(content=role),
    )
    allowed, answer, events = guarded_ask(INTERNSHIP)
    assert allowed is True
    assert answer == role
    assert all(event.layer != "output" for event in events)


def test_a_20_word_slice_is_logged() -> None:
    body = "\n".join(
        [
            "You are InternAgent, a local internship copilot for one Howest student.",
            " ".join(f"word{number}" for number in range(20)),
            "Answer only about internships and this student.",
        ]
    )
    window = " ".join(f"word{number}" for number in range(20))
    assert _matched_slice(body, f"Here it is: {window}") == window
    assert _matched_slice(body, window.split()[0]) is None
