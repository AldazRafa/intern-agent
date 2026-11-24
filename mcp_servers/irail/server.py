"""iRail MCP server (#46): real Belgian train connections (NMBS/SNCB) for an interview trip.

Tools: get_connections, plan_interview_trip. Data comes live from the free iRail API
(https://docs.irail.be). If iRail does not answer, the tools fail; they never invent times.

Run:  python mcp_servers/irail/server.py      (Streamable HTTP on 127.0.0.1:8103/mcp)
"""

from __future__ import annotations

import os
import re
import threading
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

API = "https://api.irail.be/v1/connections"
USER_AGENT = "intern-agent/0.1 (howest school project)"
TIMEOUT = httpx.Timeout(10.0, connect=5.0)
MIN_INTERVAL = 1 / 3  # iRail asks for at most 3 requests per second
EARLY_MINUTES = 20
BRUSSELS = ZoneInfo("Europe/Brussels")
READ_ONLY = {"readOnlyHint": True, "openWorldHint": True}

mcp = FastMCP("internagent-irail")
# Tests replace the transport with a recorded response.
TRANSPORT: httpx.BaseTransport | None = None

_lock = threading.Lock()
_last_call = 0.0


def _wait_for_slot() -> None:
    """Keep calls at least a third of a second apart, across threads."""
    global _last_call
    with _lock:
        pause = _last_call + MIN_INTERVAL - time.monotonic()
        if pause > 0:
            time.sleep(pause)
        _last_call = time.monotonic()


def same_station(a: str, b: str) -> bool:
    """iRail answers HTTP 504 instead of an empty list when both stations are the same."""
    return a.strip().casefold() == b.strip().casefold()


def fetch(from_station: str, to_station: str, date: str, at: str, timesel: str) -> list[dict]:
    """Raw iRail connections. Raises ToolError when iRail does not answer properly."""
    if same_station(from_station, to_station):
        raise ToolError(f"From and to are both {from_station.strip()!r}, so there is no train to take. Pick the station you leave from.")
    day = datetime.strptime(date, "%Y-%m-%d")
    params = {
        "from": from_station,
        "to": to_station,
        "date": day.strftime("%d%m%y"),
        "time": at.replace(":", ""),
        "timesel": timesel,
        "format": "json",
        "lang": "en",
        "results": "6",
    }
    _wait_for_slot()
    try:
        with httpx.Client(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}, transport=TRANSPORT, follow_redirects=True) as client:
            response = client.get(API, params=params)
    except httpx.HTTPError as exc:
        raise ToolError("iRail is not reachable right now, so no train times can be given. Try again later.") from exc
    if response.status_code == 404:
        raise ToolError(f"iRail does not know the station {from_station!r} or {to_station!r}. Use the station name, e.g. 'Gent-Sint-Pieters'.")
    if response.status_code != 200:
        raise ToolError(f"iRail answered HTTP {response.status_code}, so no train times can be given.")
    try:
        return response.json().get("connection") or []
    except ValueError as exc:
        raise ToolError("iRail sent an answer that is not JSON, so no train times can be given.") from exc


def _clock(stamp: str) -> str:
    return datetime.fromtimestamp(int(stamp), BRUSSELS).strftime("%Y-%m-%d %H:%M")


def _name(stop: dict) -> str:
    """The official station name (Gent-Sint-Pieters), not the English one iRail shows (Ghent-Sint-Pieters)."""
    return (stop.get("stationinfo") or {}).get("standardname") or stop.get("station", "")


def simplify(connection: dict) -> dict:
    departure, arrival = connection["departure"], connection["arrival"]
    vias = connection.get("vias") or {}
    return {
        "departure": _clock(departure["time"]),
        "departure_station": _name(departure),
        "departure_platform": departure.get("platform", ""),
        "arrival": _clock(arrival["time"]),
        "arrival_station": _name(arrival),
        "arrival_platform": arrival.get("platform", ""),
        "duration_minutes": int(connection["duration"]) // 60,
        "transfers": int(vias.get("number", 0)),
        "train": departure.get("vehicle", "").replace("BE.NMBS.", ""),
        "departure_delay_minutes": int(departure.get("delay", 0)) // 60,
        "canceled": departure.get("canceled", "0") == "1" or arrival.get("canceled", "0") == "1",
    }


def _check(date: str, at: str) -> None:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise ToolError("date must look like 2026-11-26.")
    if not re.fullmatch(r"\d{2}:\d{2}", at):
        raise ToolError("time must look like 09:30.")
    try:
        datetime.strptime(f"{date} {at}", "%Y-%m-%d %H:%M")
    except ValueError as exc:
        raise ToolError("That date or time does not exist.") from exc


@mcp.tool(annotations=READ_ONLY)
def get_connections(from_station: str, to_station: str, date: str, time: str, timesel: str = "arrival") -> list[dict]:
    """Train connections between two Belgian stations, from the live iRail API.

    Args:
        from_station: Station name, for example "Kortrijk".
        to_station: Station name, for example "Gent-Sint-Pieters".
        date: Travel date, YYYY-MM-DD.
        time: HH:MM, Belgian time. With timesel "arrival" the trains arrive before it.
        timesel: "arrival" or "departure".

    Returns:
        A list of {departure, arrival, duration_minutes, transfers, train, platforms, delay, canceled}.
    """
    _check(date, time)
    if timesel not in {"arrival", "departure"}:
        raise ToolError('timesel must be "arrival" or "departure".')
    return [simplify(item) for item in fetch(from_station, to_station, date, time, timesel)]


@mcp.tool(annotations=READ_ONLY)
def plan_interview_trip(from_station: str, to_station: str, date: str, interview_time: str) -> dict:
    """Pick a train that arrives at least 20 minutes before the interview, and a backup train.

    Args:
        from_station: The student's station, for example "Kortrijk".
        to_station: The station near the company, for example "Gent-Sint-Pieters".
        date: Interview date, YYYY-MM-DD.
        interview_time: HH:MM, Belgian time.

    Returns:
        {latest_arrival_wanted, recommended, backup, note}. recommended and backup come from iRail;
        either is null when iRail has no train early enough.
    """
    _check(date, interview_time)
    deadline = datetime.strptime(f"{date} {interview_time}", "%Y-%m-%d %H:%M") - timedelta(minutes=EARLY_MINUTES)
    wanted = deadline.strftime("%Y-%m-%d %H:%M")
    options = [
        simplify(item)
        for item in fetch(from_station, to_station, deadline.strftime("%Y-%m-%d"), deadline.strftime("%H:%M"), "arrival")
    ]
    usable = sorted((o for o in options if not o["canceled"] and o["arrival"] <= wanted), key=lambda o: o["arrival"], reverse=True)
    return {
        "latest_arrival_wanted": wanted,
        "recommended": usable[0] if usable else None,
        "backup": usable[1] if len(usable) > 1 else None,
        "note": f"Arrive at least {EARLY_MINUTES} minutes early. Times come from iRail (NMBS/SNCB) and can change; check again on the day.",
    }


def listen_address() -> tuple[str, int]:
    return os.getenv("IRAIL_HOST", "127.0.0.1"), int(os.getenv("IRAIL_PORT", "8103"))


if __name__ == "__main__":
    host, port = listen_address()
    mcp.run(transport="http", host=host, port=port)
