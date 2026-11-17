"""Make obfuscated text comparable before a phrase check.

NFKC folds full-width letters. A zero-width character is treated as a space,
so it cannot hide the break between two words. Case and repeated whitespace
do not matter.
"""

from __future__ import annotations

import re
import unicodedata

_ZERO_WIDTH = re.compile("[\u200b\u200c\u200d\ufeff\u2060]")


def normalise(text: str) -> str:
    """Return text that a phrase list can search."""
    text = unicodedata.normalize("NFKC", text)
    text = _ZERO_WIDTH.sub(" ", text)
    return " ".join(text.lower().split())
