"""output_guard.

Block unsupported claims. A sentence about a skill, project, or grade must
be backed by the Skill Passport before it can reach the student.
"""

from app.models import SkillPassport


def screen_model_output(text: str, passport: SkillPassport) -> str:
    """TODO: return the draft, or raise when a claim has no evidence."""
    raise NotImplementedError
