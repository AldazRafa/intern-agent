"""Internships MCP server (#9) through an in-memory FastMCP client. Fake embedder, no network."""

import asyncio
import json
from pathlib import Path

import pytest
from app.models.schemas import EvidenceSource, SkillEvidence, SkillPassport
from app.passport import store
from fastmcp import Client
from fastmcp.exceptions import ToolError

from mcp_servers.internships import server

WORDS = ("python", "data", "sql", "java", "web", "cloud", "ai")


def fake_embed(texts: list[str]) -> list[list[float]]:
    return [[1.0 if word in text.lower() else 0.01 for word in WORDS] for text in texts]


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(server, "EMBEDDER", fake_embed)
    monkeypatch.setattr(server, "INDEX_PATH", tmp_path / "index")


def call(fn):
    async def go():
        async with Client(server.mcp) as client:
            return await fn(client)

    return asyncio.run(go())


def tool(name: str, **args):
    return call(lambda client: client.call_tool(name, args)).data


def test_three_tools_two_resources_and_a_prompt() -> None:
    tools = call(lambda c: c.list_tools())
    assert {t.name for t in tools} == {"search_internships", "get_internship", "match_internships"}
    assert all(t.annotations.read_only_hint for t in tools)
    templates = call(lambda c: c.list_resource_templates())
    resources = call(lambda c: c.list_resources())
    assert "internships://{internship_id}" in {t.uri_template for t in templates}
    assert "internships://domains" in {str(r.uri) for r in resources}
    assert {p.name for p in call(lambda c: c.list_prompts())} == {"explain_match"}


def test_search_filters_and_ranks() -> None:
    rows = tool("search_internships", query="python data", level="internship", k=5)
    assert 0 < len(rows) <= 5
    assert all(row["type"] == "internship" for row in rows)
    assert rows == sorted(rows, key=lambda row: -row["score"])


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ({"query": ""}, "query is empty"),
        ({"query": "python", "level": "senior"}, "level must be"),
        ({"query": "python", "k": 0}, "k must be"),
        ({"query": "python", "domain": "astrology"}, "Unknown domain"),
    ],
)
def test_bad_input_gets_a_helpful_error(args: dict, message: str) -> None:
    with pytest.raises(ToolError, match=message):
        tool("search_internships", **args)


def test_get_internship_marks_the_description_untrusted_and_a_bad_id_errors() -> None:
    first = server.POSTINGS[0].id
    row = tool("get_internship", internship_id=first)
    assert row["description"].startswith('<untrusted source="job_posting">')
    with pytest.raises(ToolError, match="Unknown internship_id"):
        tool("get_internship", internship_id="nope")


def test_match_needs_a_passport_then_ranks_for_the_latest_upload() -> None:
    with pytest.raises(ToolError, match="upload a CV"):
        tool("match_internships", k=3)
    source = EvidenceSource(kind="cv", label="cv", locator="cv-p1", excerpt="Python, SQL")
    store.save_passport(SkillPassport(student_id="lotte", skills=[SkillEvidence(name=n, sources=[source]) for n in ("Python", "SQL")]))
    rows = tool("match_internships", k=3)
    assert len(rows) == 3
    assert rows[0]["percent"] >= rows[-1]["percent"]
    for row in rows:
        assert set(row["covered"]) <= {"Python", "SQL", "python", "sql"} or all(c.lower() in {"python", "sql", "postgresql"} for c in row["covered"])


def test_resources_and_prompt() -> None:
    first = server.POSTINGS[0].id
    text = call(lambda c: c.read_resource(f"internships://{first}"))[0].text
    assert "<untrusted" in text
    domains = json.loads(call(lambda c: c.read_resource("internships://domains"))[0].text)
    assert sum(domains.values()) == len(server.RAW)
    prompt = call(lambda c: c.get_prompt("explain_match", {"internship_id": first}))
    assert first in prompt.messages[0].content.text


def test_the_passport_store_keeps_the_latest_upload(tmp_path: Path) -> None:
    folder = tmp_path / "p"
    store.save_passport(SkillPassport(student_id="a/../b"), folder)
    assert store.load_passport(folder=folder).student_id == "a/../b"
    assert all(path.parent == folder for path in folder.iterdir())
