"""Turn the raw public vacancy snapshot into a clean, frozen dataset (issue #31).

Steps (each one logs how many postings it keeps):
  0. load      HTML -> plain text, whitespace normalised
  1. dedupe    exact normalised URL, then fuzzy (title, company) >= 92 within a company
  2. language  keep en / nl / fr (langdetect, fixed seed so runs are identical)
  3. location  keep Belgium, the Netherlands and remote-EU; everything else is excluded
  4. complete  drop descriptions that were cut (old snapshot: exactly 1,500 chars)
  5. privacy   remove e-mail addresses and phone numbers from the text
  6. map       Internship schema + skills from data/internships/skills_vocabulary.json
  7. relevant  keep postings with at least one tech skill (drops marketing, sales, finance ...)

Output: data/internships/snapshot_clean.json and data/internships/DATASHEET.md.
Run: python -m app.data.clean_vacancies [raw_file.json]   (from backend/)
"""

import hashlib
import html
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from langdetect import DetectorFactory, LangDetectException, detect
from rapidfuzz import fuzz

from app.models.schemas import Internship

DetectorFactory.seed = 0  # langdetect is random by default; this makes it deterministic

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data" / "internships"
KEEP_LANGS = {"en", "nl", "fr"}
FUZZY_MIN = 92
LEGACY_CUT = 1500  # the old fetch script cut every text at exactly this length

# City -> (country, region). Lower-case keys, matched as whole words in the location string.
CITIES = {
    "brussels": ("BE", "Brussels"), "brussel": ("BE", "Brussels"), "bruxelles": ("BE", "Brussels"),
    "antwerp": ("BE", "Flanders"), "antwerpen": ("BE", "Flanders"), "ghent": ("BE", "Flanders"),
    "gent": ("BE", "Flanders"), "kortrijk": ("BE", "Flanders"), "bruges": ("BE", "Flanders"),
    "brugge": ("BE", "Flanders"), "leuven": ("BE", "Flanders"), "mechelen": ("BE", "Flanders"),
    "hasselt": ("BE", "Flanders"), "genk": ("BE", "Flanders"), "roeselare": ("BE", "Flanders"),
    "liège": ("BE", "Wallonia"), "liege": ("BE", "Wallonia"), "namur": ("BE", "Wallonia"),
    "charleroi": ("BE", "Wallonia"), "mons": ("BE", "Wallonia"), "louvain-la-neuve": ("BE", "Wallonia"),
    "belgium": ("BE", ""), "belgië": ("BE", ""), "belgique": ("BE", ""),
    "amsterdam": ("NL", "Netherlands"), "rotterdam": ("NL", "Netherlands"), "utrecht": ("NL", "Netherlands"),
    "eindhoven": ("NL", "Netherlands"), "the hague": ("NL", "Netherlands"), "den haag": ("NL", "Netherlands"),
    "delft": ("NL", "Netherlands"), "groningen": ("NL", "Netherlands"), "netherlands": ("NL", "Netherlands"),
    "nederland": ("NL", "Netherlands"),
}
NON_EU = re.compile(r"\b(usa|united states|us|canada|india|pune|boston|chicago|new york|raleigh|singapore|apac)\b", re.IGNORECASE)
REMOTE = re.compile(r"\b(remote|homeoffice|home office|anywhere)\b", re.IGNORECASE)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?:\+|\b00|\b0)\d[\d\s()./-]{7,}\d")
GENDER = re.compile(r"\(?\b[mwfdx](?:\s*/\s*[mwfdx]){1,3}\b\)?", re.IGNORECASE)  # "(m/f/d)", "w/m/d" in German titles
SENTENCE = re.compile(r"(?<=[.!?;:])\s+")
NICE = re.compile(r"nice[ -]to[ -]have|bonus|is a plus|are a plus|preferred|pluspunt|een plus|un atout|un plus", re.IGNORECASE)


def to_text(raw_html: str, escaped: bool = False) -> str:
    """HTML (sometimes escaped twice, as Greenhouse does) -> one line of plain text."""
    s = html.unescape(raw_html or "") if escaped else (raw_html or "")
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def norm_url(url: str) -> str:
    p = urlsplit((url or "").strip().lower())
    return f"{p.netloc.removeprefix('www.')}{p.path.rstrip('/')}"


def dedupe(jobs: list[dict]) -> list[dict]:
    """Exact URL first, then fuzzy title match inside the same company."""
    seen, by_url = set(), []
    for j in sorted(jobs, key=lambda j: norm_url(j["url"])):
        key = norm_url(j["url"])
        if key not in seen:
            seen.add(key)
            by_url.append(j)
    kept: list[dict] = []
    per_company: dict[str, list[str]] = {}
    # ponytail: pairwise compare within one company only; fine for a few thousand postings
    for j in by_url:
        company = j["company"].strip().lower()
        title = f"{GENDER.sub('', j['title'])} | {company}".lower()
        if any(fuzz.token_sort_ratio(title, t) >= FUZZY_MIN for t in per_company.get(company, [])):
            continue
        per_company.setdefault(company, []).append(title)
        kept.append(j)
    return kept


def language(j: dict) -> str:
    try:
        return detect(f"{j['title']}. {j['text'][:2000]}")
    except LangDetectException:
        return "unknown"


def place(j: dict) -> tuple[str, str] | None:
    """(country, region) for postings we keep, None for everything else."""
    loc = j["location"].lower()
    for city, (country, region) in CITIES.items():
        if re.search(rf"(?<![\w-]){re.escape(city)}(?![\w-])", loc):
            return country, region or "Belgium"
    if (j.get("remote") or REMOTE.search(loc)) and not NON_EU.search(loc):
        return "EU", "Remote (EU)"
    return None


def scrub(text: str) -> str:
    text = EMAIL.sub("[email removed]", text)
    return PHONE.sub(lambda m: "[phone removed]" if len(re.sub(r"\D", "", m.group())) >= 9 else m.group(), text)


def load_vocab() -> tuple[dict[str, re.Pattern], dict[str, str]]:
    vocab = json.loads((DATA / "skills_vocabulary.json").read_text(encoding="utf-8"))
    vocab.pop("_about", None)
    return {
        name: re.compile("|".join(rf"(?<![\w.+#-]){re.escape(a)}(?![\w+#-])" for a in v["aliases"]), re.IGNORECASE)
        for name, v in vocab.items()
    }, {name: v["category"] for name, v in vocab.items()}


def skills(text: str, patterns: dict[str, re.Pattern]) -> tuple[list[str], list[str]]:
    """Skills in a sentence with a 'nice to have / is a plus' marker are nice-to-have, the rest are required."""
    sentences = SENTENCE.split(text)
    head = " ".join(s for s in sentences if not NICE.search(s))
    tail = " ".join(s for s in sentences if NICE.search(s))
    required = sorted(s for s, p in patterns.items() if p.search(head))
    nice = sorted(s for s, p in patterns.items() if s not in required and p.search(tail))
    return required, nice


def to_record(j: dict, patterns, categories) -> dict:
    required, nice = skills(j["text"], patterns)
    domains = Counter(categories[s] for s in required + nice)
    rec = Internship(
        id=f"snap-{j['source']}-{hashlib.sha1(norm_url(j['url']).encode()).hexdigest()[:10]}",
        title=j["title"].strip(), company=j["company"].strip(), location=j["location"].strip() or j["region"],
        description=j["text"], required_skills=required, nice_to_have_skills=nice,
        domain=domains.most_common(1)[0][0] if domains else None, url=j["url"], country=j["country"],
    ).model_dump(mode="json")
    # Extra fields for the datasheet and filters; Internship ignores them when loading.
    rec.update(language=j["language"], region=j["region"], source=j["source"], description_complete=True)
    return rec


def clean(raw: list[dict]) -> tuple[list[dict], list[tuple[str, int]]]:
    """Run all steps; return the records and (step, count) pairs for the datasheet."""
    steps = [("raw postings", len(raw))]
    jobs = [{**j, "text": to_text(j.get("description_html", j.get("text", "")), j.get("html_escaped", False))}
            for j in raw]
    jobs = [j for j in jobs if j["title"].strip() and j["text"]]
    steps.append(("0. non-empty title and text", len(jobs)))
    jobs = dedupe(jobs)
    steps.append(("1. after dedupe (URL + fuzzy title/company)", len(jobs)))
    for j in jobs:
        j["language"] = language(j)
    jobs = [j for j in jobs if j["language"] in KEEP_LANGS]
    steps.append(("2. language en / nl / fr", len(jobs)))
    kept = []
    for j in jobs:
        where = place(j)
        if where:
            j["country"], j["region"] = where
            kept.append(j)
    steps.append(("3. Belgium, Netherlands or remote-EU", len(kept)))
    kept = [j for j in kept if j.get("description_complete", True) and len(j["text"]) != LEGACY_CUT]
    steps.append(("4. complete descriptions (no cut text)", len(kept)))
    for j in kept:
        j["text"] = scrub(j["text"])
    steps.append(("5. e-mails and phone numbers removed", len(kept)))
    patterns, categories = load_vocab()
    records = sorted((to_record(j, patterns, categories) for j in kept), key=lambda r: r["id"])
    steps.append(("6. mapped to Internship schema", len(records)))
    records = [r for r in records if r["required_skills"] or r["nice_to_have_skills"]]
    steps.append(("7. at least one tech skill from the vocabulary", len(records)))
    return records, steps


def datasheet(records: list[dict], steps, raw_path: Path, raw_sha: str) -> str:
    def table(counter: Counter) -> str:
        return "\n".join(f"| {k} | {v} |" for k, v in counter.most_common())

    rows = "\n".join(f"| {s} | {n} |" for s, n in steps)
    return f"""# Datasheet: snapshot_clean.json

Generated by `backend/app/data/clean_vacancies.py` on {date.today():%Y-%m-%d}. Do not edit by hand; re-run the script.

## Source
- Arbeitnow public job board API (Europe, mostly Germany) and the public Greenhouse boards of companies that hire in
  Belgium (`backend/app/data/fetch_vacancies.py`). Public APIs meant for job listings, no scraping, no login.
- Raw file: `{raw_path.name}` (not in git, re-create with the fetch script), SHA-256 `{raw_sha}`.
- Licence / ToS: postings belong to the employers. We keep the public URL and use the text only for this student
  project's matching and evaluation. No redistribution beyond this repo.

## Counts per step
| Step | Postings |
|---|---|
{rows}

## Language
| Language | Postings |
|---|---|
{table(Counter(r['language'] for r in records))}

## Country / region
| Region | Postings |
|---|---|
{table(Counter(f"{r['country']} / {r['region']}" for r in records))}

## Domain (from the skill vocabulary)
| Domain | Postings |
|---|---|
{table(Counter(r['domain'] or 'none' for r in records))}

## Known biases and limits
- The raw sources are mostly German and international tech companies, so Belgian postings are rare. The curated
  Belgian set (#4) fills that gap.
- Most postings are for experienced engineers, not interns. The matching score handles level; this set is not
  filtered on it.
- Language detection and the city list are rules, not perfect. Remote postings are kept as "Remote (EU)" when the
  location names no non-EU place.
- Skills are matched from a fixed vocabulary (`skills_vocabulary.json`), so skills outside it are missed.
- E-mails and phone numbers are replaced by placeholders; names of recruiters can still appear in the text.
"""


def main() -> None:
    raw_path = Path(sys.argv[1]) if len(sys.argv) > 1 else max((DATA / "raw").glob("vacancies_raw_*.json"))
    raw_bytes = raw_path.read_bytes()
    records, steps = clean(json.loads(raw_bytes))
    (DATA / "snapshot_clean.json").write_text(json.dumps(records, ensure_ascii=False, indent=1), encoding="utf-8")
    (DATA / "DATASHEET.md").write_text(
        datasheet(records, steps, raw_path, hashlib.sha256(raw_bytes).hexdigest()), encoding="utf-8")
    for s, n in steps:
        print(f"{n:6}  {s}")


if __name__ == "__main__":
    main()
