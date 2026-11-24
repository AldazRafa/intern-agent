"""Mocked Ollama client, plus an optional live check."""

from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Literal

import httpx
import pytest
from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.llm import client
from app.llm.client import (
    EMBED_BATCH_SIZE,
    Completion,
    LLMUnavailableError,
    StructuredOutputError,
    ToolCall,
    complete,
    complete_structured,
    embed,
)
from app.models.schemas import EvidenceSource, SkillEvidence, SkillPassport


def _settings() -> Settings:
    return Settings(_env_file=None)


def _response(url: str, payload: dict, status: int = 200) -> httpx.Response:
    return httpx.Response(
        status,
        json=payload,
        request=httpx.Request("POST", url),
    )


def _patch_post(monkeypatch: pytest.MonkeyPatch, post) -> None:
    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *args) -> bool:
            return False

        def post(self, url: str, json: dict) -> httpx.Response:
            return post(url, json)

    monkeypatch.setattr(client.httpx, "Client", FakeClient)


def test_complete_returns_text(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict = {}

    def post(url: str, json: dict) -> httpx.Response:
        seen["url"] = url
        seen["json"] = json
        return _response(url, {"message": {"role": "assistant", "content": "hi"}})

    _patch_post(monkeypatch, post)
    result = complete("Say hi", system="Be brief.", settings=_settings())

    assert result == Completion(content="hi", tool_calls=[])
    assert seen["url"] == "http://localhost:11434/api/chat"
    assert seen["json"]["model"] == "qwen3:8b"
    assert seen["json"]["stream"] is False
    assert seen["json"]["think"] is False
    assert seen["json"]["messages"][0] == {"role": "system", "content": "Be brief."}
    assert seen["json"]["messages"][1] == {"role": "user", "content": "Say hi"}


def test_complete_keeps_tool_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    def post(url: str, json: dict) -> httpx.Response:
        return _response(
            url,
            {
                "message": {
                    "content": "",
                    "tool_calls": [
                        {
                            "function": {
                                "name": "search_internships",
                                "arguments": '{"city": "Gent"}',
                            }
                        }
                    ],
                }
            },
        )

    _patch_post(monkeypatch, post)
    result = complete("Find internships in Gent", settings=_settings())

    assert result.content == ""
    assert result.tool_calls == [
        ToolCall(name="search_internships", arguments={"city": "Gent"})
    ]


@pytest.mark.parametrize(
    "exc",
    [httpx.ConnectError("refused"), httpx.ReadTimeout("slow")],
)
def test_unreachable_server_raises(
    monkeypatch: pytest.MonkeyPatch, exc: Exception
) -> None:
    def post(url: str, json: dict) -> httpx.Response:
        raise exc

    _patch_post(monkeypatch, post)
    with pytest.raises(LLMUnavailableError, match="ollama serve"):
        complete("Say hi", settings=_settings())


def test_http_error_is_not_reported_as_a_down_server(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def post(url: str, json: dict) -> httpx.Response:
        return _response(url, {"error": "model missing"}, status=404)

    _patch_post(monkeypatch, post)
    with pytest.raises(RuntimeError, match="HTTP 404"):
        complete("Say hi", settings=_settings())


def test_complete_structured_validates_a_passport(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    passport = {
        "student_id": "s1",
        "skills": [
            {
                "name": "Python",
                "level": "beginner",
                "sources": [{"kind": "cv", "label": "CV", "locator": "cv.pdf"}],
            }
        ],
        "summary": None,
    }
    seen: dict = {}

    def post(url: str, json: dict) -> httpx.Response:
        seen["json"] = json
        return _response(url, {"message": {"content": SkillPassport(**passport).model_dump_json()}})

    _patch_post(monkeypatch, post)
    result = complete_structured("Build a passport", SkillPassport, settings=_settings())

    assert result == SkillPassport(
        student_id="s1",
        skills=[
            SkillEvidence(
                name="Python",
                level="beginner",
                sources=[EvidenceSource(kind="cv", label="CV", locator="cv.pdf")],
            )
        ],
    )
    assert seen["json"]["format"] == SkillPassport.model_json_schema()
    assert seen["json"]["think"] is False
    assert seen["json"]["options"]["temperature"] == 0


def test_complete_structured_retries_once(monkeypatch: pytest.MonkeyPatch) -> None:
    class Person(BaseModel):
        name: str

    payloads: list[dict] = []
    replies = iter(['{"name": ', '{"name": "Ada"}'])

    def post(url: str, json: dict) -> httpx.Response:
        payloads.append(copy.deepcopy(json))
        return _response(url, {"message": {"content": next(replies)}})

    _patch_post(monkeypatch, post)
    result = complete_structured("Name a person", Person, settings=_settings())

    assert result.name == "Ada"
    assert len(payloads) == 2
    assert payloads[0]["messages"] == [{"role": "user", "content": "Name a person"}]
    retry = payloads[1]["messages"][-1]["content"]
    assert "did not match the schema" in retry
    assert payloads[1]["messages"][-2]["content"] == '{"name": '


def test_complete_structured_stops_after_one_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Person(BaseModel):
        name: str

    calls = {"n": 0}

    def post(url: str, json: dict) -> httpx.Response:
        calls["n"] += 1
        return _response(url, {"message": {"content": "nope"}})

    _patch_post(monkeypatch, post)
    with pytest.raises(StructuredOutputError, match="after one retry"):
        complete_structured("Name a person", Person, settings=_settings())
    assert calls["n"] == 2


def test_embed_batches_33_texts(monkeypatch: pytest.MonkeyPatch) -> None:
    assert EMBED_BATCH_SIZE == 32
    batches: list[list[str]] = []

    def post(url: str, json: dict) -> httpx.Response:
        assert url.endswith("/api/embed")
        assert json["model"] == "nomic-embed-text"
        batches.append(list(json["input"]))
        vectors = [[float(len(text)), 1.0] for text in json["input"]]
        return _response(url, {"embeddings": vectors})

    _patch_post(monkeypatch, post)
    texts = [f"t{i}" for i in range(33)]
    vectors = embed(texts, settings=_settings())

    assert [len(batch) for batch in batches] == [32, 1]
    assert len(vectors) == 33
    assert {len(vector) for vector in vectors} == {2}


def test_embed_rejects_unequal_lengths(monkeypatch: pytest.MonkeyPatch) -> None:
    def post(url: str, json: dict) -> httpx.Response:
        return _response(url, {"embeddings": [[0.1, 0.2], [0.1]]})

    _patch_post(monkeypatch, post)
    with pytest.raises(ValueError, match="different lengths"):
        embed(["a", "b"], settings=_settings())


def test_embed_empty_input_does_not_call_ollama(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def post(url: str, json: dict) -> httpx.Response:
        raise AssertionError("empty input must not call Ollama")

    _patch_post(monkeypatch, post)
    assert embed([], settings=_settings()) == []


def test_chat_model_uses_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict = {}

    class FakeChatOllama:
        def __init__(self, **kwargs) -> None:
            captured.update(kwargs)

    monkeypatch.setattr(client, "ChatOllama", FakeChatOllama)
    monkeypatch.setattr(client, "_chat_ollama_supports_reasoning", lambda: False)
    model = client.chat_model(_settings())

    assert isinstance(model, FakeChatOllama)
    assert captured == {
        "model": "qwen3:8b",
        "base_url": "http://localhost:11434",
        "temperature": 0,
    }


def test_chat_model_disables_reasoning_when_supported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict = {}

    class FakeChatOllama:
        def __init__(self, **kwargs) -> None:
            captured.update(kwargs)

    monkeypatch.setattr(client, "ChatOllama", FakeChatOllama)
    monkeypatch.setattr(client, "_chat_ollama_supports_reasoning", lambda: True)
    client.chat_model(_settings())

    assert captured["reasoning"] is False


def test_only_the_llm_package_imports_model_clients() -> None:
    app_root = Path(__file__).resolve().parents[1] / "app"
    pattern = re.compile(
        r"^\s*(?:import|from)\s+(httpx|ollama|langchain_ollama)\b",
        re.MULTILINE,
    )
    # The GitHub evidence client (#7) uses httpx for api.github.com only, never for a model.
    github = app_root / "integrations" / "github_evidence.py"
    source = github.read_text(encoding="utf-8").casefold()
    assert "ollama" not in source and "11434" not in source
    offenders: list[str] = []
    for path in app_root.rglob("*.py"):
        # a2a_matching.py talks to our own A2A Matching Agent (#45), github_evidence.py to the public GitHub API (#7), not to a model.
        if "llm" in path.parts or path.name == "a2a_matching.py" or path == github:
            continue
        match = pattern.search(path.read_text(encoding="utf-8"))
        if match:
            offenders.append(f"{path.name}: {match.group(0).strip()}")
    assert offenders == []


def test_client_does_not_mention_the_leho_token() -> None:
    source = Path(client.__file__).read_text(encoding="utf-8")
    assert "leho_token" not in source
    assert "import logging" not in source
    assert "getLogger" not in source


def _parse_rate(
    prompt: str,
    schema: type[BaseModel],
    settings: Settings,
    *,
    use_format: bool,
) -> float:
    successes = 0
    for _ in range(10):
        payload: dict = {
            "model": settings.llm_model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "think": False,
            "options": {"temperature": 0},
        }
        if use_format:
            payload["format"] = schema.model_json_schema()
        body = client._post_json("/api/chat", payload, settings)
        content = (body.get("message") or {}).get("content") or ""
        try:
            schema.model_validate_json(content)
        except ValidationError:
            continue
        successes += 1
    return successes / 10


@pytest.mark.ollama
def test_complete_live_says_hi() -> None:
    result = complete("Say hi in one word.", settings=_settings())
    assert result.content.strip()


@pytest.mark.ollama
def test_embed_live_returns_equal_vectors() -> None:
    vectors = embed(["python", "sql"], settings=_settings())
    assert len(vectors) == 2
    assert len(vectors[0]) == len(vectors[1]) > 0


@pytest.mark.ollama
def test_structured_parse_rate_live() -> None:
    """Three sets of ten calls. Rates are printed for the doc.

    The first two keep the explain-your-reasoning prompt, with and without
    ``format``. The third asks for JSON only and sends no schema.
    """

    class Extraction(BaseModel):
        skill: str
        level: Literal["beginner", "intermediate", "advanced"]
        source: Literal["cv", "leho"]

    explain = (
        "A CV sentence: 'I have used Python in two school projects.' "
        "Explain your reasoning, then extract the skill, a level, and the source."
    )
    json_only = (
        "A CV sentence: 'I have used Python in two school projects.' "
        "Extract the skill, a level (beginner, intermediate, or advanced), "
        "and the source (cv or leho). "
        "Reply with JSON only, no other text."
    )
    settings = Settings(_env_file=None, llm_model="qwen3:8b")
    with_format = _parse_rate(explain, Extraction, settings, use_format=True)
    without_format = _parse_rate(explain, Extraction, settings, use_format=False)
    json_only_rate = _parse_rate(json_only, Extraction, settings, use_format=False)
    print(
        "PARSE_RATE "
        f"with_format={with_format:.2f} "
        f"without_format={without_format:.2f} "
        f"json_only={json_only_rate:.2f}"
    )
    assert 0.0 <= with_format <= 1.0
    assert 0.0 <= without_format <= 1.0
    assert 0.0 <= json_only_rate <= 1.0
