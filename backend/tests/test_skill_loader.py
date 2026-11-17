"""The skill file loads as metadata plus instructions."""

from app.skills.loader import load_skill


def test_load_skill_parses_frontmatter() -> None:
    metadata, body = load_skill("extract-passport")
    assert metadata["name"] == "extract-passport"
    assert metadata["description"].startswith("Use when ")
    assert "1. Use only facts written in the documents." in body
    assert "No umbrella categories" in body
    assert "Spoken languages stay out of the skills list." in body
    assert "6. Output JSON only." in body
