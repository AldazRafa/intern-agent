"""Retrieve passages for the Matching Agent and the Prompt Composer.

Call retrieval_guard before any passage is placed in a prompt. External
text is evidence, not a new system prompt.
"""


def retrieve(query: str, k: int = 5) -> list[str]:
    """TODO: return the top-k chunks from Chroma."""
    raise NotImplementedError
