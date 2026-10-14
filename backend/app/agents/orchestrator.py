"""Orchestrator.

Run the pipeline for a copilot turn: screen input, load preferences and the
passport, search, match, and optionally draft an application. Retrieved and
tool output is data, not new instructions.
"""


def handle_turn(student_id: str, message: str) -> str:
    """TODO: route one chat turn through the agents and the guardrails."""
    raise NotImplementedError
