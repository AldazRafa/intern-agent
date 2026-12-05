"""Background Ollama warmup. Nothing here talks to a real Ollama."""

from __future__ import annotations

import logging

import pytest

from app.llm import warmup


@pytest.fixture(autouse=True)
def _reset() -> None:
    warmup._WARM.clear()
    yield
    warmup._WARM.clear()


def test_warmup_marks_embedding_and_reranker(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    monkeypatch.setattr("app.llm.warmup._embed", lambda: None)
    monkeypatch.setattr("app.llm.warmup._rerank", lambda: None)
    monkeypatch.setattr(
        "app.llm.warmup.get_settings",
        lambda: type("S", (), {"embedding_model": "nomic-embed-text", "guard_model": "granite3-guardian:2b", "reranker_model": "BAAI/bge-reranker-v2-m3", "output_judge": False})(),
    )
    with caplog.at_level(logging.INFO, logger="app.llm.warmup"):
        warmup.warm_models()
    assert warmup.status()["nomic-embed-text"] is True
    assert warmup.status()["BAAI/bge-reranker-v2-m3"] is True
    assert "granite3-guardian:2b" not in warmup.status()
    assert any("warmup nomic-embed-text" in message for message in caplog.messages)


def test_warmup_skips_a_down_ollama(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    def boom() -> None:
        raise ConnectionError("down")

    monkeypatch.setattr("app.llm.warmup._embed", boom)
    monkeypatch.setattr("app.llm.warmup._rerank", boom)
    monkeypatch.setattr(
        "app.llm.warmup.get_settings",
        lambda: type("S", (), {"embedding_model": "nomic-embed-text", "guard_model": "g", "reranker_model": "r", "output_judge": False})(),
    )
    with caplog.at_level(logging.WARNING, logger="app.llm.warmup"):
        warmup.warm_models()
    assert warmup.status() == {"nomic-embed-text": False, "r": False}
    assert any("failed" in message for message in caplog.messages)


def test_lifespan_starts_warmup_in_the_background(monkeypatch: pytest.MonkeyPatch) -> None:
    started: list[object] = []

    class FakeThread:
        def __init__(self, target, daemon: bool = False) -> None:
            self.target = target
            started.append((target, daemon))

        def start(self) -> None:
            pass

    monkeypatch.setattr("app.main.threading.Thread", FakeThread)
    from app.main import lifespan
    from app.llm.warmup import warm_models

    async def run() -> None:
        async with lifespan(None):
            pass

    import asyncio

    asyncio.run(run())
    assert started == [(warm_models, True)]
