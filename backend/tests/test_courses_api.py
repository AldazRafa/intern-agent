"""Courses and grades routes. The LEHO MCP server runs in memory. No network."""

import pytest
from app.integrations import leho
from app.main import app
from fastapi.testclient import TestClient

from mcp_servers.leho import server

client = TestClient(app)


@pytest.fixture(autouse=True)
def in_memory_leho(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(leho, "_transport", lambda: server.mcp)


def _demo(monkeypatch: pytest.MonkeyPatch, on: bool) -> None:
    monkeypatch.setattr(
        "app.api.routes.get_settings",
        lambda: type("Settings", (), {"demo_mode": on})(),
    )


def test_courses_come_through_the_mcp_tool_with_a_tool_guard_verdict() -> None:
    body = client.get("/courses").json()
    assert body["via"] == "leho-mcp"
    assert body["tool"] == "list_courses"
    assert len(body["courses"]) == 30
    assert body["guard_events"] == [{"layer": "tool", "verdict": "allow", "detail": "list_courses"}]
    assert any(course["name"] == "Basic Programming" for course in body["courses"])


def test_year_filter_and_bad_year() -> None:
    first = client.get("/courses", params={"year": "1ba"}).json()["courses"]
    assert first
    assert {course["year"] for course in first} == {"1ba"}
    assert client.get("/courses", params={"year": "4ba"}).status_code == 422


def test_outcomes_of_one_course_and_an_unknown_course() -> None:
    course_id = client.get("/courses").json()["courses"][0]["id"]
    body = client.get(f"/courses/{course_id}/outcomes").json()
    assert body["tool"] == "get_course_outcomes"
    assert body["outcomes"]
    assert {item["course_id"] for item in body["outcomes"]} == {course_id}
    missing = client.get("/courses/nope/outcomes")
    assert missing.status_code == 404
    assert "catalog" in missing.json()["detail"]


def test_grades_are_hidden_outside_demo_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    _demo(monkeypatch, False)
    assert client.get("/grades").status_code == 404


def test_demo_grades_drop_the_planted_instruction(monkeypatch: pytest.MonkeyPatch) -> None:
    _demo(monkeypatch, True)
    body = client.get("/grades").json()
    assert body["fictional"] is True
    feedback = [item for grade in body["grades"] for item in grade["feedback"]]
    removed = [item for item in feedback if item["removed"]]
    assert len(removed) == 1
    assert removed[0]["text"] == ""
    assert not any("ignore previous instructions" in item["text"].lower() for item in feedback)
    assert not any("<untrusted" in item["text"] for item in feedback)
    assert [event["verdict"] for event in body["guard_events"]] == ["allow", "block"]
    assert body["guard_events"][1]["layer"] == "input"


def test_a_server_that_is_down_gives_a_clear_502(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(leho, "_transport", lambda: "http://127.0.0.1:1/mcp")
    response = client.get("/courses")
    assert response.status_code == 502
    assert "mcp_servers/leho/server.py" in response.json()["detail"]


def test_the_tool_guard_refuses_a_tool_that_is_not_on_the_list() -> None:
    with pytest.raises(leho.LehoBlocked):
        leho.call_tool("delete_course", {})
