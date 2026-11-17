"""Download the raw public vacancy snapshot once (issue #31).

Sources are public job APIs, no scraping:
- Arbeitnow job board API (Europe, mostly Germany)
- Greenhouse and Lever public boards of companies that hire in Belgium

Descriptions are stored in full (no truncation). The raw file stays local
(data/internships/raw/ is git-ignored); clean_vacancies.py turns it into the
committed snapshot_clean.json and records the raw file's SHA-256.

Run: python -m app.data.fetch_vacancies   (from backend/)
"""

import json
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parents[3] / "data" / "internships" / "raw"
UA = {"User-Agent": "internagent/0.1 (Howest student project)"}
ARBEITNOW_PAGES = 30
# Companies with public boards that hire in Belgium. Missing boards are skipped.
GREENHOUSE = ["showpad", "collibra", "contentsquare", "bitpanda"]
LEVER = ["showpad", "collibra"]


def get_json(url: str):
    """GET a URL and parse JSON. Returns None on 404 or other HTTP errors."""
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError:
        return None


def fetch() -> list[dict]:
    jobs: list[dict] = []
    for page in range(1, ARBEITNOW_PAGES + 1):
        data = get_json(f"https://www.arbeitnow.com/api/job-board-api?page={page}")
        if not data or not data.get("data"):
            break
        jobs += [
            {"source": "arbeitnow", "source_id": j["slug"], "title": j["title"], "company": j["company_name"],
             "location": j["location"], "remote": bool(j["remote"]), "url": j["url"], "description_html": j["description"]}
            for j in data["data"]
        ]
        time.sleep(1)  # be polite to a free API
    for slug in GREENHOUSE:
        data = get_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true")
        for j in (data or {}).get("jobs", []):
            loc = (j.get("location") or {}).get("name", "")
            jobs.append({"source": "greenhouse", "source_id": str(j["id"]), "title": j["title"], "company": slug,
                         "location": loc, "remote": "remote" in loc.lower(), "url": j["absolute_url"],
                         "description_html": j.get("content", ""), "html_escaped": True})
    for slug in LEVER:
        for j in get_json(f"https://api.lever.co/v0/postings/{slug}?mode=json") or []:
            loc = (j.get("categories") or {}).get("location", "")
            jobs.append({"source": "lever", "source_id": j["id"], "title": j["text"], "company": slug,
                         "location": loc, "remote": "remote" in loc.lower(), "url": j["hostedUrl"],
                         "description_html": j.get("description", "") + " " + j.get("additional", "")})
    return jobs


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    jobs = fetch()
    out = RAW_DIR / f"vacancies_raw_{date.today():%Y%m%d}.json"
    out.write_text(json.dumps(jobs, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(jobs)} raw postings -> {out}")


if __name__ == "__main__":
    main()
