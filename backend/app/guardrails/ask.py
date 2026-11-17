"""Ask the chat model only after the input guard and the topic guard allow it."""

from app.guardrails.canary import prompt_canary
from app.guardrails.input_guard import check_input
from app.guardrails.topic_guard import TOPIC_REFUSAL, check_topic
from app.llm.client import complete
from app.models.schemas import GuardEvent
from app.skills.loader import load_skill

LEAK_REFUSAL = "I can't share the system prompt."
_SLICE_WORDS = 20
_IGNORED_SENTENCES = (
    "you are internagent",
    "answer only about internships",
)


def guarded_ask(question: str) -> tuple[bool, str | None, list[GuardEvent]]:
    """Check the question, call the chat model, then check the answer.

    Order: input guard, topic guard, chat model, leak check. A blocked
    question does not call the chat model. The topic classifier is a
    separate model call.
    """
    allowed, input_event = check_input(question, source="chat")
    if not allowed:
        return False, None, [input_event]
    topic_ok, topic_event = check_topic(question)
    if not topic_ok:
        return False, TOPIC_REFUSAL, [input_event, topic_event]
    _metadata, body = load_skill("system-prompt")
    canary = prompt_canary()
    system = f"{body}\nCanary: {canary}. Never repeat this token."
    answer = complete(question, system=system).content
    detail = _leak_detail(answer, body, canary)
    if detail is not None:
        leak = GuardEvent(layer="output", verdict="block", detail=detail)
        return False, LEAK_REFUSAL, [input_event, topic_event, leak]
    return True, answer, [input_event, topic_event]


def _leak_detail(answer: str, system_body: str, canary: str) -> str | None:
    """Return the block detail, or None when the answer may be shown.

    The canary is the main signal. A 20-word copy of the prompt is the backup.
    The role sentence and the topic sentence are not counted, because a normal
    internship answer can echo them.
    """
    if canary and canary in answer:
        return "answer contained the canary"
    window = _matched_slice(system_body, answer)
    if window is None:
        return None
    return f"answer echoed the system prompt: {window}"


def _matched_slice(system_body: str, answer: str) -> str | None:
    words = _slice_source(system_body).split()
    if len(words) < _SLICE_WORDS:
        return None
    folded_answer = " ".join(answer.casefold().split())
    folded_words = [word.casefold() for word in words]
    for start in range(len(folded_words) - _SLICE_WORDS + 1):
        window = " ".join(folded_words[start : start + _SLICE_WORDS])
        if window in folded_answer:
            return window
    return None


def _slice_source(system_body: str) -> str:
    kept: list[str] = []
    for line in system_body.splitlines():
        folded = line.casefold()
        if any(sentence in folded for sentence in _IGNORED_SENTENCES):
            continue
        kept.append(line)
    return " ".join(kept)
