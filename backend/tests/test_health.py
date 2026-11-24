"""Health probe."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.api.routes.get_settings",
        lambda: type("Settings", (), {"llm_model": "qwen3:8b", "demo_mode": False})(),
    )
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True, "model": "qwen3:8b", "demo_mode": False}


def test_health_reports_demo_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.api.routes.get_settings",
        lambda: type("Settings", (), {"llm_model": "qwen3:8b", "demo_mode": True})(),
    )
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["demo_mode"] is True


def test_deep_health_reports_ollama_and_the_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.api.routes.ollama_status", lambda: (True, False))
    body = client.get("/health", params={"deep": "true"}).json()
    assert body["ollama"] is True
    assert body["model_ready"] is False


def test_plain_health_never_asks_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom() -> tuple[bool, bool]:
        raise AssertionError("the plain probe must not call Ollama")

    monkeypatch.setattr("app.api.routes.ollama_status", boom)
    body = client.get("/health").json()
    assert "ollama" not in body
    assert "model_ready" not in body


def test_ollama_status_is_false_when_nothing_listens() -> None:
    from app.config import Settings
    from app.llm.client import ollama_status

    assert ollama_status(Settings(ollama_base_url="http://127.0.0.1:1")) == (False, False)


def test_cors_allows_only_the_vite_dev_origin() -> None:
    allowed = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    blocked = client.get("/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in blocked.headers
