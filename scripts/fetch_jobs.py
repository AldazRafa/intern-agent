"""Fetch Belgian internships and junior roles from the Adzuna API (#4), then clean them (#31).

Source: the official Adzuna Jobs API, country `be` (https://developer.adzuna.com/).
No LinkedIn or Indeed scraping: their terms forbid it.

Needs ADZUNA_APP_ID and ADZUNA_APP_KEY in .env (free key from developer.adzuna.com).
Raw API pages are cached in data/jobs/raw/ (gitignored). A cached page is never fetched
again, so re-runs, tests and the demo work offline. Delete the folder to refetch.

Writes data/jobs/postings.json and data/jobs/DATASHEET.md.
Run: python scripts/fetch_jobs.py [--pages 2] [--offline]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.data.clean_vacancies import clean, datasheet  # noqa: E402

CACHE = ROOT / "data" / "jobs" / "raw"
OUT = ROOT / "data" / "jobs"
API = "https://api.adzuna.com/v1/api/jobs/be/search/{page}"
PER_PAGE = 50  # Adzuna maximum
SNIPPET_LEN = 480
PAUSE_SECONDS = 2.5  # stays under the free tier's per-minute limit

# (level the query is looking for, search words). Adzuna matches all words in `what`.
# Dutch and French words are there so the set has nl/fr postings (needed for #23).
QUERIES = [
    ("intern", "internship"),
    ("intern", "intern developer"),
    ("intern", "intern data"),
    ("intern", "stage developer"),
    ("intern", "stage data"),
    ("intern", "stage informatica"),
    ("intern", "stage informatique"),
    ("intern", "stagiair"),
    ("intern", "afstudeerstage"),
    ("working_student", "jobstudent IT"),
    ("junior", "junior developer"),
    ("junior", "junior software engineer"),
    ("junior", "junior python"),
    ("junior", "junior data"),
    ("junior", "junior data analyst"),
    ("junior", "junior AI"),
    ("junior", "junior machine learning"),
    ("junior", "junior web developer"),
    ("junior", "junior frontend"),
    ("junior", "junior cloud"),
    ("junior", "junior devops"),
    ("junior", "junior UX designer"),
    ("junior", "junior game developer"),
    ("junior", "junior embedded"),
    ("junior", "graduate IT"),
    ("junior", "starter IT"),
]

Fetcher = Callable[[str, int], dict]


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def adzuna_fetcher(app_id: str, app_key: str) -> Fetcher:
    client = httpx.Client(timeout=30)
    last = 0.0

    def fetch(what: str, page: int) -> dict:
        nonlocal last
        wait = PAUSE_SECONDS - (time.monotonic() - last)
        if last and wait > 0:
            time.sleep(wait)
        params = {"app_id": app_id, "app_key": app_key, "results_per_page": PER_PAGE, "what": what}
        response = client.get(API.format(page=page), params=params)
        last = time.monotonic()
        if response.status_code != 200:
            # Do not print response.url: it contains the key.
            raise SystemExit(f"Adzuna returned HTTP {response.status_code} for '{what}' page {page}")
        return response.json()

    return fetch


def cached_page(cache: Path, what: str, page: int, fetch: Fetcher | None) -> dict | None:
    """The page from the cache, else from the API (and cached). None when offline and not cached."""
    path = cache / f"{slug(what)}_p{page}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    if fetch is None:
        return None
    data = fetch(what, page)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def to_raw(result: dict, level: str, what: str) -> dict:
    """One Adzuna result -> the cleaner's input format. Only public posting fields, no contact data."""
    text = result.get("description") or ""
    place = (result.get("location") or {}).get("display_name") or "Belgium"
    return {
        "source": "adzuna",
        "id": f"adzuna-{result['id']}",
        "title": result.get("title") or "",
        "company": (result.get("company") or {}).get("display_name") or "Unknown company",
        # Every result of the `be` endpoint is in Belgium; the suffix lets the cleaner see that.
        "location": place if "belg" in place.lower() else f"{place}, Belgium",
        "city": place.split(",")[0].strip(),
        "text": text,
        "url": (result.get("redirect_url") or "").split("?")[0],  # drop tracking params (they carry the app id)
        "date": (result.get("created") or "")[:10],
        "level": level,
        "query": what,
        # The API returns a snippet of about 500 chars, not the full ad. Treat an ellipsis or a
        # snippet near that length as cut. ponytail: length heuristic, check against real pages.
        "description_complete": not (text.rstrip().endswith(("…", "...")) or len(text) >= SNIPPET_LEN),
    }


def collect(cache: Path, pages: int, fetch: Fetcher | None, max_calls: int | None = None) -> tuple[list[dict], Counter]:
    """Raw postings for every query. After `max_calls` API calls only cached pages are read."""
    raw: list[dict] = []
    per_query: Counter = Counter()
    calls = 0
    for level, what in QUERIES:
        for page in range(1, pages + 1):
            cached = (cache / f"{slug(what)}_p{page}.json").exists()
            allowed = fetch if cached or max_calls is None or calls < max_calls else None
            calls += bool(allowed and not cached)
            data = cached_page(cache, what, page, allowed)
            if not data:
                break
            results = data.get("results") or []
            raw += [to_raw(r, level, what) for r in results]
            per_query[what] += len(results)
            if len(results) < PER_PAGE:
                break
    return raw, per_query


ABOUT = """## Source
- Official Adzuna Jobs API, country `be`, fetched by `scripts/fetch_jobs.py` and cleaned by
  `backend/app/data/clean_vacancies.py` (#31). One query per role/level, up to {pages} pages of 50.
- No scraping. LinkedIn and Indeed are not used (their terms forbid scraping).
- Raw API pages are cached in `data/jobs/raw/` (gitignored); re-running the script uses the cache.
- Licence / terms: postings belong to the employers and are served by Adzuna under its API terms. Adzuna
  asks API users to credit it ("Jobs by Adzuna", with a link); the dashboard should show that. We keep the
  public URL and use the text only for this student project's matching and evaluation.
- Personal data: only public posting fields are kept (no recruiter fields). E-mails and phone numbers in
  the text are replaced by placeholders.

## Known biases and limits
- Adzuna returns a snippet of each ad (about 500 characters), not the full text. Cut snippets are kept
  and flagged `description_complete: false`, so matching knows the text is partial. The `url` links to
  the full ad. Skills that are only in the full ad are missed.
- Coverage is whatever Adzuna aggregates for Belgium: larger employers and agencies are over-represented,
  small Howest partner companies may be missing.
- Level comes from the title (intern / working student / junior / medior / senior), then the query.
  Medior and senior roles are dropped.
- Language detection and the city list are rules, not perfect. Skills come from a fixed vocabulary
  (`data/internships/skills_vocabulary.json`), so skills outside it are missed.
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pages", type=int, default=2, help="pages of 50 per query")
    parser.add_argument("--offline", action="store_true", help="use the cache only, never the API")
    parser.add_argument("--max-calls", type=int, default=None,
                        help="stop calling the API after N calls (the free test key allows 25)")
    args = parser.parse_args()

    fetch = None
    if not args.offline:
        load_dotenv(ROOT / ".env")
        app_id, app_key = os.getenv("ADZUNA_APP_ID"), os.getenv("ADZUNA_APP_KEY")
        if not (app_id and app_key):
            raise SystemExit("Set ADZUNA_APP_ID and ADZUNA_APP_KEY in .env, or run with --offline.")
        fetch = adzuna_fetcher(app_id, app_key)

    raw, per_query = collect(CACHE, args.pages, fetch, args.max_calls)
    if not raw:
        raise SystemExit(f"No postings: {CACHE} is empty. Run once without --offline.")
    records, steps = clean(raw, keep_incomplete=True)
    queries = "\n".join(f"| {q} | {per_query[q] if q in per_query else 'not fetched (call budget)'} |" for _, q in QUERIES)
    extra = f"\n## Raw results per query\n| Query | Results |\n|---|---|\n{queries}\n"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "postings.json").write_text(json.dumps(records, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "DATASHEET.md").write_text(
        datasheet(records, steps, "data/jobs/postings.json", ABOUT.format(pages=args.pages), extra),
        encoding="utf-8",
    )
    for step, n in steps:
        print(f"{n:6}  {step}")


if __name__ == "__main__":
    main()
