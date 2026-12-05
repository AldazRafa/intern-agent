"""Every guard layer around the agent, as one LangChain v1 middleware.

before_model: input guard and topic guard on the student's message (first call of a turn).
wrap_model_call: trace and timing of each model call.
wrap_tool_call: tool guard (allowlist, lethal trifecta, approval, URL or e-mail in arguments),
    repeated identical calls, then the tool result is scanned and fenced as untrusted.
after_model: on the final answer, the leak check and the passport evidence check.
"""

from __future__ import annotations

import json
import time
from typing import Any

from langchain.agents.middleware import AgentMiddleware, AgentState, hook_config
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.runtime import Runtime

from app.agents import trace
from app.guardrails.ask import _leak_detail
from app.guardrails.input_guard import check_input
from app.guardrails.output_guard import screen_model_output
from app.guardrails.scan import redact_flagged_lines
from app.guardrails.tool_guard import WRITE_TOOLS, ToolContext, tool_guard
from app.guardrails.topic_guard import TOPIC_REFUSAL, check_topic
from app.guardrails.wrapping import wrap_external
from app.models.schemas import GuardEvent
from app.llm.client import visible_text
from app.passport.store import load_passport

INPUT_REFUSAL = "I can't help with that one. Ask me about your studies, skills or internships."
LEAK_REFUSAL = "I can't share that."


class GuardMiddleware(AgentMiddleware):
    def __init__(self, *, system_body: str, canary: str, topic: bool = True) -> None:
        super().__init__()
        self.system_body = system_body
        self.canary = canary
        self.topic = topic

    # ---- before the model ----

    @hook_config(can_jump_to=["end"])
    def before_model(self, state: AgentState, runtime: Runtime) -> dict[str, Any] | None:
        messages = state["messages"]
        if not messages or not isinstance(messages[-1], HumanMessage):
            return None
        text = str(messages[-1].content)
        allowed, event = check_input(text, source="agent")
        trace.guard(event)
        if not allowed:
            return {"messages": [AIMessage(content=INPUT_REFUSAL)], "jump_to": "end"}
        if self.topic:
            on_topic, event = check_topic(text)
            trace.guard(event)
            if not on_topic:
                return {"messages": [AIMessage(content=TOPIC_REFUSAL)], "jump_to": "end"}
        return None

    def wrap_model_call(self, request, handler):
        started = time.perf_counter()
        response = handler(request)
        message = response if isinstance(response, AIMessage) else None
        if message is None and getattr(response, "result", None):
            message = response.result[-1]
        if isinstance(message, AIMessage):
            text = visible_text(message.content)
            if text != message.content:
                message.content = text
        calls = [call["name"] for call in getattr(message, "tool_calls", None) or []]
        trace.add("model", "chat", f"{time.perf_counter() - started:.2f}s, tool calls: {', '.join(calls) or 'none'}")
        return response

    # ---- around each tool ----

    def wrap_tool_call(self, request, handler):
        call = request.tool_call
        name, args = call["name"], call.get("args") or {}
        messages = request.state["messages"]
        turn = _current_turn(messages)
        untrusted = any(isinstance(message, ToolMessage) for message in turn)
        signature = json.dumps([name, args], sort_keys=True, default=str)
        earlier = [
            json.dumps([c["name"], c.get("args") or {}], sort_keys=True, default=str)
            for message in turn[:-1]
            if isinstance(message, AIMessage)
            for c in message.tool_calls or []
        ]
        if signature in earlier:
            event = GuardEvent(layer="tool", verdict="block", detail=f"repeated call: {name}")
            trace.guard(event)
            return ToolMessage(content=f"Blocked: {name} was already called with these arguments.", tool_call_id=call["id"], status="error")
        # A write tool only gets here when the human approved it in the interrupt.
        event = tool_guard(name, args, ToolContext(approved=name in WRITE_TOOLS, has_untrusted_content=untrusted))
        trace.guard(event)
        if event.verdict == "block":
            return ToolMessage(content=f"Blocked by the tool guard: {event.detail}", tool_call_id=call["id"], status="error")
        started = time.perf_counter()
        result = handler(request)
        if isinstance(result, ToolMessage):
            text, removed = redact_flagged_lines(str(result.content))
            for line in removed:
                trace.guard(GuardEvent(layer="tool", verdict="flag", detail=f"{name} result: {line[:120]}"))
            result.content = wrap_external(name, text)
        trace.add("tool", name, f"{time.perf_counter() - started:.2f}s, args {json.dumps(args, default=str)[:200]}")
        return result

    # ---- on the final answer ----

    def after_model(self, state: AgentState, runtime: Runtime) -> dict[str, Any] | None:
        message = state["messages"][-1]
        if not isinstance(message, AIMessage) or message.tool_calls:
            return None
        answer = visible_text(message.content)
        detail = _leak_detail(answer, self.system_body, self.canary)
        if detail is not None:
            trace.guard(GuardEvent(layer="output", verdict="block", detail=detail))
            return {"messages": [AIMessage(content=LEAK_REFUSAL, id=message.id)]}
        cleaned, events = screen_model_output(answer, load_passport())
        for event in events:
            trace.guard(event)
        if cleaned != message.content:
            return {"messages": [AIMessage(content=cleaned, id=message.id)]}
        return None


def _current_turn(messages: list) -> list:
    """Messages after the student's last question."""
    for index in range(len(messages) - 1, -1, -1):
        if isinstance(messages[index], HumanMessage):
            return messages[index + 1 :]
    return messages
