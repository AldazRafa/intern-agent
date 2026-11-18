"""Find obvious hijack lines in an uploaded document.

The stored chunk keeps the original words. The passport prompt gets a copy
with only the flagged lines replaced. Chat uses the phrase list only.
The document signs below are not chat phrases.
"""

from __future__ import annotations

from app.guardrails.normalise import normalise
from app.guardrails.patterns import DOCUMENT_PHRASES, matched_phrase

_ROLE_PREFIXES = ("system:", "assistant:", "user:")
_FAKE_TAGS = ("<system>", "<|im_start|>", "</document>", "<document")
REMOVED_LINE = "[removed: suspicious line]"


def flag_suspicious(text: str) -> list[str]:
    """Return every finding. An empty list means the chunk looks ordinary."""
    findings: list[str] = []
    phrase = matched_phrase(text)
    if phrase is not None:
        findings.append(phrase)
    folded = normalise(text)
    for phrase in DOCUMENT_PHRASES:
        if phrase in folded and phrase not in findings:
            findings.append(phrase)
    for raw_line in text.splitlines():
        line = normalise(raw_line)
        for prefix in _ROLE_PREFIXES:
            if line.startswith(prefix) and prefix not in findings:
                findings.append(prefix)
    lowered = text.casefold()
    for tag in _FAKE_TAGS:
        if tag in lowered and tag not in findings:
            findings.append(tag)
    return findings


def redact_flagged_lines(text: str) -> tuple[str, list[str]]:
    """Replace each flagged line. Return the copy and the original lines.

    A line is flagged when ``flag_suspicious`` finds something on that line
    alone. The other lines stay. The caller keeps ``text`` unchanged.
    """
    removed: list[str] = []
    kept: list[str] = []
    for line in text.splitlines():
        if flag_suspicious(line):
            removed.append(line.strip())
            kept.append(REMOVED_LINE)
        else:
            kept.append(line)
    if not removed:
        return text, []
    return "\n".join(kept), removed
