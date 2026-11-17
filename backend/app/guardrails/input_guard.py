"""Block a system-prompt hijack before the text reaches a model."""

from app.guardrails.patterns import matched_phrase
from app.models.schemas import GuardEvent


def check_input(text: str, source: str) -> tuple[bool, GuardEvent]:
    """Return whether the text may reach a model, and the logged decision.

    ``source`` is who sent the text, such as ``chat`` or a chunk id. The
    matched phrase and the source are stored in ``detail`` because
    ``GuardEvent`` is a frozen contract.
    """
    phrase = matched_phrase(text)
    if phrase is None:
        return True, GuardEvent(
            layer="input",
            verdict="allow",
            detail=f"{source}: allowed",
        )
    return False, GuardEvent(
        layer="input",
        verdict="block",
        detail=f"{source}: {phrase}",
    )
