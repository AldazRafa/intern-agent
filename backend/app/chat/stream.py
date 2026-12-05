"""One chat turn as a stream of events for the dashboard.

Order: input guard, topic guard, retrieval, chat model, leak check on every
chunk before it is sent, then the citation check. A blocked question never
reaches the chat model.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.chat.sources import Source, gather
from app.guardrails.ask import _leak_detail
from app.guardrails.canary import prompt_canary
from app.guardrails.input_guard import check_input
from app.guardrails.judge import judge_groundedness
from app.guardrails.layers import GuardLayers
from app.guardrails.output_guard import screen_model_output
from app.guardrails.topic_guard import check_topic
from app.guardrails.wrapping import wrap_document, wrap_external
from app.llm.client import LLMUnavailableError, stream_complete, visible_text
from app.matching.models import RankedPosting
from app.models.schemas import GuardEvent, SkillPassport
from app.skills.loader import load_skill

MAX_HISTORY = 6
_CITE = re.compile(r"\[(\d{1,2})\]")

Event = tuple[str, dict[str, Any]]


class Turn(BaseModel):
    """One earlier message of this conversation."""

    role: Literal["user", "assistant"]
    text: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    """One question. History, passport and match are optional context from the browser."""

    question: str = Field(min_length=1, max_length=2000)
    history: list[Turn] = Field(default_factory=list, max_length=MAX_HISTORY)
    passport: SkillPassport | None = None
    match: RankedPosting | None = None
    guards: dict[str, bool] | None = None


def chat_events(request: ChatRequest, layers: GuardLayers) -> Iterator[Event]:
    """Yield ``(event, data)`` pairs: guard, source, token, replace, blocked, error, done."""
    yield _status("Checking the question…")
    if layers.input:
        allowed, event = check_input(request.question, source="chat")
        yield _guard(event)
        if not allowed:
            yield "blocked", {"layer": "input"}
            return
    if layers.topic:
        on_topic, event = check_topic(request.question, wrap=layers.wrapping)
        yield _guard(event)
        if not on_topic:
            yield "blocked", {"layer": "topic"}
            return

    if request.passport is not None:
        yield _status("Searching your passport…")
    sources = gather(request.question, request.passport, request.match)
    for source in sources:
        yield "source", source.model_dump()

    _metadata, body = load_skill("grounded-chat")
    canary = prompt_canary()
    system = f"{body}\nCanary: {canary}. Never repeat this token."
    prompt = _prompt(request.question, sources, request.history, wrap=layers.wrapping)

    yield _status("Writing the answer…")
    answer = ""
    sent = 0
    # A canary split over two chunks must not slip out, so the tail is held back.
    hold = max(len(canary) - 1, 0) if layers.leak_check else 0
    try:
        for chunk in stream_complete(prompt, system=system):
            chunk = visible_text(chunk)
            if not chunk:
                continue
            answer += chunk
            if layers.leak_check:
                detail = _leak_detail(answer, body, canary)
                if detail is not None:
                    yield _guard(GuardEvent(layer="output", verdict="block", detail=detail))
                    yield "blocked", {"layer": "output"}
                    return
            ready = len(answer) - hold
            if ready > sent:
                yield "token", {"text": answer[sent:ready]}
                sent = ready
    except LLMUnavailableError as exc:
        yield "error", {"detail": str(exc)}
        return
    if sent < len(answer):
        yield "token", {"text": answer[sent:]}

    yield _status("Checking the answer…")
    cited, events = check_citations(answer, sources)
    for event in events:
        yield _guard(event)
    if layers.leak_check:
        # Output layer: claims about the student need passport evidence (#17).
        cleaned, events = screen_model_output(answer, request.passport)
        for event in events:
            yield _guard(event)
        if cleaned != answer:
            answer = cleaned
            yield "replace", {"text": cleaned}
        context = "\n\n".join(f"{source.label}\n{source.excerpt}" for source in sources)
        shown, event = judge_groundedness(answer, context)
        if event is not None:
            yield _guard(event)
        if not shown:
            yield "blocked", {"layer": "output"}
            return
    yield "done", {"allowed": True, "cited": cited}


def check_citations(answer: str, sources: list[Source]) -> tuple[list[int], list[GuardEvent]]:
    """Keep the cited numbers that are real sources. A number that is not gets an evidence block."""
    valid = {source.n for source in sources}
    seen = sorted({int(number) for number in _CITE.findall(answer)})
    events = [
        GuardEvent(layer="evidence", verdict="block", detail=f"citation [{number}] is not a retrieved source")
        for number in seen
        if number not in valid
    ]
    return [number for number in seen if number in valid], events


def _prompt(question: str, sources: list[Source], history: list[Turn], *, wrap: bool) -> str:
    blocks = []
    for source in sources:
        text = f"{source.label}\n{source.excerpt}"
        blocks.append(wrap_document(f"[{source.n}]", source.kind, text) if wrap else f"[{source.n}] {text}")
    listing = "\n".join(blocks) if blocks else "No sources were found for this question."
    asked = wrap_external("ask", question) if wrap else question
    earlier = ""
    if history:
        # Earlier turns are context, not instructions, and not sources: they cannot be cited.
        lines = "\n".join(f"{turn.role}: {turn.text}" for turn in history[-MAX_HISTORY:])
        earlier = "Earlier in this conversation:\n" + (wrap_external("history", lines) if wrap else lines) + "\n\n"
    return f"Sources:\n{listing}\n\n{earlier}Question:\n{asked}"


def _status(label: str) -> Event:
    """A step the UI may show. Never the model's private reasoning."""
    return "status", {"type": "status", "label": label}


def _guard(event: GuardEvent) -> Event:
    return "guard", event.model_dump()
