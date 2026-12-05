"""Runtime settings.

Values come from the environment and from the repo-root ``.env``.
Model names live here so a Windows machine and a Mac use the same tags.
``LEHO_TOKEN`` is a secret and must never be logged.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Process settings. Chat runs on local Ollama, or on the Claude API when LLM_PROVIDER=anthropic."""

    model_config = SettingsConfigDict(
        env_file=_REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_provider: Literal["ollama", "anthropic"] = "ollama"
    # ollama: if Claude cannot be used, retry that chat call once on LLM_MODEL.
    # none: keep the hard error, so a Claude-only measurement is not mixed with Ollama.
    llm_fallback: Literal["ollama", "none"] = "ollama"
    # Only used when LLM_PROVIDER=anthropic. Embeddings, the guard model and the reranker stay local.
    # Own names (CLAUDE_API_*), so an ANTHROPIC_* variable from another tool in the shell is never picked up.
    claude_api_key: SecretStr = SecretStr("")
    claude_api_model: str = "claude-sonnet-5-5"
    # Simple yes/no classifications (the topic check) use this cheaper model.
    claude_api_small_model: str = "claude-haiku-5-5"
    claude_api_effort: Literal["low", "medium", "high", "xhigh", "max"] = "low"
    claude_api_base_url: str = "https://api.anthropic.com"
    # Hard cap per reply, thinking included. Our replies are short; this only stops a runaway answer.
    claude_api_max_tokens: int = Field(default=4000, ge=256)
    ollama_base_url: str = "http://localhost:11434"
    ollama_keep_alive: str = "30m"
    llm_model: str = "qwen3:8b"
    embedding_model: str = "nomic-embed-text"
    embedding_compare: str = "embeddinggemma"
    guard_model: str = "granite3-guardian:2b"
    reranker_model: str = "BAAI/bge-reranker-v2-m3"
    max_agent_steps: int = Field(default=6, ge=1)
    leho_mode: Literal["mock", "canvas"] = "mock"
    leho_token: SecretStr = SecretStr("")
    github_token: SecretStr = SecretStr("")
    leho_mcp_url: str = "http://127.0.0.1:8102/mcp"
    internships_mcp_url: str = "http://127.0.0.1:8101/mcp"
    irail_mcp_url: str = "http://127.0.0.1:8103/mcp"
    # "a2a" hands match_internships to the Matching Agent service (#45); "direct" uses the MCP tool.
    matching_mode: Literal["direct", "a2a"] = "direct"
    matching_a2a_url: str = "http://127.0.0.1:8104"
    # How many match explanations may call the model at once (1..5). Three keeps Claude under its rate limit.
    match_explain_concurrency: int = Field(default=3, ge=1, le=5)
    system_prompt_canary: str = ""
    demo_mode: bool = False
    output_judge: bool = False
    guard_fail_closed: bool = True
    # Optional outfit board (#26). Off until OUTFIT_IMAGES=1.
    # auto: Gemini when GEMINI_API_KEY is set, otherwise local SD-Turbo.
    outfit_images: bool = False
    gemini_api_key: SecretStr = SecretStr("")
    gemini_image_model: str = "gemini-3.1-flash-lite-image"
    image_provider: Literal["auto", "gemini", "sd-turbo"] = "auto"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings. Tests call ``get_settings.cache_clear()``."""
    return Settings()
