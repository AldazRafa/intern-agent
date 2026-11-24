"""Fetch the public Howest ECTS sheets for CTAI (English), 2025-26.

Source: https://app.howest.be/bamaflex/ectssearch.aspx (no login).
The search page is ASP.NET. One form postback selects the programme and a
traject. Each course is then read from the sheet URL the result link points
to (BMFUIDetailxOLOD.aspx). Raw HTML is cached under data/ects_cache/, which
is gitignored. One request per second. Re-running uses the cache.

Writes mcp_servers/leho/data/ctai_courses.json. That file is public catalog
data, not a student record.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "ects_cache"
OUT = ROOT / "mcp_servers" / "leho" / "data" / "ctai_courses.json"

SEARCH = "https://app.howest.be/bamaflex/ectssearch.aspx"
PROGRAMME = "Bachelor of Creative Technologies and Artificial Intelligence - MCT ENG"
YEAR = "2025-26"
LANGUAGE = "2"  # English, the value of dropdownlistLanguage
USER_AGENT = "InternAgent (Howest CTAI school project; public ECTS catalog)"
PAUSE_SECONDS = 1.0

YEAR_STAGES = {"1ba": {1, 2}, "2ba": {3, 4}, "3ba": {5, 6}}


class Catalog:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self._last = 0.0

    def html(self, name: str, url: str, data: dict | None = None) -> str:
        path = CACHE / name
        if path.exists():
            return path.read_text(encoding="utf-8")
        wait = PAUSE_SECONDS - (time.monotonic() - self._last)
        if self._last and wait > 0:
            time.sleep(wait)
        response = self.session.post(url, data=data, timeout=60) if data else self.session.get(url, timeout=60)
        self._last = time.monotonic()
        response.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(response.text, encoding="utf-8")
        return response.text


def hidden(soup: BeautifulSoup) -> dict[str, str]:
    return {tag["name"]: tag.get("value", "") for tag in soup.select("input[type=hidden][name]")}


def option_value(soup: BeautifulSoup, select_name: str, label: str) -> str:
    select = soup.find("select", {"name": select_name})
    for option in select.find_all("option"):
        if option.get_text(" ", strip=True) == label:
            return option["value"]
    raise SystemExit(f"No option {label!r} in {select_name}.")


def selected(soup: BeautifulSoup, select_name: str) -> str:
    option = soup.find("select", {"name": select_name}).find("option", selected=True)
    return option["value"]


def year_of(label: str) -> str | None:
    first = label.strip().lower().split(" ", 1)[0]
    return first if first in YEAR_STAGES else None


def trajects(soup: BeautifulSoup) -> list[tuple[str, str, str]]:
    rows = []
    for option in soup.find("select", {"name": "dropdownlistTrajecten"}).find_all("option"):
        label = option.get_text(" ", strip=True)
        year = year_of(label)
        if year and option.get("value"):
            rows.append((option["value"], label, year))
    return rows


def module_links(soup: BeautifulSoup) -> list[tuple[str, str]]:
    found = []
    for link in soup.select("a[href*='BMFUIDetailxOLOD']"):
        module_id = parse_qs(urlparse(link["href"]).query).get("a", [""])[0]
        if module_id:
            found.append((module_id, link.get_text(" ", strip=True)))
    return found


def sheet_url(module_id: str) -> str:
    query = urlencode({"a": module_id, "b": "5", "c": LANGUAGE})
    return f"https://bamaflexweb.howest.be/bamaflexweb/BMFUIDetailxOLOD.aspx?{query}"


def text_of(node) -> str:
    return re.sub(r"\s+", " ", node.get_text(" ", strip=True)).strip()


def section_card(soup: BeautifulSoup, title: str):
    for heading in soup.find_all("h4"):
        if text_of(heading) == title:
            return heading.find_next("div", class_="card")
    return None


def content_of(soup: BeautifulSoup) -> str:
    card = section_card(soup, "Content")
    if card is None:
        return ""
    parts = [text_of(item) for item in card.find_all("li")]
    for paragraph in card.find_all("p"):
        line = text_of(paragraph)
        folded = line.casefold()
        if "howest framework" in folded:
            continue
        cut = folded.find("subject to possible modifications")
        if cut >= 0:
            line = line[:cut]
        line = line.strip(" .")
        if line:
            parts.append(line)
    return " ".join(part for part in parts if part)


def outcomes_of(soup: BeautifulSoup) -> list[dict[str, str]]:
    card = section_card(soup, "Learning outcomes")
    if card is None:
        return []
    rows = []
    seen = set()
    for table in card.find_all("table"):
        cells = table.find_all("td")
        if len(cells) < 2:
            continue
        code, description = text_of(cells[0]), text_of(cells[1])
        if code and description and code not in seen:
            seen.add(code)
            rows.append({"code": code, "description": description})
    return rows


def semester_of(html: str, year: str) -> str:
    stages = [int(value) for value in re.findall(r"programme stage <b>(\d+)</b>", html)]
    matched = [stage for stage in stages if stage in YEAR_STAGES[year]] or stages

    def label(stage: int) -> str:
        return "1" if stage % 2 else "2"

    semesters = sorted({label(stage) for stage in matched})
    if not semesters:
        if "1st sem" in html:
            semesters.append("1")
        if "2nd sem" in html:
            semesters.append("2")
    return "-".join(semesters)


def ects_of(soup: BeautifulSoup) -> int:
    node = soup.find(id=re.compile(r"lblInhoudStudieomvang$"))
    match = re.search(r"\d+", text_of(node) if node else "")
    if not match:
        raise ValueError("course sheet has no study load")
    return int(match.group())


def code_of(soup: BeautifulSoup) -> str:
    node = soup.find(id=re.compile(r"dStudiegidsID$"))
    return text_of(node) if node else ""


def name_of(soup: BeautifulSoup, fallback: str) -> str:
    node = soup.find(id=re.compile(r"dStudiegidsTitle$"))
    return text_of(node) if node and text_of(node) else fallback


def search_form(fields: dict[str, str], programme_id: str, traject_id: str) -> dict[str, str]:
    data = dict(fields)
    data.update(
        {
            "dropdownlistLanguage": LANGUAGE,
            "dropdownlistOpleidingen": programme_id,
            "dropdownlistTrajecten": traject_id,
            "dropdownlistAcademiejaar": YEAR,
            "buttonZoek": "Zoeken",
        }
    )
    return data


def collect() -> list[dict]:
    catalog = Catalog()
    first = BeautifulSoup(catalog.html("ectssearch.html", SEARCH), "html.parser")
    opened = BeautifulSoup(
        catalog.html(
            "search-2025-26.html",
            SEARCH,
            search_form(hidden(first), option_value(first, "dropdownlistOpleidingen", PROGRAMME), "0"),
        ),
        "html.parser",
    )
    programme_id = selected(opened, "dropdownlistOpleidingen")
    courses: dict[str, dict] = {}
    for traject_id, label, year in trajects(opened):
        page = BeautifulSoup(
            catalog.html(
                f"search-{traject_id}.html",
                SEARCH,
                search_form(hidden(opened), programme_id, traject_id),
            ),
            "html.parser",
        )
        for module_id, link_name in module_links(page):
            if module_id in courses:
                continue
            url = sheet_url(module_id)
            raw = catalog.html(f"olod-{module_id}.html", url)
            soup = BeautifulSoup(raw, "html.parser")
            courses[module_id] = {
                "id": module_id,
                "code": code_of(soup),
                "name": name_of(soup, link_name),
                "year": year,
                "semester": semester_of(raw, year),
                "ects": ects_of(soup),
                "content": content_of(soup),
                "learning_outcomes": outcomes_of(soup),
                "source_url": url,
                "traject": label,
            }
    order = {"1ba": 1, "2ba": 2, "3ba": 3}
    return sorted(courses.values(), key=lambda row: (order[row["year"]], row["semester"], row["name"]))


def main() -> None:
    courses = collect()
    missing = [row["name"] for row in courses if not row["name"] or not row["learning_outcomes"]]
    if missing:
        raise SystemExit(f"Sheets without a name or an outcome: {missing}")
    payload = {
        "source": SEARCH,
        "programme": PROGRAMME,
        "academic_year": YEAR,
        "language": "English",
        "fetched_on": "2026-11-24",
        "note": "public catalog data",
        "courses": courses,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(courses)} courses to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
