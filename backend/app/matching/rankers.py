"""The four rankers: BM25, vector search, reciprocal rank fusion, and RRF plus a cross-encoder."""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from pathlib import Path

from rank_bm25 import BM25Okapi

from app.guardrails.normalise import normalise
from app.llm.client import RerankerUnavailableError
from app.llm.client import rerank as cross_encode
from app.matching.posting import Chunk, Posting, chunks_for
from app.rag.embeddings import embed_texts
from app.rag.ingest import COLLECTION
from app.rag.vector_store import get_collection

RRF_K = 60
RERANK_TOP = 20
METHODS = ("bm25", "vector", "rrf", "rerank")
logger = logging.getLogger(__name__)
# A word, optionally with dotted or hyphenated parts (node.js, scikit-learn), a leading dot (.net)
# and trailing # or + (c#, c++). A full stop at the end of a sentence is not part of the word.
_TOKEN = re.compile(r"\.?\w+(?:[.\-]\w+)*[#+]*")
_STOPWORDS = frozenset(
    # English
    "a an and are as at be but by for from has have in is it its of on or that the this to was were"
    " will with we you your our they their i my me can also who what which"
    # Dutch
    " de het een en van in op te dat die voor met zijn is aan als bij of om ook door naar uit"
    " je jij jouw we wij ons onze er maar dan wat wie hoe deze dit tot over wordt worden kan".split()
)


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
    reranker=cross_encode,
) -> list[tuple[Posting, float]]:
    """Return every posting with a semantic score in 0..1. Best is 1.

    ``method`` is one of ``METHODS``. Every call logs its latency (ranker, postings, ms).
    """
    if method not in METHODS:
        raise ValueError(f"Unknown ranker {method!r}; use one of {METHODS}.")
    started = time.perf_counter()
    chunks = [chunk for posting in postings for chunk in chunks_for(posting)]
    if method == "bm25":
        hits = bm25_rank(query, chunks)
    elif method == "vector":
        hits = vector_rank(query, chunks, path=path, embedder=embedder)
    else:
        hits = fuse(bm25_rank(query, chunks), vector_rank(query, chunks, path=path, embedder=embedder))
        if method == "rerank":
            hits = rerank_hits(query, hits, postings, reranker=reranker)
    semantic = _scale(hits)
    ordered = sorted(postings, key=lambda posting: semantic.get(posting.id, 0.0), reverse=True)
    logger.info("ranker=%s postings=%d ms=%.1f", method, len(postings), (time.perf_counter() - started) * 1000)
    return [(posting, semantic.get(posting.id, 0.0)) for posting in ordered]


def rerank_hits(query: str, fused: list[Hit], postings: list[Posting], *, reranker=cross_encode) -> list[Hit]:
    """Cross-encoder scores for the top 20 of RRF. The rest keep the RRF order below them.

    If the model is not available, this logs one line and returns the RRF order unchanged.
    """
    head, tail = fused[:RERANK_TOP], fused[RERANK_TOP:]
    if not head or not query.strip():
        return fused
    by_id = {posting.id: posting for posting in postings}
    texts = [" ".join(chunk.text for chunk in chunks_for(by_id[hit.posting_id])) for hit in head]
    try:
        scores = reranker(query, texts)
    except RerankerUnavailableError as exc:
        logger.warning("Reranker unavailable, using the RRF order: %s", exc)
        return fused
    reranked = {hit.posting_id: score for hit, score in zip(head, scores, strict=True)}
    # Tail scores stay under the lowest reranked score and keep their RRF order.
    floor = max(min(reranked.values()), 0.0)
    for hit in tail:
        reranked[hit.posting_id] = floor * hit.score / head[-1].score
    return _sorted_hits(reranked)


def bm25_rank(query: str, chunks: list[Chunk]) -> list[Hit]:
    """Best BM25 chunk per posting. Higher is better."""
    if not chunks:
        return []
    tokenized = [tokens(chunk.text) for chunk in chunks]
    scores = BM25Okapi(tokenized).get_scores(tokens(query))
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


def tokens(text: str) -> list[str]:
    """Lower-case words without English and Dutch stopwords. Keeps c#, c++, .net and node.js whole."""
    found = [token for token in _TOKEN.findall(normalise(text)) if token not in _STOPWORDS]
    return found or ["empty"]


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
