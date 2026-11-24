"""Turn raw vacancy postings into a clean, frozen dataset (issue #31).

Used by scripts/fetch_jobs.py on the Adzuna output (#4). First written for the old
Arbeitnow/Greenhouse snapshot in PR #38; that snapshot is not the catalog any more.

Steps (each one logs how many postings it keeps):
  0. load      HTML -> plain text, whitespace normalised
  1. dedupe    exact normalised URL, then fuzzy (title, company) >= 92 within a company
  2. language  keep en / nl / fr (langdetect, fixed seed so runs are identical)
  3. location  keep Belgium, the Netherlands and remote-EU; everything else is excluded
  4. complete  drop cut descriptions, or keep them flagged (description_complete=False)
  5. privacy   remove e-mail addresses and phone numbers from the text
  6. map       Internship schema + skills from data/internships/skills_vocabulary.json
  7. relevant  keep postings with a tech skill in the text or a tech role in the title
               (drops marketing, sales, finance ...)
  8. level     keep intern / working student / junior; drop medior and senior

Input dicts need title, company, location, url, source and text (or description_html).
Optional: id (stable source id), description_complete, remote, and the PASSTHROUGH keys.
"""

import hashlib
import html
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from langdetect import DetectorFactory, LangDetectException, detect
from rapidfuzz import fuzz

from app.models.schemas import Internship

DetectorFactory.seed = 0  # langdetect is random by default; this makes it deterministic

ROOT = Path(__file__).resolve().parents[3]
VOCAB = ROOT / "data" / "internships" / "skills_vocabulary.json"
KEEP_LANGS = {"en", "nl", "fr"}
KEEP_LEVELS = {"intern", "working_student", "junior"}
FUZZY_MIN = 92
PASSTHROUGH = ("query",)  # copied from the raw posting into the record when present

# City -> (country, region). Lower-case keys, matched as whole words in the location string.
CITIES = {
    "brussels": ("BE", "Brussels"), "brussel": ("BE", "Brussels"), "bruxelles": ("BE", "Brussels"),
    "antwerp": ("BE", "Flanders"), "antwerpen": ("BE", "Flanders"), "ghent": ("BE", "Flanders"),
    "gent": ("BE", "Flanders"), "kortrijk": ("BE", "Flanders"), "bruges": ("BE", "Flanders"),
    "brugge": ("BE", "Flanders"), "leuven": ("BE", "Flanders"), "mechelen": ("BE", "Flanders"),
    "hasselt": ("BE", "Flanders"), "genk": ("BE", "Flanders"), "roeselare": ("BE", "Flanders"),
    "liège": ("BE", "Wallonia"), "liege": ("BE", "Wallonia"), "namur": ("BE", "Wallonia"),
    "charleroi": ("BE", "Wallonia"), "mons": ("BE", "Wallonia"), "louvain-la-neuve": ("BE", "Wallonia"),
    "gand": ("BE", "Flanders"), "anvers": ("BE", "Flanders"), "courtrai": ("BE", "Flanders"),
    "louvain": ("BE", "Flanders"), "malines": ("BE", "Flanders"), "ostend": ("BE", "Flanders"),
    "oostende": ("BE", "Flanders"), "aalst": ("BE", "Flanders"), "sint-niklaas": ("BE", "Flanders"),
    "zaventem": ("BE", "Flanders"), "diegem": ("BE", "Flanders"), "wavre": ("BE", "Wallonia"),
    "belgium": ("BE", ""), "belgië": ("BE", ""), "belgique": ("BE", ""),
    "amsterdam": ("NL", "Netherlands"), "rotterdam": ("NL", "Netherlands"), "utrecht": ("NL", "Netherlands"),
    "eindhoven": ("NL", "Netherlands"), "the hague": ("NL", "Netherlands"), "den haag": ("NL", "Netherlands"),
    "delft": ("NL", "Netherlands"), "groningen": ("NL", "Netherlands"), "netherlands": ("NL", "Netherlands"),
    "nederland": ("NL", "Netherlands"),
}
# One name per city, so the city filter does not split "Gand" and "Gent" (Jooble answers in French).
CITY_NAMES = {
    "Gand": "Gent", "Anvers": "Antwerpen", "Louvain": "Leuven", "Malines": "Mechelen", "Bruges": "Brugge",
    "Courtrai": "Kortrijk", "Lierre": "Lier", "Ostende": "Oostende", "Alost": "Aalst", "Bruxelles": "Brussel",
    "Brussels": "Brussel", "Ghent": "Gent", "Antwerp": "Antwerpen", "Belgique": "België", "Belgium": "België",
}
NON_EU = re.compile(r"\b(usa|united states|us|canada|india|pune|boston|chicago|new york|raleigh|singapore|apac)\b", re.IGNORECASE)
REMOTE = re.compile(r"\b(remote|homeoffice|home office|anywhere)\b", re.IGNORECASE)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?:\+|\b00|\b0)\d[\d\s()./-]{7,}\d")
GENDER = re.compile(r"\(?\b[mwfdx](?:\s*/\s*[mwfdx]){1,3}\b\)?", re.IGNORECASE)  # "(m/f/d)", "w/m/d" in German titles
SENTENCE = re.compile(r"(?<=[.!?;:])\s+")
# Level from the title first. Order matters: "Junior Data Manager" is junior, "Lead Developer" senior.
LEVELS = [
    ("working_student", re.compile(r"werkstudent|working student|student ?job|jobstudent|job étudiant", re.I)),
    ("intern", re.compile(r"\b(intern(ship)?|stage|stagiai?re?|trainee(ship)?|afstudeer\w*)\b", re.I)),
    ("junior", re.compile(r"\b(junior|jr\.?|graduate|starter|entry[- ]level|schoolverlater)\b", re.I)),
    ("medior", re.compile(r"\b(medior|mid[- ]level|experienced|ervaren|expérimentée?)\b", re.I)),
    ("senior", re.compile(r"\b(senior|sr\.?|lead|principal|head of|staff|architect|manager|expert)\b", re.I)),
]
# Tech role in the title -> domain. Fallback for short texts (API snippets) that name no skill.
# ponytail: keyword rules; "Business Developer" and recruiters are excluded by NOT_TECH. Swap for a
# classifier if the labels in evaluation/matching show too many misses.
ROLES = {
    "ai_ml": re.compile(r"\b(AI|ML|LLM|machine learning|artificial intelligence|computer vision|NLP)\b", re.I),
    "data": re.compile(r"\bdata\b|business intelligence|\bBI\b|analytics", re.I),
    "web": re.compile(r"front[- ]?end|web ?(developer|ontwikkelaar|développeur)|webdesign", re.I),
    "cloud_devops": re.compile(r"devops|cloud|sysadmin|system (engineer|administrator)|systeembeheer|network engineer"
                               r"|netwerk|cyber|security|infrastructure", re.I),
    "creative_xr": re.compile(r"\b(UX|UI|XR|VR|AR|3D)\b|game|unity|unreal|motion design", re.I),
    "embedded": re.compile(r"embedded|firmware|\bIoT\b|robot|\bPLC\b|automation engineer|mechatron", re.I),
    "software": re.compile(r"developer|ontwikkelaar|développeur|software|programmeur|full[- ]?stack|back[- ]?end"
                           r"|\.net\b|\bjava\b|python|\bICT\b|\bIT\b|informatic|test (engineer|automation)|\bQA\b", re.I),
}
NOT_TECH = re.compile(r"business develop|(project|product) developer|real estate|recruit|recrut|community manager|sales|verkoop|vente|marketing|account (manager|executive)|trainer"
                      r"|finance|legal|\bHR\b|customer (support|success)|procurement|talent acquisition", re.I)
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


def level(j: dict) -> str:
    """Level from the title. Fallbacks: the first 300 chars of text (not for senior words such as
    "you will lead", which are common in junior ads), then the level of the query that found it."""
    for name, pattern in LEVELS:
        if pattern.search(j["title"]):
            return name
    for name, pattern in LEVELS[:4]:
        if pattern.search(j["text"][:300]):
            return name
    return j.get("level") or "unknown"


def role_domain(title: str) -> str | None:
    """Domain of a tech role named in the title, None for non-tech titles."""
    if NOT_TECH.search(title):
        return None
    return next((domain for domain, pattern in ROLES.items() if pattern.search(title)), None)


def load_vocab() -> tuple[dict[str, re.Pattern], dict[str, str]]:
    vocab = json.loads(VOCAB.read_text(encoding="utf-8"))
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
        id=j.get("id") or f"snap-{j['source']}-{hashlib.sha1(norm_url(j['url']).encode()).hexdigest()[:10]}",
        title=j["title"].strip(), company=j["company"].strip(), location=j["location"].strip() or j["region"],
        description=j["text"], required_skills=required, nice_to_have_skills=nice,
        domain=domains.most_common(1)[0][0] if domains else role_domain(j["title"]),
        url=j["url"], country=j["country"],
    ).model_dump(mode="json")
    # Fields of the matching Posting model (data/jobs/schema.json): type, requirements, city, date, source.
    # intern and working_student are both "internship" there; `level` keeps the finer value.
    rec.update(type="junior" if j["level"] == "junior" else "internship", requirements=required,
               city=CITY_NAMES.get(j.get("city") or "", j.get("city") or j["region"]), date=j.get("date") or "", source=j["source"])
    # Extra fields for the datasheet and filters; both models ignore them when loading.
    rec.update(language=j["language"], region=j["region"], description_complete=j["complete"],
               level=j["level"], **{k: j[k] for k in PASSTHROUGH if j.get(k)})
    return rec


def clean(raw: list[dict], keep_incomplete: bool = False) -> tuple[list[dict], list[tuple[str, int]]]:
    """Run all steps; return the records and (step, count) pairs for the datasheet.

    keep_incomplete=True keeps cut descriptions with description_complete=False instead of dropping
    them. Adzuna only returns a snippet, so the Adzuna run needs it (see the datasheet).
    """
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
    for j in kept:
        j["complete"] = bool(j.get("description_complete", True))
    if keep_incomplete:
        steps.append((f"4. cut descriptions kept and flagged ({sum(not j['complete'] for j in kept)})", len(kept)))
    else:
        kept = [j for j in kept if j["complete"]]
        steps.append(("4. complete descriptions (no cut text)", len(kept)))
    for j in kept:
        j["text"] = scrub(j["text"])
    steps.append(("5. e-mails and phone numbers removed", len(kept)))
    patterns, categories = load_vocab()
    for j in kept:
        j["level"] = level(j)
    records = sorted((to_record(j, patterns, categories) for j in kept), key=lambda r: r["id"])
    steps.append(("6. mapped to Internship schema", len(records)))
    records = [r for r in records
               if (r["required_skills"] or r["nice_to_have_skills"]) and not NOT_TECH.search(r["title"])
               or role_domain(r["title"])]
    steps.append(("7. tech skill in the text or tech role in the title", len(records)))
    records = [r for r in records if r["level"] in KEEP_LEVELS]
    steps.append(("8. intern, working student or junior", len(records)))
    return records, steps


def datasheet(records: list[dict], steps, title: str, about: str, extra: str = "") -> str:
    """Markdown datasheet: the caller's source/bias text, then counts that are computed, never typed."""
    def table(head: str, counter: Counter) -> str:
        rows = "\n".join(f"| {k} | {v} |" for k, v in counter.most_common())
        return f"| {head} | Postings |\n|---|---|\n{rows}"

    rows = "\n".join(f"| {s} | {n} |" for s, n in steps)
    sections = [
        ("Language", table("Language", Counter(r["language"] for r in records))),
        ("Type and level", table("Type / level", Counter(f"{r['type']} / {r['level']}" for r in records))),
        ("Country / region", table("Region", Counter(f"{r['country']} / {r['region']}" for r in records))),
        ("City", table("City", Counter(r["city"] for r in records))),
        ("Domain (from the skill vocabulary)", table("Domain", Counter(r["domain"] or "none" for r in records))),
    ]
    body = "\n\n".join(f"## {h}\n{t}" for h, t in sections)
    return f"""# Datasheet: {title}

Generated on {date.today():%Y-%m-%d}. Do not edit by hand; re-run the script.

{about.strip()}

## Counts per step
| Step | Postings |
|---|---|
{rows}

{body}
{extra}"""
