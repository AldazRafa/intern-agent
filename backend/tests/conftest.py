"""Shared test setup."""

import functools

import httpx
import pytest


@functools.cache
def _ollama_is_up() -> bool:
    try:
        response = httpx.get("http://127.0.0.1:11434/api/tags", timeout=0.5)
    except httpx.HTTPError:
        return False
    return response.status_code == 200


def pytest_runtest_setup(item: pytest.Item) -> None:
    """Skip tests marked `ollama` when Ollama is down.

    The probe runs only when such a test is about to run, never at import time, so
    `pytest -m "not ollama"` (CI) makes no network call at all.
    """
    if item.get_closest_marker("ollama") and not _ollama_is_up():
        pytest.skip("ollama serve is not running")


@pytest.fixture(autouse=True)
def restore_llm_provider_status():
    """A test that records a Claude fallback must not leave that reason on the next test's /health."""
    from app.llm import client as llm

    saved = dict(llm._STATUS)
    yield
    llm._STATUS["active"] = saved["active"]
    llm._STATUS["reason"] = saved["reason"]


@pytest.fixture(autouse=True)
def passport_store_in_tmp(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """Uploads in tests save the passport; never into the real data/profiles folder."""
    from app.passport import store

    monkeypatch.setattr(store, "FOLDER", tmp_path / "profiles")


@pytest.fixture(autouse=True)
def preferences_store_in_tmp(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """Wizard answers saved in tests go to a temp folder, not data/profiles."""
    from app.onboarding import intent_builder

    monkeypatch.setattr(intent_builder, "FOLDER", tmp_path / "profiles")


@pytest.fixture(autouse=True)
def tracker_store_in_tmp(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """Tracked applications in tests go to a temp folder, not data/profiles."""
    from app import tracker

    monkeypatch.setattr(tracker, "FOLDER", tmp_path / "profiles")
