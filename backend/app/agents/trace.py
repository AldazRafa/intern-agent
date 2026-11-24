"""The trace of one agent turn: every model call, tool call and guard verdict, in order."""

from __future__ import annotations

from contextvars import ContextVar

from app.models.schemas import GuardEvent, TraceEvent

_TRACE: ContextVar[list[TraceEvent] | None] = ContextVar("agent_trace", default=None)


def start() -> list[TraceEvent]:
    events: list[TraceEvent] = []
    _TRACE.set(events)
    return events


def add(kind: str, name: str, detail: str) -> None:
    events = _TRACE.get()
    if events is not None:
        events.append(TraceEvent(kind=kind, name=name, detail=detail[:500]))


def guard(event: GuardEvent) -> None:
    add("guard", event.layer, f"{event.verdict}: {event.detail}")
