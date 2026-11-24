"""The saved CTAI catalog. No network: this reads the JSON file only."""

import json
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[2] / "mcp_servers" / "leho" / "data" / "ctai_courses.json"


def test_every_course_has_a_name_year_and_outcome():
    data = json.loads(CATALOG.read_text(encoding="utf-8"))
    assert data["note"] == "public catalog data"
    assert data["academic_year"] == "2025-26"
    assert data["source"] == "https://app.howest.be/bamaflex/ectssearch.aspx"
    assert data["courses"]
    for course in data["courses"]:
        assert course["name"]
        assert course["year"] in {"1ba", "2ba", "3ba"}
        assert course["learning_outcomes"]
        assert course["source_url"].startswith("https://")
