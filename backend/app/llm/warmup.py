"""Load local Ollama models in the background so the first student click is not a cold start."""

from __future__ import annotations

import logging
import time

from app.config import get_settings

logger = logging.getLogger(__name__)

_WARM: dict[str, bool] = {}


def status() -> dict[str, bool]:
    """Which models a warmup call has finished (True) or failed (False)."""
    return dict(_WARM)


def warm_models() -> None:
    """Tiny calls with keep_alive. Never raises: a down Ollama is a warning, not a crash."""
    settings = get_settings()
    _WARM.clear()
    _run(settings.embedding_model, _embed)
    if settings.output_judge:
        _run(settings.guard_model, _guard)
    _run(settings.reranker_model, _rerank)


def _run(name: str, call) -> None:
    started = time.perf_counter()
    try:
        call()
    except Exception as exc:  # noqa: BLE001 - startup must not die if Ollama is down
        _WARM[name] = False
        logger.warning("warmup %s failed: %s", name, type(exc).__name__)
        return
    seconds = time.perf_counter() - started
    _WARM[name] = True
    logger.info("warmup %s %.1fs", name, seconds)


def _embed() -> None:
    from app.rag.embeddings import embed_texts

    embed_texts(["hi"])


def _guard() -> None:
    from app.llm.client import guardian_flags

    guardian_flags("groundedness", context="Python", assistant="Python is listed.")


def _rerank() -> None:
    from app.llm.client import rerank

    rerank("python", ["python internship"])
