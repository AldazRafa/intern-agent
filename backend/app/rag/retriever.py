"""Search one or more collections. The safety filter is code, never a prompt rule."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.rag.embeddings import embed_texts
from app.rag.vector_store import get_collection

# Only chunks from a trusted origin that the ingestion scan did not flag.
SAFE: dict[str, Any] = {"$and": [{"suspicious": False}, {"trusted": True}]}


class Hit(BaseModel):
    chunk_id: str
    text: str
    similarity: float
    collection: str
    metadata: dict[str, Any]


def similarity(distance: float) -> float:
    """Cosine distance to similarity, in one place."""
    return 1.0 - float(distance)


def retrieve(
    query: str,
    collections: list[str],
    *,
    k: int = 5,
    where: dict[str, Any] | None = SAFE,
    path: Path | None = None,
    embedder=embed_texts,
) -> list[Hit]:
    """Top-k chunks over the named collections, best first. ``where=SAFE`` by default."""
    if k < 1 or not query.strip() or not collections:
        return []
    vector = embedder([query])[0]
    hits: list[Hit] = []
    for name in collections:
        collection = get_collection(name, path=path)
        if collection.count() == 0:
            continue
        found = collection.query(
            query_embeddings=[vector],
            n_results=min(k, collection.count()),
            where=where,
            include=["documents", "metadatas", "distances"],
        )
        ids = (found.get("ids") or [[]])[0]
        documents = (found.get("documents") or [[]])[0]
        metadatas = (found.get("metadatas") or [[]])[0]
        distances = (found.get("distances") or [[]])[0]
        for chunk_id, text, metadata, distance in zip(ids, documents, metadatas, distances, strict=True):
            hits.append(
                Hit(chunk_id=chunk_id, text=text or "", similarity=similarity(distance), collection=name, metadata=dict(metadata or {}))
            )
    hits.sort(key=lambda hit: hit.similarity, reverse=True)
    return hits[:k]
