"""Canonical names so PostgreSQL and SQL count as the same skill."""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

from app.guardrails.normalise import normalise

# Keys and values are already normalised.
ALIASES: dict[str, str] = {
    "postgresql": "sql",
    "postgres": "sql",
    "sklearn": "scikit-learn",
    "scikit learn": "scikit-learn",
    "js": "javascript",
    "reactjs": "react",
    "tf": "tensorflow",
    "k8s": "kubernetes",
    "node": "node.js",
    "nodejs": "node.js",
}


_VOCABULARY = Path(__file__).resolve().parents[3] / "data" / "internships" / "skills_vocabulary.json"


@cache
def _vocabulary() -> dict[str, str]:
    """Every alias and name in the shared vocabulary, mapped to its canonical name (normalised).

    Used for exact name comparison only. ``text_covers`` does not use it: short aliases such as
    "ar" or "ml" would match inside ordinary words.
    """
    if not _VOCABULARY.exists():
        return {}
    mapping: dict[str, str] = {}
    for name, entry in json.loads(_VOCABULARY.read_text(encoding="utf-8")).items():
        if name.startswith("_"):
            continue
        canonical = normalise(name)
        mapping[canonical] = canonical
        for alias in entry.get("aliases") or []:
            mapping.setdefault(normalise(alias), canonical)
    return mapping


def _alias(name: str) -> str:
    folded = normalise(name)
    return ALIASES.get(folded, folded)


def canon(name: str) -> str:
    """One name per skill: our alias table first, then the shared vocabulary (#14)."""
    folded = _alias(name)
    return _vocabulary().get(folded, folded)


def same_skill(left: str, right: str) -> bool:
    return bool(canon(left)) and canon(left) == canon(right)


def text_covers(requirement: str, text: str) -> bool:
    """True when the requirement, or any alias of it, appears in the text.

    A skill name that only lives on the passport, and not in this text, does
    not count. Callers pass project and experience text, not the skill list.
    """
    folded = normalise(text)
    if not folded:
        return False
    target = _alias(requirement)
    if not target:
        return False
    if target in folded:
        return True
    for alias, canonical in ALIASES.items():
        if canonical == target and alias in folded:
            return True
    return False
