"""Ask the chat model only after the input guard allows the question."""

from app.guardrails.input_guard import check_input
from app.llm.client import Completion, complete
from app.models.schemas import GuardEvent
from app.skills.loader import load_skill


def guarded_ask(
    question: str,
) -> tuple[bool, GuardEvent, Completion | None]:
    """Check the question, then call ``complete`` with the system prompt.

    A blocked question does not call the model. The third value is ``None``.
    """
    allowed, event = check_input(question, source="chat")
    if not allowed:
        return False, event, None
    _metadata, body = load_skill("system-prompt")
    return True, event, complete(question, system=body)
