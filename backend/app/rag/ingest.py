"""Load student documents and internship postings into chunks.

PDF parsing lives in app.ingestion.pdf. Do not log raw document text.
Personal files stay under data/profiles and data/leho_samples and are
gitignored.
"""

from app.ingestion.pdf import parse_pdf
from app.models.schemas import DocumentChunk


def load_pdf(path: str) -> list[DocumentChunk]:
    """Read a student CV PDF into citeable chunks."""
    return parse_pdf(path, kind="cv")
