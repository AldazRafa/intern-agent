"""Internship Search Agent.

The MVP searches a curated dataset of Belgian internships. Live search is a
later tool and must pass through tool_guard.
"""

from app.models import Internship, Preferences


def search(preferences: Preferences) -> list[Internship]:
    """TODO: return candidate internships for these preferences."""
    raise NotImplementedError
