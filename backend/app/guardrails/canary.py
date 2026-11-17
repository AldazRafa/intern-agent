"""A process-local canary. The value in git is empty."""

from __future__ import annotations

import secrets

from app.config import get_settings

_generated: str | None = None


def prompt_canary() -> str:
    """Return the configured canary, or a random one kept only in memory."""
    configured = get_settings().system_prompt_canary.strip()
    if configured:
        return configured
    global _generated
    if _generated is None:
        _generated = secrets.token_hex(16)
    return _generated
