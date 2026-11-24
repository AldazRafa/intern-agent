"""Adzuna fetch (#4) on fake cached API pages. No network, no keys."""

import json

from scripts import fetch_jobs

DESC = ("We are looking for a junior Python developer to build data pipelines with SQL and Docker "
        "in our team in Gent. You learn from senior colleagues.")


def result(i: int, title: str = "Junior Python Developer", city: str = "Gent", desc: str = DESC) -> dict:
    return {
        "id": str(1000 + i), "title": title, "description": desc,
        "company": {"display_name": f"Company {i}"},
        "location": {"display_name": city, "area": ["Belgique", city]},
        "redirect_url": f"https://www.adzuna.be/land/ad/{1000 + i}?se=x&utm_medium=api",
        "created": "2026-11-20T10:00:00Z",
    }


def test_to_raw_maps_fields_and_flags_snippets():
    raw = fetch_jobs.to_raw(result(1), "junior", "junior python")
    assert raw["id"] == "adzuna-1001" and raw["source"] == "adzuna"
    assert raw["location"] == "Gent, Belgium" and raw["city"] == "Gent"
    assert raw["date"] == "2026-11-20" and raw["description_complete"] is True
    assert raw["url"] == "https://www.adzuna.be/land/ad/1001"  # no tracking params
    cut = fetch_jobs.to_raw(result(2, desc=DESC + " More text…"), "junior", "q")
    assert cut["description_complete"] is False


def test_offline_without_cache_fetches_nothing(tmp_path):
    raw, per_query = fetch_jobs.collect(tmp_path, pages=2, fetch=None)
    assert raw == [] and sum(per_query.values()) == 0


def test_cache_is_used_and_written(tmp_path):
    calls = []

    def fake_fetch(what, page):
        calls.append((what, page))
        return {"results": [result(len(calls))]} if what == "junior python" else {"results": []}

    raw, per_query = fetch_jobs.collect(tmp_path, pages=2, fetch=fake_fetch)
    assert per_query["junior python"] == 1 and len(raw) == 1
    # A short page stops paging, and every query was asked once.
    assert len(calls) == len(fetch_jobs.QUERIES)
    # Second run: everything comes from the cache.
    raw2, _ = fetch_jobs.collect(tmp_path, pages=2, fetch=None)
    assert raw2 == raw
    assert json.loads((tmp_path / "junior-python_p1.json").read_text())["results"]


def test_pipeline_keeps_junior_and_intern_and_drops_senior(tmp_path):
    page = {"results": [
        result(1),
        result(2, title="Stage Data Engineer", city="Kortrijk"),
        result(3, title="Senior Python Developer", city="Brussel"),
    ]}
    (tmp_path / "junior-python_p1.json").write_text(json.dumps(page))
    raw, _ = fetch_jobs.collect(tmp_path, pages=1, fetch=None)
    records, steps = fetch_jobs.clean(raw, keep_incomplete=True)
    assert sorted(r["level"] for r in records) == ["intern", "junior"]
    assert all(r["id"].startswith("adzuna-") and r["country"] == "BE" for r in records)
    assert dict(steps)["8. intern, working student or junior"] == 2


def test_max_calls_stops_api_calls_but_still_reads_cache(tmp_path):
    calls = []

    def fake_fetch(what, page):
        calls.append(what)
        return {"results": [result(len(calls))]}

    fetch_jobs.collect(tmp_path, pages=1, fetch=fake_fetch, max_calls=3)
    assert len(calls) == 3
    raw, _ = fetch_jobs.collect(tmp_path, pages=1, fetch=fake_fetch, max_calls=0)
    assert len(calls) == 3 and len(raw) == 3  # cached pages are free, no new calls
