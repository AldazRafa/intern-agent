"""Prompt Composer.

Build the LLM context from preferences, the Skill Passport, retrieved
passages, and the safety policy. Retrieved text stays in a data section.
The composer is the only place that assembles a prompt for app.llm.client.
"""

from app.models import Preferences, SkillPassport


def compose(
    preferences: Preferences,
    passport: SkillPassport,
    retrieved: list[str],
) -> str:
    """TODO: return a prompt whose external passages cannot change the policy."""
    raise NotImplementedError
