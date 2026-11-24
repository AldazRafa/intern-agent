"""BM25, vector search, and reciprocal rank fusion."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from rank_bm25 import BM25Okapi

from app.guardrails.normalise import normalise
from app.matching.posting import Chunk, Posting, chunks_for
from app.rag.embeddings import embed_texts
from app.rag.ingest import COLLECTION
from app.rag.vector_store import get_collection

RRF_K = 60


@dataclass(frozen=True)
class Hit:
    posting_id: str
    score: float


def rank_postings(
    query: str,
    postings: list[Posting],
    *,
    path: Path | None = None,
    embedder=embed_texts,
    method: str = "rrf",
) -> list[tuple[Posting, float]]:
    """Return every posting with a semantic score in 0..1. Best is 1."""
    chunks = [chunk for posting in postings for chunk in chunks_for(posting)]
    if method == "bm25":
        hits = bm25_rank(query, chunks)
    elif method == "vector":
        hits = vector_rank(query, chunks, path=path, embedder=embedder)
    else:
        hits = fuse(bm25_rank(query, chunks), vector_rank(query, chunks, path=path, embedder=embedder))
    semantic = _scale(hits)
    ordered = sorted(postings, key=lambda posting: semantic.get(posting.id, 0.0), reverse=True)
    return [(posting, semantic.get(posting.id, 0.0)) for posting in ordered]


def bm25_rank(query: str, chunks: list[Chunk]) -> list[Hit]:
    """Best BM25 chunk per posting. Higher is better."""
    if not chunks:
        return []
    tokenized = [_tokens(chunk.text) for chunk in chunks]
    scores = BM25Okapi(tokenized).get_scores(_tokens(query))
    best: dict[str, float] = {}
    for chunk, score in zip(chunks, scores, strict=True):
        value = float(score)
        if value > best.get(chunk.posting_id, float("-inf")):
            best[chunk.posting_id] = value
    return _sorted_hits(best)


def vector_rank(
    query: str,
    chunks: list[Chunk],
    *,
    path: Path | None = None,
    embedder=embed_texts,
) -> list[Hit]:
    """Closest chunk per posting. Distance is turned into a higher-is-better score."""
    allowed = {chunk.posting_id for chunk in chunks}
    if not allowed or not query.strip():
        return []
    collection = get_collection(COLLECTION, path=path)
    count = collection.count()
    if count == 0:
        return []
    vector = embedder([query])[0]
    found = collection.query(
        query_embeddings=[vector],
        n_results=count,
        include=["metadatas", "distances"],
    )
    metadatas = (found.get("metadatas") or [[]])[0]
    distances = (found.get("distances") or [[]])[0]
    best: dict[str, float] = {}
    for metadata, distance in zip(metadatas, distances, strict=True):
        posting_id = str((metadata or {}).get("id") or "")
        if posting_id not in allowed:
            continue
        score = 1.0 / (1.0 + max(float(distance), 0.0))
        if score > best.get(posting_id, float("-inf")):
            best[posting_id] = score
    return _sorted_hits(best)


def fuse(left: list[Hit], right: list[Hit]) -> list[Hit]:
    """Reciprocal rank fusion. A posting missing from one list keeps the other score."""
    scores: dict[str, float] = {}
    for hits in (left, right):
        for rank, hit in enumerate(hits, start=1):
            scores[hit.posting_id] = scores.get(hit.posting_id, 0.0) + 1.0 / (RRF_K + rank)
    return _sorted_hits(scores)


def _tokens(text: str) -> list[str]:
    tokens = normalise(text).split()
    return tokens or ["empty"]


def _sorted_hits(scores: dict[str, float]) -> list[Hit]:
    ordered = sorted(scores, key=lambda posting_id: scores[posting_id], reverse=True)
    return [Hit(posting_id, scores[posting_id]) for posting_id in ordered]


def _scale(hits: list[Hit]) -> dict[str, float]:
    if not hits:
        return {}
    peak = max(hit.score for hit in hits)
    if peak <= 0:
        return {hit.posting_id: 0.0 for hit in hits}
    return {hit.posting_id: max(hit.score, 0.0) / peak for hit in hits}
