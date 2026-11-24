"""Load the cleaned job postings (#4) as the matching Posting model (#14)."""

import json
from pathlib import Path

from app.data.clean_vacancies import ROOT, norm_url
from app.matching.posting import Posting

POSTINGS = ROOT / "data" / "jobs" / "postings.json"


def load_postings(path: Path = POSTINGS) -> list[Posting]:
    """Postings from the frozen file, deduped by URL and by (title, company).

    Returns the same Posting model as app.matching.posting (type, requirements, city, country,
    date, source), so `match(passport, postings=load_postings())` ranks the Adzuna set.
    """
    out: list[Posting] = []
    urls: set[str] = set()
    pairs: set[tuple[str, str]] = set()
    for record in json.loads(path.read_text(encoding="utf-8")):
        posting = Posting.model_validate(record)
        url = norm_url(posting.url)
        pair = (posting.title.strip().lower(), posting.company.strip().lower())
        if (url and url in urls) or pair in pairs:
            continue
        urls.add(url)
        pairs.add(pair)
        out.append(posting)
    return out
