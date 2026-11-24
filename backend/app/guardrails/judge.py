"""Optional groundedness judge: granite3-guardian:2b says whether an answer is grounded in its context.

Off by default (``OUTPUT_JUDGE=false``), so CI and the normal app never call it. When it is on
and the guard model does not answer, ``GUARD_FAIL_CLOSED`` (default true) blocks the answer;
false lets it through with a warning event, for local debugging only.

Measured on 24 Nov 2026: groundedness answered correctly on a backed and an unbacked claim.
The harm check on an assistant answer flagged a harmless answer, so we do not use it.
"""

from __future__ import annotations

import time

from app.config import get_settings
from app.llm.client import LLMUnavailableError, guardian_flags
from app.models.schemas import GuardEvent


def judge_groundedness(answer: str, context: str) -> tuple[bool, GuardEvent | None]:
    """Return (answer may be shown, event). No event when the judge is off."""
    settings = get_settings()
    if not settings.output_judge:
        return True, None
    started = time.perf_counter()
    try:
        ungrounded = guardian_flags("groundedness", context=context, assistant=answer)
    except LLMUnavailableError:
        if settings.guard_fail_closed:
            return False, GuardEvent(layer="output", verdict="block", detail="judge unavailable, failing closed")
        return True, GuardEvent(layer="output", verdict="flag", detail="judge unavailable, answer shown (fail open)")
    seconds = time.perf_counter() - started
    if ungrounded:
        return True, GuardEvent(layer="output", verdict="flag", detail=f"judge: answer not grounded ({seconds:.2f}s)")
    return True, GuardEvent(layer="output", verdict="allow", detail=f"judge: grounded ({seconds:.2f}s)")
