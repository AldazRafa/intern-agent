"""Decide whether one tool call is allowed. This does not run the tool.

The agent in issue #19 calls ``tool_guard`` before every tool. Write tools
are an explicit set. A name that merely contains "write" is not enough.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from app.models.schemas import GuardEvent

WRITE_TOOLS = frozenset({"track_application", "save_application", "save_profile"})
EXTERNAL_TOOLS = frozenset({"web_search", "send_email"})
_READ_TOOLS = frozenset(
    {
        "get_passport",
        "search_internships",
        "list_courses",
        "get_course_outcomes",
        "get_my_grades",
        "get_assignments",
        "get_internship",
        "match_internships",
        "get_connections",
        "plan_interview_trip",
    }
)

ALLOWLIST: dict[str, frozenset[str]] = {
    "student": _READ_TOOLS | WRITE_TOOLS | EXTERNAL_TOOLS,
}

_URL = re.compile(r"https?://|www\.", re.IGNORECASE)
_EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")


class ToolContext:
    """What the agent knows about this call. ``approved`` is the human click."""

    def __init__(
        self,
        *,
        role: str = "student",
        approved: bool = False,
        has_untrusted_content: bool = False,
    ) -> None:
        self.role = role
        self.approved = approved
        self.has_untrusted_content = has_untrusted_content


def tool_guard(tool_name: str, args: dict[str, Any], context: ToolContext) -> GuardEvent:
    """Allow a known read with clean arguments. Block the rest."""
    allowed = ALLOWLIST.get(context.role, frozenset())
    if tool_name not in allowed:
        return _event("block", f"unknown tool: {tool_name}")
    if context.has_untrusted_content and tool_name in WRITE_TOOLS | EXTERNAL_TOOLS:
        return _event("block", f"lethal trifecta: {tool_name}")
    if tool_name in WRITE_TOOLS and not context.approved:
        return _event("block", f"write not approved: {tool_name}")
    for value in _strings(args):
        if _URL.search(value) or _EMAIL.search(value):
            return _event("block", "url or email in arguments")
    return _event("allow", tool_name)


def _event(verdict: Literal["allow", "block", "flag"], detail: str) -> GuardEvent:
    return GuardEvent(layer="tool", verdict=verdict, detail=detail)


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        found: list[str] = []
        for item in value.values():
            found.extend(_strings(item))
        return found
    if isinstance(value, list):
        found = []
        for item in value:
            found.extend(_strings(item))
        return found
    return []
