"""The frozen job dataset (#4) and its loader. Reads files only, no network."""

import json
import re

import pytest

from app.data.loader import POSTINGS, load_postings
from app.matching.posting import Posting
from app.models.schemas import Internship

SCHEMA = json.loads((POSTINGS.parent / "schema.json").read_text(encoding="utf-8"))

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?:\+|\b00|\b0)\d[\d\s()./-]{7,}\d")


def test_loader_dedupes_by_url_and_title_company(tmp_path):
    base = {"title": "Junior Developer", "company": "Acme", "city": "Gent", "country": "BE",
            "type": "junior", "description": "x", "requirements": ["Python"], "date": "2026-11-20",
            "source": "adzuna"}
    rows = [
        {**base, "id": "a", "url": "https://acme.be/jobs/1"},
        {**base, "id": "b", "url": "https://www.acme.be/jobs/1/?utm=x", "title": "Other"},  # same URL
        {**base, "id": "c", "url": "https://acme.be/jobs/2"},  # same title + company
        {**base, "id": "d", "url": "https://acme.be/jobs/3", "title": "Data Intern", "type": "internship"},
    ]
    path = tmp_path / "postings.json"
    path.write_text(json.dumps(rows))
    postings = load_postings(path)
    assert [p.id for p in postings] == ["a", "d"]
    # The matching model keeps the fields the filters and the score need.
    assert isinstance(postings[0], Posting)
    assert (postings[1].type, postings[1].city, postings[1].country, postings[1].requirements) == (
        "internship", "Gent", "BE", ["Python"])


needs_data = pytest.mark.skipif(not POSTINGS.exists(), reason="run scripts/fetch_jobs.py first")


@needs_data
def test_dataset_quality():
    records = json.loads(POSTINGS.read_text(encoding="utf-8"))
    for r in records:
        Internship(**r)
        Posting.model_validate(r)
        # data/jobs/schema.json: every required field, no unknown field, type from the enum.
        assert set(SCHEMA["required"]) <= set(r) <= set(SCHEMA["properties"])
        assert r["type"] in SCHEMA["properties"]["type"]["enum"]
        assert r["type"] == ("junior" if r["level"] == "junior" else "internship")
        assert r["requirements"] == r["required_skills"]
        assert r["city"] and r["country"] == "BE" and r["date"]
        assert r["url"] and r["source"] == "adzuna"
        assert not EMAIL.search(r["description"]) and not PHONE.search(r["description"])
    assert len({r["id"] for r in records}) == len(records)
    assert len(load_postings()) == len(records)  # no duplicates left for the loader to drop
    assert {r["type"] for r in records} == {"internship", "junior"}
    assert len({r["domain"] for r in records if r["domain"]}) >= 5
    assert len({r["city"] for r in records if r.get("city")}) >= 5
    assert any(r["language"] == "nl" for r in records)


@needs_data
@pytest.mark.xfail(strict=True, reason="A new Adzuna key gets 25 test calls: 127 postings. "
                   "Issue #4 wants 200-500; that needs an activated Adzuna plan and a refetch.")
def test_dataset_size_meets_issue_4():
    assert 200 <= len(json.loads(POSTINGS.read_text(encoding="utf-8"))) <= 600
