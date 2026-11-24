"""MCP client for the LEHO server. The API reads courses and grades through it.

Every call passes the tool guard first. Teacher feedback is untrusted: each
comment goes through the input guard, and a comment that reads like an
instruction is removed before it reaches the browser.
"""

from __future__ import annotations

import asyncio
import re
from typing import Any

from fastmcp import Client
from fastmcp.exceptions import ToolError
from pydantic import BaseModel

from app.config import get_settings
from app.guardrails.input_guard import check_input
from app.guardrails.tool_guard import ToolContext, tool_guard
from app.models.schemas import GuardEvent

_FENCE = re.compile(r"^<untrusted[^>]*>(.*)</untrusted>$", re.DOTALL)


class LehoUnavailable(Exception):
    """The MCP server did not answer."""


class LehoNotFound(Exception):
    """The server answered that the id does not exist."""


class LehoBlocked(Exception):
    """The tool guard refused the call."""

    def __init__(self, event: GuardEvent) -> None:
        super().__init__(event.detail)
        self.event = event


class Course(BaseModel):
    id: str
    code: str
    name: str
    year: str
    semester: str
    ects: int
    content: str
    source_url: str


class Outcome(BaseModel):
    id: str
    course_id: str
    code: str
    description: str


class Feedback(BaseModel):
    """One teacher comment. ``removed`` means the input guard took the text out."""

    author: str
    text: str
    removed: bool = False


class Grade(BaseModel):
    assignment_id: str
    course_id: str
    score: float
    grade: str
    feedback: list[Feedback]


def _transport() -> Any:
    """Where the server is. Tests replace this with the in-memory server."""
    return get_settings().leho_mcp_url


def call_tool(name: str, args: dict[str, Any]) -> tuple[list[dict], GuardEvent]:
    """Run one read-only LEHO tool. Returns its rows and the tool-guard verdict."""
    event = tool_guard(name, args, ToolContext())
    if event.verdict == "block":
        raise LehoBlocked(event)
    return asyncio.run(_call(name, args)), event


async def _call(name: str, args: dict[str, Any]) -> list[dict]:
    try:
        async with Client(_transport()) as client:
            result = await client.call_tool(name, args)
    except ToolError as exc:
        raise LehoNotFound(str(exc)) from exc
    except Exception as exc:  # the client raises RuntimeError and transport errors when the server is down
        raise LehoUnavailable(str(exc)) from exc
    return result.structured_content["result"]


def list_courses(year: str | None) -> tuple[list[Course], list[GuardEvent]]:
    args = {"term": year} if year else {}
    rows, event = call_tool("list_courses", args)
    return [Course.model_validate(row) for row in rows], [event]


def course_outcomes(course_id: str) -> tuple[list[Outcome], list[GuardEvent]]:
    rows, event = call_tool("get_course_outcomes", {"course_id": course_id})
    return [Outcome.model_validate(row) for row in rows], [event]


def my_grades() -> tuple[list[Grade], list[GuardEvent]]:
    rows, event = call_tool("get_my_grades", {})
    events = [event]
    grades = []
    for row in rows:
        feedback = []
        raw = [(item["criterion"], item["comments"]) for item in row["rubric_assessment"]]
        raw += [(item["author"], item["comment"]) for item in row["submission_comments"]]
        for author, wrapped in raw:
            text = _unfence(wrapped)
            allowed, verdict = check_input(text, source=f"leho:{row['assignment_id']}")
            if not allowed:
                events.append(verdict)
            feedback.append(Feedback(author=author, text=text if allowed else "", removed=not allowed))
        grades.append(
            Grade(
                assignment_id=row["assignment_id"],
                course_id=row["course_id"],
                score=row["score"],
                grade=row["grade"],
                feedback=feedback,
            )
        )
    return grades, events


def _unfence(text: str) -> str:
    """Drop the server's <untrusted> fence. The text inside stays plain, untrusted text."""
    match = _FENCE.match(text.strip())
    return match.group(1).strip() if match else text
