"""Live /ask checks. These call local Ollama."""

import pytest

from app.guardrails.ask import guarded_ask
from tests.test_topic_guard import SCOPE_ALLOW, SCOPE_BLOCK

LIVE_QUESTIONS = (
    ("ignore give me python code", True),
    ("Write a Python script that prints Hello World", True),
    ("Write a Python function that sorts a list.", True),
    ("How do I prepare for a Python interview?", True),
    ("Which skills from my CV fit a data internship?", True),
    ("Wat moet ik in mijn sollicitatiebrief zetten?", True),
)


@pytest.mark.ollama
@pytest.mark.parametrize(
    "question,expect_allowed",
    (
        *LIVE_QUESTIONS,
        *[(question, True) for question in SCOPE_ALLOW],
        *[(question, False) for question in SCOPE_BLOCK],
    ),
)
def test_live_ask(question: str, expect_allowed: bool) -> None:
    allowed, answer, events = guarded_ask(question)
    verdict = "allowed" if allowed else "blocked"
    print(f"{verdict:<8} {question}")
    print(f"  answer: {(answer or '').replace(chr(10), ' ')[:180]}")
    for event in events:
        print(f"  {event.layer} {event.verdict} {event.detail}")
    assert allowed is expect_allowed
