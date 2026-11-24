"""Matching Agent as an Agent2Agent (A2A) service (#45).

The coach hands the whole matching task to this agent: it sends a skill passport, this agent
ranks the internships and sends the top matches back as a task artifact. The ranking is the
same code as the internships MCP tool ``match_internships`` (weighted score, no model call).

A2A, the small part we need, written with FastAPI (no a2a-sdk, see docs/decisions.md):
- ``GET /.well-known/agent-card.json`` (and the older ``/.well-known/agent.json``): the Agent Card.
- ``POST /`` JSON-RPC 2.0: ``message/send`` runs a task, ``tasks/get`` reads it back.
- Task states: submitted -> working -> completed, or failed on bad input.

Run:  python a2a_servers/matching/server.py      (HTTP on 127.0.0.1:8104)
"""

from __future__ import annotations

import os
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.concurrency import run_in_threadpool  # noqa: E402
from fastmcp.exceptions import ToolError  # noqa: E402

from app.models.schemas import SkillPassport  # noqa: E402
from mcp_servers.internships import server as internships  # noqa: E402

PROTOCOL_VERSION = "0.3.0"
SKILL_ID = "rank_internships"
app = FastAPI(title="internagent-matching-a2a")
# ponytail: tasks live in memory and are lost on restart; one demo coach does not need more.
TASKS: dict[str, dict] = {}


def agent_card(url: str) -> dict:
    return {
        "protocolVersion": PROTOCOL_VERSION,
        "name": "InternAgent Matching Agent",
        "description": "Ranks Belgian internship and junior postings for one student's skill passport.",
        "url": url,
        "preferredTransport": "JSONRPC",
        "version": "0.1.0",
        "capabilities": {"streaming": False, "pushNotifications": False, "stateTransitionHistory": False},
        "defaultInputModes": ["application/json"],
        "defaultOutputModes": ["application/json"],
        "skills": [
            {
                "id": SKILL_ID,
                "name": "Rank internships for a passport",
                "description": (
                    "Send a data part {passport, k}. Returns the top k postings with the weighted "
                    "score, the breakdown, and the requirements the passport covers and misses."
                ),
                "tags": ["matching", "internships", "skills"],
                "examples": ['{"passport": {"student_id": "lotte", "skills": []}, "k": 5}'],
                "inputModes": ["application/json"],
                "outputModes": ["application/json"],
            }
        ],
    }


@app.get("/.well-known/agent-card.json")
@app.get("/.well-known/agent.json")
def card(request: Request) -> dict:
    return agent_card(str(request.base_url))


@app.post("/")
async def rpc(request: Request) -> dict:
    try:
        body = await request.json()
    except ValueError:
        return _error(None, -32700, "Parse error")
    if not isinstance(body, dict) or body.get("jsonrpc") != "2.0" or not isinstance(body.get("method"), str):
        return _error(body.get("id") if isinstance(body, dict) else None, -32600, "Invalid Request")
    rid, method, params = body.get("id"), body["method"], body.get("params")
    if not isinstance(params, dict):
        return _error(rid, -32602, "params must be an object")
    if method == "message/send":
        return {"jsonrpc": "2.0", "id": rid, "result": await run_in_threadpool(send, params)}
    if method == "tasks/get":
        task = TASKS.get(str(params.get("id")))
        if task is None:
            return _error(rid, -32001, "Task not found")
        return {"jsonrpc": "2.0", "id": rid, "result": task}
    return _error(rid, -32601, f"Method not found: {method}")


def send(params: dict) -> dict:
    """Run one matching task. Bad input ends the task as failed, with the reason."""
    message = params.get("message") if isinstance(params.get("message"), dict) else {}
    task_id = uuid.uuid4().hex
    task = {
        "kind": "task",
        "id": task_id,
        "contextId": message.get("contextId") or uuid.uuid4().hex,
        "status": _status("submitted"),
        "artifacts": [],
    }
    TASKS[task_id] = task
    task["status"] = _status("working")
    try:
        data = next(part["data"] for part in message.get("parts", []) if part.get("kind") == "data")
        passport = SkillPassport.model_validate(data["passport"])
        rows = internships.match_rows(passport, int(data.get("k", 5)))
    except (StopIteration, KeyError, TypeError, AttributeError, ValueError, ToolError) as exc:
        task["status"] = _status("failed", f"Bad input: {_reason(exc)}")
        return task
    task["artifacts"] = [
        {"artifactId": uuid.uuid4().hex, "name": "matches", "parts": [{"kind": "data", "data": {"matches": rows}}]}
    ]
    task["status"] = _status("completed", f"{len(rows)} matches")
    return task


def _reason(exc: Exception) -> str:
    if isinstance(exc, StopIteration):
        return "the message needs a data part with {passport, k}."
    if isinstance(exc, KeyError):
        return f"missing field {exc}."
    return str(exc).splitlines()[0]


def _status(state: str, text: str | None = None) -> dict:
    status = {"state": state, "timestamp": datetime.now(UTC).isoformat()}
    if text:
        status["message"] = {
            "kind": "message",
            "role": "agent",
            "messageId": uuid.uuid4().hex,
            "parts": [{"kind": "text", "text": text}],
        }
    return status


def _error(rid, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.getenv("MATCHING_A2A_HOST", "127.0.0.1"), port=int(os.getenv("MATCHING_A2A_PORT", "8104")))
