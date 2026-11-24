"""Load student documents and internship postings into chunks.

PDF parsing lives in app.ingestion.pdf. Do not log raw document text.
Personal files stay under data/profiles and data/leho_samples and are
gitignored.
"""

from __future__ import annotations

from pathlib import Path

from app.ingestion.pdf import parse_pdf
from app.matching.posting import Chunk, Posting, chunks_for
from app.models.schemas import DocumentChunk
from app.rag.embeddings import embed_texts
from app.rag.vector_store import get_collection

COLLECTION = "postings"


def load_pdf(path: str) -> list[DocumentChunk]:
    """Read a student CV PDF into citeable chunks."""
    return parse_pdf(path, kind="cv")


def ingest_postings(
    postings: list[Posting],
    *,
    path: Path | None = None,
    embedder=embed_texts,
) -> int:
    """Upsert two chunks per posting. The same id updates in place."""
    chunks: list[Chunk] = [chunk for posting in postings for chunk in chunks_for(posting)]
    if not chunks:
        return 0
    vectors = embedder([chunk.text for chunk in chunks])
    collection = get_collection(COLLECTION, path=path)
    collection.upsert(
        ids=[chunk.id for chunk in chunks],
        documents=[chunk.text for chunk in chunks],
        metadatas=[_metadata(chunk) for chunk in chunks],
        embeddings=vectors,
    )
    return len(chunks)


def _metadata(chunk: Chunk) -> dict[str, str]:
    return {
        "id": chunk.posting_id,
        "type": chunk.type,
        "city": chunk.city,
        "country": chunk.country,
    }
