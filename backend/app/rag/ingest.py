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
from app.rag.chunks import RagChunk, course_chunks
from app.rag.embeddings import embed_texts
from app.rag.vector_store import get_collection

COLLECTION = "postings"
COURSES = "courses"


def evidence_collection(student_id: str) -> str:
    """One collection per student, so one student's evidence never answers for another."""
    safe = "".join(char if char.isalnum() else "_" for char in student_id.lower())[:40] or "student"
    return f"evidence_{safe}"


def upsert_chunks(name: str, chunks: list[RagChunk], *, path: Path | None = None, embedder=embed_texts) -> int:
    """Add chunks whose id is not in the collection yet. Returns how many were added.

    Ids are stable, so a second run embeds nothing and adds nothing.
    """
    if not chunks:
        return 0
    collection = get_collection(name, path=path)
    existing = set(collection.get(ids=[chunk.chunk_id for chunk in chunks], include=[])["ids"])
    new = [chunk for chunk in chunks if chunk.chunk_id not in existing]
    if not new:
        return 0
    collection.add(
        ids=[chunk.chunk_id for chunk in new],
        documents=[chunk.text for chunk in new],
        metadatas=[chunk.metadata() for chunk in new],
        embeddings=embedder([chunk.text for chunk in new]),
    )
    return len(new)


def ingest_courses(*, path: Path | None = None, embedder=embed_texts, catalog_path: Path | None = None) -> int:
    """Put the public CTAI catalog in the ``courses`` collection."""
    return upsert_chunks(COURSES, course_chunks(catalog_path), path=path, embedder=embedder)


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


if __name__ == "__main__":
    print(f"courses: {ingest_courses()} new chunks")
