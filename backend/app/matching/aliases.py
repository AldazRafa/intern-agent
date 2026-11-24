"""Canonical names so PostgreSQL and SQL count as the same skill."""

from __future__ import annotations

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


def canon(name: str) -> str:
    folded = normalise(name)
    return ALIASES.get(folded, folded)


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
    target = canon(requirement)
    if not target:
        return False
    if target in folded:
        return True
    for alias, canonical in ALIASES.items():
        if canonical == target and alias in folded:
            return True
    return False
