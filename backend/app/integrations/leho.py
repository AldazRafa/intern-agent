"""MCP client for the LEHO server. The API reads the public course catalog through it.

Every call passes the tool guard first.
"""

from __future__ import annotations

import asyncio
from typing import Any

from fastmcp import Client
from fastmcp.exceptions import ToolError
from pydantic import BaseModel

from app.config import get_settings
from app.guardrails.tool_guard import ToolContext, tool_guard
from app.models.schemas import GuardEvent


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

