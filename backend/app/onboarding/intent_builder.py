"""Intent Builder.

A multiple-choice wizard. The only output is a Preferences JSON object.
Free text from the student still has to pass input_guard.
"""

from app.models import Preferences


def collect_preferences(answers: dict[str, str]) -> Preferences:
    """TODO: map wizard answers onto a Preferences model."""
    raise NotImplementedError
