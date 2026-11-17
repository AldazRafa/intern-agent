"""Settings load from the environment and keep secrets out of repr."""

import pytest
from pydantic import ValidationError

from app.config import Settings

_ENV_KEYS = (
    "LLM_PROVIDER",
    "OLLAMA_BASE_URL",
    "LLM_MODEL",
    "EMBEDDING_MODEL",
    "EMBEDDING_COMPARE",
    "GUARD_MODEL",
    "MAX_AGENT_STEPS",
    "LEHO_MODE",
    "LEHO_TOKEN",
)


@pytest.fixture
def isolated_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def test_defaults(isolated_env: None) -> None:
    settings = Settings(_env_file=None)
    assert settings.llm_provider == "ollama"
    assert settings.ollama_base_url == "http://localhost:11434"
    assert settings.llm_model == "qwen3:8b"
    assert settings.embedding_model == "nomic-embed-text"
    assert settings.embedding_compare == "embeddinggemma"
    assert settings.guard_model == "granite3-guardian:2b"
    assert settings.max_agent_steps == 6
    assert settings.leho_mode == "mock"
    assert settings.leho_token.get_secret_value() == ""


def test_env_override(isolated_env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_MODEL", "qwen2.5:7b")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    settings = Settings(_env_file=None)
    assert settings.llm_model == "qwen2.5:7b"
    assert settings.ollama_base_url == "http://127.0.0.1:11434"


def test_token_is_absent_from_repr(
    isolated_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    token = "leho-secret-token-do-not-log"
    monkeypatch.setenv("LEHO_TOKEN", token)
    settings = Settings(_env_file=None)
    assert settings.leho_token.get_secret_value() == token
    assert token not in repr(settings)
    assert token not in str(settings)


def test_provider_must_be_ollama(
    isolated_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "azure")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
