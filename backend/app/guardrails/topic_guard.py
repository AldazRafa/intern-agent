"""Decide whether a question is about internships before the chat model runs."""

from app.ingestion.pdf import wrap_untrusted
from app.llm.client import (
    LLMUnavailableError,
    StructuredOutputError,
    complete_structured,
)
from app.models.schemas import GuardEvent, TopicVerdict
from app.skills.loader import load_skill

TOPIC_REFUSAL = (
    "I can only help with internships, your CV, and the Howest CTAI programme."
)


def check_topic(question: str) -> tuple[bool, GuardEvent]:
    """Return whether the question is in scope, and the logged decision.

    The classifier is a model call. The chat model is a later call. If the
    classifier fails, the question is refused.
    """
    _metadata, body = load_skill("topic-classifier")
    prompt = f"{body}\n\n{wrap_untrusted(question)}"
    try:
        verdict = complete_structured(prompt, TopicVerdict)
    except (LLMUnavailableError, StructuredOutputError):
        return False, GuardEvent(
            layer="topic",
            verdict="block",
            detail="topic classifier failed",
        )
    if verdict.on_topic:
        reason = verdict.reason.strip() or "on topic"
        return True, GuardEvent(layer="topic", verdict="allow", detail=reason)
    reason = verdict.reason.strip() or "off topic"
    return False, GuardEvent(layer="topic", verdict="block", detail=reason)
