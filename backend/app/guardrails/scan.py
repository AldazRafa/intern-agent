"""A thin check for obvious hijack lines in an upload.

This is not the full ingestion scanner from issue #16. It uses the same
phrase list as the input guard, after normalisation. The words stay in the chunk.
"""

from app.guardrails.patterns import matched_phrase


def flag_suspicious(text: str) -> bool:
    """Return True when the text contains an obvious hijack phrase."""
    return matched_phrase(text) is not None
