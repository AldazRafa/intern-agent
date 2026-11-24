"""The ranking systems we compare (#23). Each returns posting ids, best first.

- bm25: keywords only.
- vector: nomic-embed-text in Chroma only.
- hybrid: BM25 and vector fused with reciprocal rank fusion.
- rerank: hybrid, then the bge-reranker-v2-m3 cross-encoder re-sorts its top 20 (#13). Without
  sentence-transformers or the model it logs a warning and returns the hybrid order.
- full: the weighted score the app ships (0.40 skills, 0.25 semantic, 0.10 experience; interests and
  location are 0 in v1), without the LLM explanation, which does not change the order.

Not compared yet: EmbeddingGemma (not pulled on our machines). Listed in docs/evaluation.md as missing.
"""

from __future__ import annotations

import sys
import tempfile
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.matching.posting import Posting, load_postings
from app.matching.query import passport_query
from app.matching.rankers import rank_postings
from app.matching.service import match
from app.models.schemas import SkillPassport
from app.rag.embeddings import embed_texts
from app.rag.ingest import (
    COLLECTION,
    ingest_postings,
)
from app.rag.vector_store import reset_collection

SYSTEMS = ("bm25", "vector", "hybrid", "rerank", "full")


@cache
def _index(embedder=embed_texts) -> Path:
    """One Chroma folder for the whole evaluation run, filled once."""
    path = Path(tempfile.mkdtemp(prefix="internagent-eval-"))
    reset_collection(COLLECTION, path=path)
    ingest_postings(load_postings(), path=path, embedder=embedder)
    return path


def rank(system: str, passport: SkillPassport, postings: list[Posting] | None = None, embedder=embed_texts) -> list[str]:
    chosen = postings if postings is not None else load_postings()
    path = _index(embedder)
    if system == "full":
        result = match(passport, postings=chosen, path=path, embedder=embedder, explain=False, top_k=len(chosen))
        return [item.id for item in result.matches]
    method = {"bm25": "bm25", "vector": "vector", "hybrid": "rrf", "rerank": "rerank"}[system]
    ranked = rank_postings(passport_query(passport), chosen, path=path, embedder=embedder, method=method)
    return [posting.id for posting, _score in ranked]
