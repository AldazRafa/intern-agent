"""Read LinkedIn's "Get a copy of your data" zip into citeable chunks.

The student downloads the zip from LinkedIn and uploads it. There is no
scraping and no LinkedIn login. Only six CSVs are read; a missing one is
skipped. Each CSV row becomes one chunk, so a skill can cite the exact row.

The export is untrusted, like a CV: every chunk goes through the same
ingestion scan, and the passport prompt wraps it with ``wrap_document``.
"""

from __future__ import annotations

import csv
import io
import zipfile
from pathlib import PurePosixPath

from app.guardrails.scan import flag_suspicious
from app.ingestion.pdf import MAX_UPLOAD_BYTES, SectionName
from app.models.schemas import DocumentChunk

# CSV name -> the passport section it feeds.
CSV_SECTIONS: dict[str, SectionName] = {
    "Profile.csv": "other",
    "Positions.csv": "experience",
    "Education.csv": "education",
    "Skills.csv": "skills",
    "Projects.csv": "projects",
    "Certifications.csv": "certifications",
}

# Private columns that are no evidence of a skill. They never reach a chunk.
_PRIVATE_COLUMNS = frozenset(
    {"Address", "Birth Date", "Zip Code", "Geo Location", "Instant Messengers", "Maiden Name"}
)


class LinkedInExportError(ValueError):
    """The upload is not a LinkedIn export we can read."""


def parse_linkedin_export(data: bytes) -> list[DocumentChunk]:
    """Return one chunk per non-empty CSV row. The same zip gives the same ids."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise LinkedInExportError("This zip is over 5 MB. Export only the profile data.")
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise LinkedInExportError("This is not a zip file. Upload the LinkedIn export zip.") from exc
    by_name = {PurePosixPath(info.filename).name: info for info in archive.infolist()}
    chunks: list[DocumentChunk] = []
    for csv_name, section in CSV_SECTIONS.items():
        info = by_name.get(csv_name)
        if info is None:
            continue
        if info.file_size > MAX_UPLOAD_BYTES:
            raise LinkedInExportError(f"{csv_name} is too large to read.")
        text = archive.read(info).decode("utf-8-sig", errors="replace")
        chunks.extend(_rows(csv_name, section, text))
    if not chunks:
        raise LinkedInExportError(
            "This zip has none of the LinkedIn CSVs (Profile, Positions, Education, "
            "Skills, Projects, Certifications)."
        )
    return chunks


def _rows(csv_name: str, section: SectionName, text: str) -> list[DocumentChunk]:
    stem = PurePosixPath(csv_name).stem.casefold()
    chunks: list[DocumentChunk] = []
    for index, row in enumerate(csv.DictReader(io.StringIO(text))):
        lines = [
            f"{key.strip()}: {' '.join(value.split())}"
            for key, value in row.items()
            if key and isinstance(value, str) and value.strip() and key.strip() not in _PRIVATE_COLUMNS
        ]
        if not lines:
            continue
        body = "\n".join(lines)
        chunks.append(
            DocumentChunk(
                source_kind="linkedin_export",
                file_name=csv_name,
                section=section,
                page=1,
                chunk_id=f"linkedin-{stem}-{index}",
                text=body,
                suspicious=bool(flag_suspicious(body)),
            )
        )
    return chunks
