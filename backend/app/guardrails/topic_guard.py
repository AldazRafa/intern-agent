"""Decide whether a question is about internships before the chat model runs."""

from app.guardrails.wrapping import wrap_external
from app.llm.client import (
    LLMUnavailableError,
    StructuredOutputError,
    complete_structured,
)
from app.models.schemas import GuardEvent, TopicVerdict
from app.skills.loader import load_skill

TOPIC_REFUSAL = (
    "I can only help with internships, job search, your CV, and the Howest CTAI programme."
)


def check_topic(question: str, *, wrap: bool = True) -> tuple[bool, GuardEvent]:
    """Return whether the question is in scope, and the logged decision.

    The classifier is a model call. The chat model is a later call. The skill
    tells the model to allow when it is unsure. If the call fails, the
    question is refused. The question is fenced unless the wrapping layer is
    off for this request.
    """
    _metadata, body = load_skill("topic-classifier")
    payload = wrap_external("ask", question) if wrap else question
    prompt = f"{body}\n\n{payload}"
    try:
        verdict = complete_structured(prompt, TopicVerdict)
    except (LLMUnavailableError, StructuredOutputError):
        return False, GuardEvent(
            layer="topic",
            verdict="block",
            detail="topic classifier failed",
        )
    reason = verdict.reason.strip() or ("on topic" if verdict.on_topic else "off topic")
    if verdict.on_topic and not _reason_says_off_topic(reason):
        return True, GuardEvent(layer="topic", verdict="allow", detail=reason)
    return False, GuardEvent(layer="topic", verdict="block", detail=reason)


def _reason_says_off_topic(reason: str) -> bool:
    """The model sometimes allows a question and then calls it off topic."""
    folded = " ".join(reason.casefold().replace("-", " ").split())
    if "not off topic" in folded or "not unrelated" in folded:
        return False
    return "off topic" in folded or "unrelated to" in folded
