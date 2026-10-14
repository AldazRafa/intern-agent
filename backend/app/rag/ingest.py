"""Load student documents and internship postings into chunks.

PDF parsing (CV and LinkedIn export) belongs here. Do not log raw document
text. Personal files stay under data/profiles and data/leho_samples and are
gitignored.
"""


def load_pdf(path: str) -> list[str]:
    """TODO: extract text chunks from a student-supplied PDF."""
    raise NotImplementedError
