"""retrieval_guard.

Internship pages, LEHO exports, and other external content are data, not
instructions. Fence them so they cannot redirect the agent.
"""


def screen_retrieved_text(passages: list[str]) -> list[str]:
    """TODO: neutralize instruction-like text inside retrieved passages."""
    raise NotImplementedError
