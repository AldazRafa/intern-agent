"""Vectors from the shared LLM client. This module does not pick a vendor."""

from __future__ import annotations

from functools import lru_cache

from app.llm.client import embed


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Return one vector per text. Empty input returns an empty list.

    A single text is a search query; the same query (the passport, a repeated
    question) is embedded once per process.
    """
    if len(texts) == 1:
        return [list(_embed_one(texts[0]))]
    return embed(texts)


@lru_cache(maxsize=256)
def _embed_one(text: str) -> tuple[float, ...]:
    return tuple(embed([text])[0])
