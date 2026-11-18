"""Read a CV or LinkedIn PDF into citeable chunks.

Section headings are a fixed list, not a model call. A CV is untrusted, so
this module never sends its text to Ollama and never logs that text.

``DocumentChunk.text`` stays the student's words. ``wrap_untrusted`` is the
fence a later prompt must use. A two-column PDF can come out in the wrong
order. That limit is recorded in docs/decisions.md and is not handled here.
"""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import Literal

from pypdf import PdfReader

from app.guardrails.scan import flag_suspicious
from app.models.schemas import DocumentChunk

MAX_UPLOAD_BYTES = 5 * 1024 * 1024

SourceKind = Literal["cv", "linkedin_pdf"]
SectionName = Literal[
    "education",
    "experience",
    "skills",
    "projects",
    "languages",
    "certifications",
    "other",
]

_HEADINGS: dict[SectionName, frozenset[str]] = {
    "education": frozenset({"education", "opleiding", "educatie"}),
    "experience": frozenset(
        {
            "experience",
            "work experience",
            "professional experience",
            "ervaring",
            "werkervaring",
        }
    ),
    "skills": frozenset(
        {"skills", "technical skills", "vaardigheden", "competenties"}
    ),
    "projects": frozenset(
        {"projects", "technical projects", "personal projects", "projecten"}
    ),
    "languages": frozenset({"language", "languages", "talen"}),
    "certifications": frozenset({"certifications", "certificaten"}),
}


class EmptyDocumentError(ValueError):
    """The file has no text layer. A scan cannot be quoted."""


class DocumentTooLargeError(ValueError):
    """The upload is over the 5 MB limit."""


def parse_pdf(path: str | Path, kind: SourceKind = "cv") -> list[DocumentChunk]:
    """Return one chunk per section per page.

    A ``.txt`` file is read as page 1 so tests can show the headings without
    a PDF. The same file always produces the same ``chunk_id`` values.
    """
    source = Path(path)
    _require_size(source)
    pages = _read_pages(source)
    if not any(page.strip() for page in pages):
        raise EmptyDocumentError(
            "This file has no text layer. A scanned PDF cannot be read; "
            "export the CV as a text PDF."
        )
    return _chunks(source.name, kind, pages)


def wrap_untrusted(text: str) -> str:
    """Fence CV text so a later prompt treats it as data, not instructions.

    The stored chunk is unchanged. Angle brackets inside the CV are escaped
    so a line like ``</document>`` cannot close the fence.
    """
    escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return (
        "<document>\n"
        "<external_data>\n"
        f"{escaped}\n"
        "</external_data>\n"
        "</document>"
    )


def _require_size(path: Path) -> None:
    if not path.is_file():
        raise FileNotFoundError(path)
    if path.stat().st_size > MAX_UPLOAD_BYTES:
        raise DocumentTooLargeError("This file is over 5 MB. Export a smaller text PDF.")


def _read_pages(path: Path) -> list[str]:
    if path.suffix.casefold() == ".txt":
        return [_normalise(path.read_text(encoding="utf-8"))]
    reader = PdfReader(str(path))
    return [_normalise(page.extract_text() or "") for page in reader.pages]


def _normalise(text: str) -> str:
    """NFKC folds ligatures. Spaces inside a line collapse. Line breaks stay."""
    text = unicodedata.normalize("NFKC", text)
    return "\n".join(" ".join(line.split()) for line in text.splitlines())


def is_section_heading(name: str) -> bool:
    """True when the name is one of the CV headings, ignoring case and a colon."""
    return _heading_section(name) is not None


def _heading_section(line: str) -> SectionName | None:
    """Match a heading line. Case, trailing spaces, and a trailing colon do not matter."""
    cleaned = " ".join(line.strip().casefold().rstrip(" :").split())
    for section, names in _HEADINGS.items():
        if cleaned in names:
            return section
    return None


def _chunks(
    file_name: str,
    kind: SourceKind,
    pages: list[str],
) -> list[DocumentChunk]:
    stem = Path(file_name).stem
    section: SectionName = "other"
    chunks: list[DocumentChunk] = []
    for page_number, page_text in enumerate(pages, start=1):
        buffer: list[str] = []
        index_on_page = 0

        def flush() -> None:
            nonlocal index_on_page
            body = "\n".join(buffer).strip()
            buffer.clear()
            if not body:
                return
            chunks.append(
                DocumentChunk(
                    source_kind=kind,
                    file_name=file_name,
                    section=section,
                    page=page_number,
                    chunk_id=f"{stem}-p{page_number}-{index_on_page}",
                    text=body,
                    suspicious=bool(flag_suspicious(body)),
                )
            )
            index_on_page += 1

        for line in page_text.splitlines():
            found = _heading_section(line)
            if found is None:
                if line.strip():
                    buffer.append(line.strip())
                continue
            flush()
            section = found
        flush()
    if not chunks:
        raise EmptyDocumentError(
            "This file has no text layer. A scanned PDF cannot be read; "
            "export the CV as a text PDF."
        )
    return chunks
