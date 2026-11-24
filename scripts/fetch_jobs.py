"""Fetch Belgian internships and junior roles from two job APIs (#4), then clean them (#31).

Sources: the official Adzuna Jobs API (https://developer.adzuna.com/) and the official Jooble
API (https://jooble.org/api/about), country `be` by default.
No LinkedIn or Indeed scraping: their terms forbid it.

Keys in .env: ADZUNA_APP_ID + ADZUNA_APP_KEY and/or JOOBLE_API_KEY (the Jooble key is per
country: request it on be.jooble.org). A source without a key is read from the cache only.
Raw API pages are cached in data/jobs/raw/<country>/ (gitignored). A cached page is never
fetched again, so re-runs, tests and the demo work offline. Delete the folder to refetch.

Writes data/jobs/postings.json and data/jobs/DATASHEET.md.
Run: python scripts/fetch_jobs.py [--country be] [--max-calls 25] [--jooble-max-calls 90] [--offline]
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
API = "https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"
# Adzuna country code -> name. Only countries the cleaner keeps (Belgium and the Netherlands).
COUNTRIES = {"be": "Belgium", "nl": "Netherlands"}
PER_PAGE = 50  # Adzuna maximum
SNIPPET_LEN = 480
PAUSE_SECONDS = 2.5  # stays under the free tier's per-minute limit

# (level the query looks for, Adzuna `what` search words, pages of 50 to fetch).
# The cache file is named after the words, so changing a query refetches it.
# Dutch and French words are there so the set has nl/fr postings (needed for #23).
# A new Adzuna key only gets 25 test calls: page 2 is only asked where page 1 was full.
QUERIES = [
    ("intern", "internship", 2),
    ("intern", "intern developer", 1),
    ("intern", "intern data", 1),
    ("intern", "stage developer", 2),
    ("intern", "stage data", 1),
    ("intern", "stage informatica", 1),
    ("intern", "stage informatique", 1),
    ("intern", "stagiair", 1),
    ("intern", "afstudeerstage", 1),
    ("working_student", "jobstudent IT", 1),
    ("junior", "junior developer", 2),
    ("junior", "junior software engineer", 1),
    ("junior", "junior python", 1),
    ("junior", "junior data", 2),
    ("junior", "junior data analyst", 1),
    ("junior", "junior AI", 2),
    ("junior", "junior machine learning", 1),
    ("junior", "junior web developer", 1),
    ("junior", "junior frontend", 1),
    ("junior", "junior cloud", 1),
    ("junior", "junior devops", 1),
    ("junior", "junior UX designer", 1),
    ("junior", "junior game developer", 1),
    ("junior", "junior embedded", 1),
    ("junior", "graduate IT", 1),
    ("junior", "starter IT", 1),
]
MAX_CALLS = 25

# Jooble: free key, 100 requests a day. It matches loosely ("junior developer" also returns
# "Business Developer"), so more pages per query and a stricter level rule (see jooble_to_raw).
JOOBLE_API = "https://{country}.jooble.org/api/{key}"
JOOBLE_PAGES = 3
JOOBLE_MAX_CALLS = 90

Fetcher = Callable[[str, int], dict | None]


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def budgeted(send: Callable[[str, int], httpx.Response], name: str, max_calls: int) -> Fetcher:
    """Fetch one page. Returns None once the call budget is used up or the API answers with an error."""
    last = 0.0
    calls = 0

    def fetch(what: str, page: int) -> dict | None:
        nonlocal last, calls
        if calls >= max_calls:
            return None
        wait = PAUSE_SECONDS - (time.monotonic() - last)
        if last and wait > 0:
            time.sleep(wait)
        response = send(what, page)
        last = time.monotonic()
        calls += 1
        if response.status_code != 200:
            # Do not print response.url: it contains the key.
            print(f"{name} returned HTTP {response.status_code} for '{what}' page {page}; stopping.")
            calls = max_calls
            return None
        return response.json()

    return fetch


def adzuna_fetcher(app_id: str, app_key: str, max_calls: int = MAX_CALLS, country: str = "be") -> Fetcher:
    client = httpx.Client(timeout=30)
    auth = {"app_id": app_id, "app_key": app_key, "results_per_page": PER_PAGE}
    return budgeted(
        lambda what, page: client.get(API.format(country=country, page=page), params={**auth, "what": what}),
        "Adzuna", max_calls)


def jooble_fetcher(key: str, max_calls: int = JOOBLE_MAX_CALLS, country: str = "be") -> Fetcher:
    client = httpx.Client(timeout=30)
    url = JOOBLE_API.format(country=country, key=key)
    return budgeted(
        lambda what, page: client.post(url, json={
            "keywords": what, "location": "", "page": str(page), "ResultOnPage": str(PER_PAGE)}),
        "Jooble", max_calls)


def cached_page(cache: Path, what: str, page: int, fetch: Fetcher | None) -> dict | None:
    """The page from the cache, else from the API (and cached). None when it is in neither."""
    path = cache / f"{slug(what)}_p{page}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    data = fetch(what, page) if fetch else None
    if data is None:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def to_raw(result: dict, level: str, query: str, country: str = "be") -> dict:
    """One Adzuna result -> the cleaner's input format. Only public posting fields, no contact data."""
    text = result.get("description") or ""
    name = COUNTRIES[country]
    place = (result.get("location") or {}).get("display_name") or name
    named = any(word in place.lower() for word in ("belg", "nederland", "netherlands"))
    return {
        "source": "adzuna",
        "id": f"adzuna-{result['id']}",
        "title": result.get("title") or "",
        "company": (result.get("company") or {}).get("display_name") or "Unknown company",
        # Every result of a country endpoint is in that country; the suffix lets the cleaner
        # set `country` from it.
        "location": place if named else f"{place}, {name}",
        "city": place.split(",")[0].strip(),
        "text": text,
        "url": (result.get("redirect_url") or "").split("?")[0],  # drop tracking params (they carry the app id)
        "date": (result.get("created") or "")[:10],
        "level": level,
        "query": query,
        # The API returns a snippet of about 500 chars, not the full ad. Treat an ellipsis or a
        # snippet near that length as cut. ponytail: length heuristic, check against real pages.
        "description_complete": not (text.rstrip().endswith(("…", "...")) or len(text) >= SNIPPET_LEN),
    }


def jooble_to_raw(job: dict, level: str, query: str, country: str = "be") -> dict:
    """One Jooble job -> the cleaner's input format. Only public posting fields, no contact data."""
    name = COUNTRIES[country]
    place = (job.get("location") or "").strip()  # "3730 Hoeselt", "Bruxelles"
    return {
        "source": "jooble",
        "id": "jooble-" + str(job["id"]).replace("-", "n"),  # ids can be negative numbers
        "title": job.get("title") or "",
        "company": job.get("company") or "Unknown company",
        "location": f"{place}, {name}" if place else name,
        "city": re.sub(r"^\d{4}\s+", "", place) or name,
        "text": job.get("snippet") or "",
        "url": job.get("link") or "",
        "date": (job.get("updated") or "")[:10],
        # No fallback to the level of the query: Jooble's matching is loose, so a posting only
        # counts as intern or junior when its own title or text says so.
        "level": "",
        "query": query,
        "description_complete": False,  # always a snippet of about 300 characters
    }


def collect(cache: Path, fetch: Fetcher | None, country: str = "be", *,
            mapper: Callable[..., dict] = to_raw, key: str = "results",
            pages: int | None = None) -> tuple[list[dict], Counter]:
    """All cached or fetched pages of one source. `key` is the list of postings in an API page."""
    raw: list[dict] = []
    per_query: Counter = Counter()
    for level, what, query_pages in QUERIES:
        for page in range(1, (pages or query_pages) + 1):
            data = cached_page(cache, what, page, fetch)
            if not data:
                break
            results = data.get(key) or []
            raw += [mapper(r, level, what, country) for r in results]
            per_query[what] += len(results)
            if len(results) < PER_PAGE:
                break
    return raw, per_query


ABOUT = """## Source
- Two official job APIs, country `{country}`, fetched by `scripts/fetch_jobs.py` and cleaned by
  `backend/app/data/clean_vacancies.py` (#31): the Adzuna Jobs API and the Jooble API. The same
  {n} queries (level word + role word) go to both, in pages of 50.
- Budgets: a new Adzuna key gets 25 test calls in total; a free Jooble key gets 100 requests a day.
- No scraping. LinkedIn and Indeed are not used (their terms forbid scraping).
- Raw API pages are cached in `data/jobs/raw/{country}/` (gitignored); re-running the script uses the cache.
- Licence / terms: postings belong to the employers and are served by Adzuna and Jooble under their API
  terms. Adzuna asks API users to credit it ("Jobs by Adzuna", with a link); the dashboard should show
  that. Each `url` goes to the ad on the source's own site. We use the text only for this student
  project's matching and evaluation.
- Personal data: only public posting fields are kept (no recruiter fields). E-mails and phone numbers in
  the text are replaced by placeholders.

## Known biases and limits
- Both APIs return a snippet of each ad (Adzuna about 500 characters, Jooble about 300), not the full
  text. Snippets are kept and flagged `description_complete: false`, so matching knows the text is
  partial. The `url` links to the full ad. Skills that are only in the full ad are missed.
- Coverage is whatever the two aggregators have for Belgium: larger employers, job boards and agencies
  are over-represented, small Howest partner companies may be missing. The same ad can reach us through
  both; duplicates are removed by URL and by (title, company).
- Level comes from the title (intern / working student / junior / medior / senior), then the first part
  of the text. Adzuna postings fall back to the level of the query that found them; Jooble postings do
  not, because Jooble matches loosely. Medior and senior roles are dropped.
- Language detection and the city list are rules, not perfect. Skills come from a fixed vocabulary
  (`data/internships/skills_vocabulary.json`), so skills outside it are missed.
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--offline", action="store_true", help="use the cache only, never the APIs")
    parser.add_argument("--max-calls", type=int, default=MAX_CALLS,
                        help="stop calling Adzuna after N calls (a new Adzuna key allows 25 in total)")
    parser.add_argument("--jooble-max-calls", type=int, default=JOOBLE_MAX_CALLS,
                        help="stop calling Jooble after N calls (a free key allows 100 a day)")
    parser.add_argument("--country", choices=sorted(COUNTRIES), default="be", help="country code")
    args = parser.parse_args()
    # Belgium is the product catalog; another country gets its own files next to it.
    suffix = "" if args.country == "be" else f"_{args.country}"
    cache, out_name = CACHE / args.country, f"postings{suffix}.json"

    adzuna = jooble = None
    if not args.offline:
        load_dotenv(ROOT / ".env")
        app_id, app_key, jooble_key = (os.getenv(k) for k in ("ADZUNA_APP_ID", "ADZUNA_APP_KEY", "JOOBLE_API_KEY"))
        if app_id and app_key:
            adzuna = adzuna_fetcher(app_id, app_key, args.max_calls, args.country)
        if jooble_key:
            jooble = jooble_fetcher(jooble_key, args.jooble_max_calls, args.country)
        if not (adzuna or jooble):
            raise SystemExit("Set ADZUNA_APP_ID + ADZUNA_APP_KEY or JOOBLE_API_KEY in .env, or run with --offline.")

    raw_a, per_a = collect(cache, adzuna, args.country)
    raw_j, per_j = collect(cache / "jooble", jooble, args.country,
                           mapper=jooble_to_raw, key="jobs", pages=JOOBLE_PAGES)
    raw = raw_a + raw_j
    if not raw:
        raise SystemExit(f"No postings: {cache} is empty. Run once without --offline.")
    records, steps = clean(raw, keep_incomplete=True)
    steps = [(f"raw results: Adzuna {len(raw_a)}, Jooble {len(raw_j)}", len(raw)), *steps[1:]]
    kept = Counter(r["source"] for r in records)
    queries = "\n".join(f"| {what} | {per_a[what]} | {per_j[what]} |" for _, what, _ in QUERIES)
    extra = ("\n## Postings kept per source\n| Source | Postings |\n|---|---|\n"
             + "\n".join(f"| {name} | {n} |" for name, n in kept.most_common())
             + f"\n\n## Raw results per query\n| Query | Adzuna | Jooble |\n|---|---|---|\n{queries}\n")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / out_name).write_text(json.dumps(records, ensure_ascii=False, indent=1), encoding="utf-8")
    about = ABOUT.format(n=len(QUERIES), country=args.country)
    (OUT / f"DATASHEET{suffix}.md").write_text(
        datasheet(records, steps, f"data/jobs/{out_name}", about, extra), encoding="utf-8")
    for step, n in steps:
        print(f"{n:6}  {step}")
    print("kept per source:", dict(kept))


if __name__ == "__main__":
    main()
