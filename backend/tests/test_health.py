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


def test_deep_health_reports_each_mcp_server(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.api.routes.ollama_status", lambda: (True, True))
    monkeypatch.setattr("app.api.routes.mcp_up", lambda url: "8102" in url)
    body = client.get("/health", params={"deep": "true"}).json()
    assert body["mcp"] == {"leho": True, "internships": False}


def test_mcp_up_is_false_when_nothing_listens() -> None:
    from app.integrations.mcp_status import mcp_up

    assert mcp_up("http://127.0.0.1:1/mcp") is False


def test_metrics_serves_the_result_files_without_the_raw_rows(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    import json

    (tmp_path / "asr.json").write_text(
        json.dumps({"detection": {"rows": [1], "detected_by_any_rule": 0.15}, "end_to_end": {"configs": {"all": {"asr_mean": 0.1, "last_run": {"attacks": []}}}}})
    )
    monkeypatch.setattr("app.api.routes.RESULTS", tmp_path)
    body = client.get("/metrics").json()
    assert body["available"] == ["asr"]
    assert "rows" not in body["asr"]["detection"]
    assert "last_run" not in body["asr"]["end_to_end"]["configs"]["all"]
    assert "matching" not in body


def test_openapi_lists_every_dashboard_endpoint() -> None:
    paths = set(client.get("/openapi.json").json()["paths"])
    assert {"/health", "/passport", "/ask", "/matches", "/chat/stream", "/courses", "/grades", "/agent/turn", "/agent/resume", "/metrics"} <= paths
