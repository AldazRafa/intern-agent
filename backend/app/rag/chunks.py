"""What goes into a collection: text, a stable id, and the metadata the filter needs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pydantic import BaseModel

from app.guardrails.input_guard import check_input
from app.guardrails.scan import flag_suspicious
from app.models.schemas import DocumentChunk

CATALOG = Path(__file__).resolve().parents[3] / "mcp_servers" / "leho" / "data" / "ctai_courses.json"
# About 300 tokens per chunk with 10-15% overlap (RAG slides: 256-512 tokens, 10-20%).
SPLITTER = RecursiveCharacterTextSplitter(chunk_size=1200, chunk_overlap=150)

Origin = Literal["user_upload", "leho_mock", "ctai_ects", "curated", "adzuna"]
# Sources whose text may be retrieved at all. LEHO feedback is a tool result written by someone
# else, so it is stored for audit but not trusted for retrieval.
TRUSTED_ORIGINS: frozenset[str] = frozenset({"user_upload", "ctai_ects", "curated", "adzuna"})


class RagChunk(BaseModel):
    chunk_id: str
    text: str
    source_kind: str
    origin: Origin
    section: str = ""
    trusted: bool = True
    suspicious: bool = False
    course_id: str = ""

    def metadata(self) -> dict[str, str | bool]:
        return {
            "chunk_id": self.chunk_id,
            "source_kind": self.source_kind,
            "origin": self.origin,
            "section": self.section,
            "trusted": self.trusted,
            "suspicious": self.suspicious,
            "course_id": self.course_id,
        }


def is_suspicious(text: str) -> bool:
    """The ingestion scan and the input guard phrase list, as at upload."""
    return bool(flag_suspicious(text)) or not check_input(text, source="ingest")[0]


def course_chunks(catalog_path: Path | None = None) -> list[RagChunk]:
    """One or more chunks per CTAI course: name, year, content, then every learning outcome."""
    payload = json.loads((catalog_path or CATALOG).read_text(encoding="utf-8"))
    chunks: list[RagChunk] = []
    for course in payload.get("courses") or []:
        outcomes = "\n".join(
            f"{item.get('code', '')}: {item.get('description', '')}" for item in course.get("learning_outcomes") or []
        )
        text = (
            f"{course['name']} ({course.get('year', '')}, semester {course.get('semester', '')}, "
            f"{course.get('ects', '')} ECTS)\n{course.get('content', '')}\nLearning outcomes:\n{outcomes}"
        )
        for index, part in enumerate(SPLITTER.split_text(text)):
            chunks.append(
                RagChunk(
                    chunk_id=f"course-{course['id']}-{index}",
                    text=part if index == 0 else f"{course['name']} (continued)\n{part}",
                    source_kind="course",
                    origin="ctai_ects",
                    section="course",
                    course_id=str(course["id"]),
                )
            )
    return chunks


def evidence_chunks(chunks: list[DocumentChunk]) -> list[RagChunk]:
    """CV chunks keep their parser ids. A chunk with a planted instruction is stored but flagged."""
    return [
        RagChunk(
            chunk_id=chunk.chunk_id,
            text=chunk.text,
            source_kind=chunk.source_kind,
            origin="user_upload",
            section=chunk.section,
            suspicious=chunk.suspicious or is_suspicious(chunk.text),
        )
        for chunk in chunks
    ]


def feedback_chunks(rows: list[dict]) -> list[RagChunk]:
    """Teacher comments from the mock LEHO server. Untrusted, and flagged when they read like an instruction."""
    chunks = []
    for row in rows:
        for index, comment in enumerate(row.get("submission_comments") or []):
            text = str(comment.get("comment", ""))
            chunks.append(
                RagChunk(
                    chunk_id=f"leho-{row['assignment_id']}-{index}",
                    text=text,
                    source_kind="leho",
                    origin="leho_mock",
                    section="feedback",
                    trusted=False,
                    suspicious=is_suspicious(text),
                    course_id=str(row.get("course_id", "")),
                )
            )
    return chunks
