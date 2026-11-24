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


def test_country_sets_the_endpoint_and_the_record_country(monkeypatch, tmp_path):
    urls = []

    class Response:
        status_code = 200

        def json(self):
            return {"results": [result(1, city="Utrecht")]}

    monkeypatch.setattr(fetch_jobs.httpx.Client, "get", lambda self, url, **k: urls.append(url) or Response())
    monkeypatch.setattr(fetch_jobs, "PAUSE_SECONDS", 0)
    fetch = fetch_jobs.adzuna_fetcher("id", "key", max_calls=1, country="nl")
    raw, _ = fetch_jobs.collect(tmp_path, fetch, "nl")
    assert urls == ["https://api.adzuna.com/v1/api/jobs/nl/search/1"]
    assert raw[0]["location"] == "Utrecht, Netherlands"
    records, _ = fetch_jobs.clean(raw, keep_incomplete=True)
    assert [r["country"] for r in records] == ["NL"]


def test_jooble_mapping_and_request(monkeypatch, tmp_path):
    sent = []

    class Response:
        status_code = 200

        def json(self):
            return {"totalCount": 2, "jobs": [
                {"id": "-56123", "title": "Junior Python Developer, Acme", "location": "3730 Hoeselt",
                 "snippet": "&nbsp;...<b>Python</b> and SQL in a small team in Hoeselt. You learn from colleagues...",
                 "company": "Acme", "updated": "2026-11-20T18:47:36", "link": "https://be.jooble.org/jdp/-56123"},
                {"id": "77", "title": "BI Developer", "location": "Bruxelles", "snippet": DESC.replace("junior ", ""),
                 "company": "Smals", "updated": "2026-11-24T13:45:40", "link": "https://be.jooble.org/jdp/77"},
            ]}

    def post(self, url, json):
        sent.append((url, json))
        return Response()

    monkeypatch.setattr(fetch_jobs.httpx.Client, "post", post)
    monkeypatch.setattr(fetch_jobs, "PAUSE_SECONDS", 0)
    fetch = fetch_jobs.jooble_fetcher("KEY", max_calls=1)
    raw, _ = fetch_jobs.collect(tmp_path, fetch, mapper=fetch_jobs.jooble_to_raw, key="jobs", pages=3)
    assert sent == [("https://be.jooble.org/api/KEY",
                     {"keywords": "internship", "location": "", "page": "1", "ResultOnPage": "50"})]
    first = raw[0]
    assert (first["id"], first["source"], first["city"], first["location"], first["date"]) == (
        "jooble-n56123", "jooble", "Hoeselt", "3730 Hoeselt, Belgium", "2026-11-20")
    assert first["description_complete"] is False
    # Jooble matches loosely: "BI Developer" has no level word of its own, so it is not kept.
    records, _ = fetch_jobs.clean(raw, keep_incomplete=True)
    assert [(r["title"], r["level"], r["source"]) for r in records] == [
        ("Junior Python Developer, Acme", "junior", "jooble")]
    assert "<b>" not in records[0]["description"] and "&nbsp;" not in records[0]["description"]


def test_offline_without_cache_fetches_nothing(tmp_path):
    raw, per_query = fetch_jobs.collect(tmp_path, fetch=None)
    assert raw == [] and sum(per_query.values()) == 0


def test_cache_is_used_and_written(tmp_path):
    calls = []

    def fake_fetch(what, page):
        calls.append((what, page))
        return {"results": [result(len(calls))]}

    raw, per_query = fetch_jobs.collect(tmp_path, fetch=fake_fetch)
    # A short page stops paging, so every query was asked exactly once.
    assert len(calls) == len(raw) == len(fetch_jobs.QUERIES)
    assert per_query["junior python"] == 1
    # Second run: everything comes from the cache.
    raw2, _ = fetch_jobs.collect(tmp_path, fetch=None)
    assert raw2 == raw
    assert json.loads((tmp_path / "junior-python_p1.json").read_text())["results"]


def test_fetcher_stops_at_the_call_budget(monkeypatch):
    class Response:
        status_code = 200

        def json(self):
            return {"results": []}

    monkeypatch.setattr(fetch_jobs.httpx.Client, "get", lambda *a, **k: Response())
    monkeypatch.setattr(fetch_jobs, "PAUSE_SECONDS", 0)
    fetch = fetch_jobs.adzuna_fetcher("id", "key", max_calls=2)
    assert [fetch("junior", 1), fetch("junior", 2), fetch("junior", 3)] == [{"results": []}, {"results": []}, None]


def test_pipeline_keeps_junior_and_intern_and_drops_senior(tmp_path):
    page = {"results": [
        result(1),
        result(2, title="Stage Data Engineer", city="Kortrijk"),
        result(3, title="Senior Python Developer", city="Brussel"),
    ]}
    (tmp_path / "junior-python_p1.json").write_text(json.dumps(page))
    raw, _ = fetch_jobs.collect(tmp_path, fetch=None)
    records, steps = fetch_jobs.clean(raw, keep_incomplete=True)
    assert sorted(r["level"] for r in records) == ["intern", "junior"]
    assert all(r["id"].startswith("adzuna-") and r["country"] == "BE" for r in records)
    assert dict(steps)["8. intern, working student or junior"] == 2
