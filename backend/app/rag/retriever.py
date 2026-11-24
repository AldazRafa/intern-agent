"""Retrieve posting chunks. The caller decides what may enter a prompt."""

from __future__ import annotations

from app.rag.embeddings import embed_texts
from app.rag.ingest import COLLECTION
from app.rag.vector_store import get_collection


def retrieve(query: str, k: int = 5) -> list[str]:
    """Return the top-k posting chunks from Chroma."""
    if k < 1 or not query.strip():
        return []
    collection = get_collection(COLLECTION)
    count = collection.count()
    if count == 0:
        return []
    vector = embed_texts([query])[0]
    found = collection.query(
        query_embeddings=[vector],
        n_results=min(k, count),
        include=["documents"],
    )
    documents = (found.get("documents") or [[]])[0]
    return [document for document in documents if isinstance(document, str)]
