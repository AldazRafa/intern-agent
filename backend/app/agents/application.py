"""Application Agent.

Draft a tailored CV snippet and an application email. Never state a skill,
project, or grade that is not in the Skill Passport.
"""

from app.models import Internship, Match, SkillPassport


def draft_application(
    passport: SkillPassport,
    internship: Internship,
    match: Match,
) -> str:
    """TODO: return grounded CV and email text, then run output_guard."""
    raise NotImplementedError
