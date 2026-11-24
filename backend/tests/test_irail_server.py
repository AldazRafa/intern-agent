"""iRail MCP server (#46) with a recorded iRail answer. No network."""

import asyncio
import json
import time
from pathlib import Path

import httpx
import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from mcp_servers.irail import server

RECORDED = json.loads((Path(__file__).parent / "fixtures" / "irail_kortrijk_gent.json").read_text())


def transport(status: int = 200, body=RECORDED, seen: list | None = None) -> httpx.MockTransport:
    def handle(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, json=body)

    return httpx.MockTransport(handle)


@pytest.fixture(autouse=True)
def recorded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "TRANSPORT", transport())
    monkeypatch.setattr(server, "MIN_INTERVAL", 0)


def tool(name: str, **args):
    async def go():
        async with Client(server.mcp) as client:
            return (await client.call_tool(name, args)).data

    return asyncio.run(go())


def test_connections_come_from_the_recorded_answer() -> None:
    rows = tool("get_connections", from_station="Kortrijk", to_station="Gent-Sint-Pieters", date="2026-11-26", time="09:00")
    assert len(rows) == 3
    first = rows[0]
    assert first["departure_station"] == "Kortrijk" and first["arrival_station"] == "Gent-Sint-Pieters"
    assert first["duration_minutes"] == 38 and first["train"] == "P7008"
    assert first["departure"].startswith("2026-11-26")


def test_the_request_names_us_and_uses_irail_format(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[httpx.Request] = []
    monkeypatch.setattr(server, "TRANSPORT", transport(seen=seen))
    tool("get_connections", from_station="Kortrijk", to_station="Gent-Sint-Pieters", date="2026-11-26", time="09:00")
    request = seen[0]
    assert request.headers["User-Agent"] == server.USER_AGENT
    assert request.url.params["date"] == "261126" and request.url.params["time"] == "0900"
    assert request.url.params["timesel"] == "arrival"


def test_the_trip_arrives_twenty_minutes_early_with_a_backup() -> None:
    plan = tool("plan_interview_trip", from_station="Kortrijk", to_station="Gent-Sint-Pieters", date="2026-11-26", interview_time="09:30")
    assert plan["latest_arrival_wanted"] == "2026-11-26 09:10"
    assert plan["recommended"]["arrival"] <= "2026-11-26 09:10"
    if plan["backup"]:
        assert plan["backup"]["arrival"] < plan["recommended"]["arrival"]


def test_iRail_down_gives_an_error_and_no_times(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(request):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(server, "TRANSPORT", httpx.MockTransport(broken))
    with pytest.raises(ToolError, match="no train times"):
        tool("get_connections", from_station="Kortrijk", to_station="Gent", date="2026-11-26", time="09:00")
    monkeypatch.setattr(server, "TRANSPORT", transport(status=500, body={}))
    with pytest.raises(ToolError, match="HTTP 500"):
        tool("plan_interview_trip", from_station="Kortrijk", to_station="Gent", date="2026-11-26", interview_time="09:00")


@pytest.mark.parametrize(("date", "at"), [("26-11-2026", "09:00"), ("2026-11-26", "9h"), ("2026-02-30", "09:00")])
def test_bad_dates_and_times_are_refused(date: str, at: str) -> None:
    with pytest.raises(ToolError):
        tool("get_connections", from_station="Kortrijk", to_station="Gent", date=date, time=at)


def test_calls_stay_a_third_of_a_second_apart(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "MIN_INTERVAL", 1 / 3)
    started = time.monotonic()
    for _ in range(3):
        server.fetch("Kortrijk", "Gent", "2026-11-26", "09:00", "arrival")
    assert time.monotonic() - started >= 2 / 3 - 0.01


def test_the_api_plans_a_trip_through_the_mcp_server(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.integrations import irail
    from app.main import app
    from fastapi.testclient import TestClient

    monkeypatch.setattr(irail, "_transport", lambda: server.mcp)
    client = TestClient(app)
    body = {"from_station": "Kortrijk", "to_station": "Gent-Sint-Pieters", "date": "2026-11-26", "interview_time": "09:30"}
    response = client.post("/prepare/trip", json=body).json()
    assert response["via"] == "irail-mcp"
    assert response["plan"]["recommended"]["arrival_station"] == "Gent-Sint-Pieters"
    assert response["guard_events"][0]["verdict"] == "allow"
    monkeypatch.setattr(irail, "_transport", lambda: "http://127.0.0.1:1/mcp")
    down = client.post("/prepare/trip", json=body)
    assert down.status_code == 502 and "irail/server.py" in down.json()["detail"]
    assert client.post("/prepare/trip", json={**body, "date": "26/11/2026"}).status_code == 422


def test_the_same_station_twice_is_refused_before_calling_irail(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[httpx.Request] = []
    monkeypatch.setattr(server, "TRANSPORT", transport(seen=seen))
    with pytest.raises(ToolError, match="no train to take"):
        tool("plan_interview_trip", from_station="Kortrijk", to_station=" kortrijk", date="2026-11-26", interview_time="10:00")
    assert seen == []
