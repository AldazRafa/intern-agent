"""The coach's side of A2A (#45): ``match_internships`` handed to the Matching Agent on 8104.

Used when ``MATCHING_MODE=a2a``. The tool keeps the name and arguments of the MCP tool, so the
prompt, the tool guard and the allowlist do not change. Only the saved passport leaves the coach
(never the raw CV text), and every A2A call adds one trace event for the dashboard.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable

import httpx
from langchain_core.tools import StructuredTool

from app.agents import trace
from app.passport.store import load_passport

# Tests swap this for a client on the in-process A2A app.
CLIENT: Callable[[], httpx.Client] = lambda: httpx.Client(timeout=60.0)  # noqa: E731


def a2a_match_tool(base_url: str) -> StructuredTool:
    def match_internships(k: int = 5, student_id: str | None = None) -> str:
        """Rank postings for the current student with the weighted score (no model call).

        Args:
            k: How many matches, 1 to 50.
            student_id: Optional. Without it, the passport of the most recent CV upload is used.
        """
        passport = load_passport(student_id)
        if passport is None:
            return "Error: No passport yet. The student has to upload a CV on the Profile step first."
        message = {
            "kind": "message",
            "role": "user",
            "messageId": uuid.uuid4().hex,
            "parts": [{"kind": "data", "data": {"passport": passport.model_dump(mode="json"), "k": k}}],
        }
        body = {"jsonrpc": "2.0", "id": uuid.uuid4().hex, "method": "message/send", "params": {"message": message}}
        try:
            with CLIENT() as http:
                card = http.get(base_url.rstrip("/") + "/.well-known/agent-card.json").raise_for_status().json()
                reply = http.post(card["url"], json=body).raise_for_status().json()
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            trace.add("tool", "a2a:matching", f"unreachable: {type(exc).__name__}")
            return "Error: the Matching Agent is not reachable."
        if "error" in reply:
            trace.add("tool", "a2a:matching", f"error {reply['error'].get('code')}: {reply['error'].get('message')}")
            return f"Error: {reply['error'].get('message')}"
        task = reply["result"]
        state = task["status"]["state"]
        note = " ".join(part.get("text", "") for part in task["status"].get("message", {}).get("parts", []))
        trace.add("tool", "a2a:matching", f"{state} task {task['id'][:8]} ({card.get('name')}): {note}")
        if state != "completed":
            return f"Error: {note or state}"
        return json.dumps(task["artifacts"][0]["parts"][0]["data"]["matches"], ensure_ascii=False, default=str)

    return StructuredTool.from_function(match_internships, parse_docstring=True)


def use_a2a_matching(tools: list, base_url: str) -> list:
    """Swap the direct ``match_internships`` for the A2A one."""
    return [t for t in tools if t.name != "match_internships"] + [a2a_match_tool(base_url)]
