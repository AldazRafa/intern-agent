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


def test_cors_allows_only_the_vite_dev_origin() -> None:
    allowed = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    blocked = client.get("/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in blocked.headers
