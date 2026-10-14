"""Profile Agent.

Build a Skill Passport from a CV or LinkedIn PDF upload, public GitHub data
via the official GitHub MCP server (read-only), and LEHO exports via our
LEHO MCP server. Every skill must cite a source.
"""

from app.models import SkillPassport


def build_passport(student_id: str) -> SkillPassport:
    """TODO: read the three sources and return a verified SkillPassport."""
    raise NotImplementedError
