"""Cleaning pipeline (#31) on a small synthetic messy sample. No network."""

from app.data.clean_vacancies import clean, scrub
from app.models.schemas import Internship

EN = ("We are looking for a Python developer to build data pipelines with SQL and Docker. "
      "You work in a small team and ship features every week. Experience with Kubernetes is a plus.")
NL = ("Wij zoeken een stagiair voor ons data team in Gent. Je werkt met Python en SQL aan echte projecten "
      "samen met ervaren collega's en je leert elke dag bij.")
DE = ("Wir suchen eine Entwicklerin für unser Team in Berlin. Du arbeitest mit Python und Docker an "
      "spannenden Projekten und lernst jeden Tag etwas Neues dazu.")


def job(i: int, **kw) -> dict:
    base = {"source": "arbeitnow", "title": f"Data Engineer {i}", "company": f"Company {i}", "location": "Brussels",
            "remote": False, "url": f"https://example.com/jobs/{i}", "description_html": f"<p>{EN}</p>"}
    return {**base, **kw}


def run(raw):
    records, steps = clean(raw)
    return records, dict(steps)


def test_exact_and_fuzzy_duplicates_are_removed():
    raw = [
        job(1),
        job(2, url="https://www.example.com/jobs/1/?utm=x", title="Other"),            # same URL after normalising
        job(3, company="Company 1", title="Data Engineer 1 (m/f/d)"),                  # fuzzy title, same company
        job(4),
    ]
    records, _ = run(raw)
    assert len(records) == 2


def test_german_is_dropped_and_dutch_kept():
    records, _ = run([job(1, description_html=DE), job(2, description_html=NL, location="Gent")])
    assert [r["language"] for r in records] == ["nl"]
    assert records[0]["country"] == "BE" and records[0]["region"] == "Flanders"


def test_location_filter():
    raw = [job(1, location="Berlin"), job(2, location="Amsterdam"), job(3, location="Remote", remote=True),
           job(4, location="Remote, USA", remote=True), job(5, location="Kortrijk")]
    records, _ = run(raw)
    assert sorted(r["region"] for r in records) == ["Flanders", "Netherlands", "Remote (EU)"]


def test_cut_text_is_dropped():
    cut = (EN * 20)[:1500]
    records, _ = run([job(1, description_html=cut), job(2)])
    assert len(records) == 1
    assert all(len(r["description"]) != 1500 for r in records)


def test_email_and_phone_are_removed():
    body = EN + " Mail jobs@example.com or call +32 56 24 12 34. Salary 45.000 EUR."
    records, _ = run([job(1, description_html=body)])
    text = records[0]["description"]
    assert "@" not in text and "24 12 34" not in text
    assert "45.000" in text  # not a phone number


def test_records_validate_and_have_skills():
    records, _ = run([job(1)])
    r = records[0]
    Internship(**r)
    assert {"Python", "SQL", "Docker"} <= set(r["required_skills"])
    assert "Kubernetes" in r["nice_to_have_skills"]
    assert r["id"].startswith("snap-arbeitnow-")


def test_non_tech_posting_is_dropped():
    sales = "We are looking for an account manager to grow our customer base in Belgium and visit clients every week."
    records, _ = run([job(1, description_html=sales, title="Account Manager")])
    assert records == []


def test_deterministic():
    raw = [job(i) for i in range(5)] + [job(9, description_html=NL, location="Gent")]
    assert clean(raw) == clean(raw)


def test_scrub_keeps_short_numbers():
    assert scrub("Version 0.12.3 and 2026") == "Version 0.12.3 and 2026"
