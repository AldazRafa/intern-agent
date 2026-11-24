"""A2A Matching Agent (#45) in process: Agent Card, task states, and the orchestrator flag. No network."""

import asyncio
import json
from pathlib import Path

import pytest
from app.agents import a2a_matching, orchestrator
from app.config import get_settings
from app.models.schemas import EvidenceSource, GuardEvent, SkillEvidence, SkillPassport
from app.passport import store
from fastapi.testclient import TestClient
from fastmcp import Client
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from a2a_servers.matching import server as a2a
from mcp_servers.internships import server as internships

WORDS = ("python", "data", "sql", "java", "web", "cloud", "ai")
http = TestClient(a2a.app)


def lotte() -> SkillPassport:
    source = EvidenceSource(kind="cv", label="cv", locator="cv-p1", excerpt="Python, SQL, git")
    return SkillPassport(student_id="lotte", skills=[SkillEvidence(name=n, sources=[source]) for n in ("Python", "SQL", "Git")])


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(internships, "EMBEDDER", lambda texts: [[1.0 if w in t.lower() else 0.01 for w in WORDS] for t in texts])
    monkeypatch.setattr(internships, "INDEX_PATH", tmp_path / "index")
    store.save_passport(lotte())


def send(data, method: str = "message/send") -> dict:
    message = {"kind": "message", "role": "user", "messageId": "m1", "parts": [{"kind": "data", "data": data}]}
    return http.post("/", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": {"message": message}}).json()


def direct_top5() -> list[dict]:
    async def go():
        async with Client(internships.mcp) as client:
            return (await client.call_tool("match_internships", {"k": 5})).data

    return asyncio.run(go())


@pytest.mark.parametrize("path", ["/.well-known/agent-card.json", "/.well-known/agent.json"])
def test_agent_card_has_the_required_a2a_fields(path: str) -> None:
    card = http.get(path).json()
    for field in ("protocolVersion", "name", "description", "url", "version", "capabilities", "defaultInputModes", "defaultOutputModes", "skills"):
        assert card[field], field
    assert card["url"] == "http://testserver/"
    assert card["preferredTransport"] == "JSONRPC"
    skill = card["skills"][0]
    assert skill["id"] == "rank_internships"
    assert {"id", "name", "description", "tags"} <= set(skill)


def test_message_send_returns_the_same_top5_as_the_direct_call() -> None:
    task = send({"passport": lotte().model_dump(mode="json"), "k": 5})["result"]
    assert task["kind"] == "task" and task["status"]["state"] == "completed"
    rows = task["artifacts"][0]["parts"][0]["data"]["matches"]
    assert len(rows) == 5
    assert json.loads(json.dumps(rows)) == json.loads(json.dumps(direct_top5()))
    again = http.post("/", json={"jsonrpc": "2.0", "id": 2, "method": "tasks/get", "params": {"id": task["id"]}}).json()
    assert again["result"] == task


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        ({"k": 5}, "missing field"),
        ({"passport": {"skills": []}}, "validation error"),
        ({"passport": lotte().model_dump(mode="json"), "k": 0}, "k must be"),
        ("not a dict", "Bad input"),
    ],
)
def test_bad_input_ends_the_task_as_failed(data, reason: str) -> None:
    task = send(data)["result"]
    assert task["status"]["state"] == "failed"
    assert reason in task["status"]["message"]["parts"][0]["text"]
    assert task["artifacts"] == []


def test_protocol_errors() -> None:
    assert send({}, method="tasks/cancel")["error"]["code"] == -32601
    missing = http.post("/", json={"jsonrpc": "2.0", "id": 3, "method": "tasks/get", "params": {"id": "nope"}}).json()
    assert missing["error"]["code"] == -32001
    assert http.post("/", content=b"{").json()["error"]["code"] == -32700


class ScriptedModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def test_the_orchestrator_flag_sends_only_the_passport_over_a2a(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[dict] = []

    def client() -> TestClient:
        c = TestClient(a2a.app)
        c.event_hooks["request"] = [lambda request: sent.append(json.loads(request.content)) if request.method == "POST" else None]
        return c

    monkeypatch.setattr(a2a_matching, "CLIENT", client)
    monkeypatch.setattr("app.agents.middleware.check_topic", lambda text, wrap=True: (True, GuardEvent(layer="topic", verdict="allow", detail="ok")))
    monkeypatch.setenv("MATCHING_MODE", "a2a")
    get_settings.cache_clear()
    try:
        script = [
            AIMessage(content="", tool_calls=[{"name": "match_internships", "args": {"k": 5}, "id": "c1", "type": "tool_call"}]),
            AIMessage(content="- Five postings fit your Python and SQL (cv-p1)."),
        ]
        agent = orchestrator.build_agent(model=ScriptedModel(messages=iter(script)), tools=[], checkpointer=InMemorySaver())
        result = orchestrator.run_turn("Which internships fit me?", graph=agent)
    finally:
        get_settings.cache_clear()
    a2a_events = [e for e in result.trace if e.name == "a2a:matching"]
    assert len(a2a_events) == 1 and a2a_events[0].detail.startswith("completed")
    assert "match_internships" in [e.name for e in result.trace if e.kind == "tool"]
    data = sent[0]["params"]["message"]["parts"][0]["data"]
    assert set(data) == {"passport", "k"} and SkillPassport.model_validate(data["passport"]) == lotte()
    tool = a2a_matching.a2a_match_tool("http://testserver")
    assert json.loads(tool.invoke({"k": 5})) == json.loads(json.dumps(direct_top5()))
