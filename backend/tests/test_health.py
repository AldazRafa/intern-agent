"""Health probe."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.api.routes.get_settings",
        lambda: type("Settings", (), {"llm_model": "qwen3:8b"})(),
    )
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True, "model": "qwen3:8b"}
