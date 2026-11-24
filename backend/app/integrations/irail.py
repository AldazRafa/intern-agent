"""Plan a train trip to an interview through the iRail MCP server (#46). Tool guard first."""

from __future__ import annotations

import asyncio

from fastmcp import Client
from fastmcp.exceptions import ToolError

from app.config import get_settings
from app.guardrails.tool_guard import ToolContext, tool_guard
from app.models.schemas import GuardEvent


class TripUnavailable(Exception):
    """The iRail server or iRail itself did not give an answer."""


def _transport():
    """Where the server is. Tests replace this with the in-memory server."""
    return get_settings().irail_mcp_url


def plan_trip(from_station: str, to_station: str, date: str, interview_time: str) -> tuple[dict, list[GuardEvent]]:
    args = {"from_station": from_station, "to_station": to_station, "date": date, "interview_time": interview_time}
    event = tool_guard("plan_interview_trip", args, ToolContext())
    if event.verdict == "block":
        raise TripUnavailable(f"Blocked by the tool guard: {event.detail}")

    async def call() -> dict:
        async with Client(_transport()) as client:
            return (await client.call_tool("plan_interview_trip", args)).data

    try:
        return asyncio.run(call()), [event]
    except ToolError as exc:
        raise TripUnavailable(str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - the server is down or unreachable
        raise TripUnavailable("The iRail MCP server is not running. Start it with: python mcp_servers/irail/server.py") from exc
