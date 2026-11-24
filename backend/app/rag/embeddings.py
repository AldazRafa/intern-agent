"""Vectors from the shared LLM client. This module does not pick a vendor."""

from __future__ import annotations

from app.llm.client import embed


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Return one vector per text. Empty input returns an empty list."""
    return embed(texts)
