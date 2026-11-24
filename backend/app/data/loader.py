"""Load the cleaned job postings (#4) as Internship models for matching (#14)."""

import json
from pathlib import Path

from app.data.clean_vacancies import ROOT, norm_url
from app.models.schemas import Internship

POSTINGS = ROOT / "data" / "jobs" / "postings.json"


def load_postings(path: Path = POSTINGS) -> list[Internship]:
    """Postings from the frozen file, deduped by URL and by (title, company). Extra fields are ignored."""
    out: list[Internship] = []
    urls: set[str] = set()
    pairs: set[tuple[str, str]] = set()
    for record in json.loads(path.read_text(encoding="utf-8")):
        posting = Internship(**record)
        url = norm_url(posting.url or "")
        pair = (posting.title.strip().lower(), posting.company.strip().lower())
        if (url and url in urls) or pair in pairs:
            continue
        urls.add(url)
        pairs.add(pair)
        out.append(posting)
    return out
