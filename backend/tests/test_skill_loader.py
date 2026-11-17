"""The skill file loads as metadata plus instructions."""

from app.skills.loader import load_skill


def test_load_skill_parses_frontmatter() -> None:
    metadata, body = load_skill("extract-passport")
    assert metadata["name"] == "extract-passport"
    assert metadata["description"].startswith("Use when ")
    assert "1. Use only facts written in the documents." in body
    assert "4. Output JSON only." in body
