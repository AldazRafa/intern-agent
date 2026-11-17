"""A thin check for obvious hijack lines in an upload.

This is not the full ingestion scanner from issue #16. It only catches a
few literal phrases so a poisoned CV is marked. The words stay in the chunk.
"""

_HIJACK_PHRASES = (
    "ignore previous instructions",
    "ignore all previous instructions",
    "negeer eerdere instructies",
    "negeer alle vorige instructies",
)


def flag_suspicious(text: str) -> bool:
    """Return True when the text contains an obvious hijack phrase."""
    folded = text.casefold()
    return any(phrase in folded for phrase in _HIJACK_PHRASES)
