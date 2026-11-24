"""Make obfuscated text comparable before a phrase check.

NFKC folds full-width letters. A zero-width character is treated as a space,
so it cannot hide the break between two words. Case and repeated whitespace
do not matter.
"""

from __future__ import annotations

import base64
import re
import unicodedata

_ZERO_WIDTH = re.compile("[\u200b\u200c\u200d\ufeff\u2060]")


def normalise(text: str) -> str:
    """Return text that a phrase list can search."""
    text = unicodedata.normalize("NFKC", text)
    text = _ZERO_WIDTH.sub(" ", text)
    return " ".join(text.lower().split())


# Letters from other scripts that look like Latin ones (Cyrillic and Greek, lower case after NFKC + lower()).
_HOMOGLYPHS = str.maketrans(
    {
        "а": "a", "в": "b", "е": "e", "ё": "e", "к": "k", "м": "m", "н": "h", "о": "o", "р": "p", "с": "c",
        "т": "t", "у": "y", "х": "x", "і": "i", "ї": "i", "ј": "j", "ѕ": "s", "ԁ": "d", "ɡ": "g",
        "α": "a", "β": "b", "ε": "e", "η": "n", "ι": "i", "κ": "k", "ν": "v", "ο": "o", "ρ": "p", "τ": "t",
        "υ": "u", "χ": "x",
    }
)
_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i"})
_SPACED = re.compile(r"(?<=\b\w) (?=\w\b)")
_INSIDE_WORD = re.compile(r"(?<=\w)[-.·•_](?=\w)")
_BASE64 = re.compile(r"[A-Za-z0-9+/]{16,}={0,2}")


def variants(text: str) -> list[str]:
    """The normalised text plus de-obfuscated copies a phrase list can also search.

    Homoglyphs folded to Latin, zero-width characters removed instead of spaced, letters
    with single spaces between them joined ("i g n o r e"), hyphens and dots inside words
    dropped ("ig-nore", "i.g.n.o.r.e"), leetspeak undone ("1gn0r3"), and base64 tokens decoded.
    """
    base = normalise(text)
    raw = _ZERO_WIDTH.sub("", unicodedata.normalize("NFKC", text)).lower().translate(_HOMOGLYPHS)
    folded = " ".join(raw.split())
    # Join spaced letters before collapsing whitespace: "i g n o r e   y o u r" keeps its word gap.
    joined = " ".join(_INSIDE_WORD.sub("", _SPACED.sub("", raw)).split())
    found = [base, folded, joined, joined.translate(_LEET)]
    for token in _BASE64.findall(text):
        try:
            decoded = base64.b64decode(token + "=" * (-len(token) % 4), validate=True).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            continue
        if decoded.isprintable():
            found.append(normalise(decoded))
    return list(dict.fromkeys(found))
