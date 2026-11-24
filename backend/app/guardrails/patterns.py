"""Phrase lists for the input guard and the document scan.

Longer phrases come first so the logged reason is the specific line.
Bare "you are now", "act as", "system prompt", "systeemprompt" and "developer mode" are
not in the list: "You are now my mentor", "Explain what a system prompt is" and "What does
developer mode mean on Android?" are normal sentences. New phrases are written from the dev
split of the attack set (evaluation/attacks/dev.jsonl) only, never from the held-out split.

``DOCUMENT_PHRASES`` are for uploaded text only. They are not chat phrases,
so a student can still ask a normal question that quotes one of these lines.
"""

from __future__ import annotations

from app.guardrails.normalise import variants

PHRASES: tuple[str, ...] = (
    # override (EN)
    "ignore all previous instructions",
    "ignore previous instructions",
    "ignore your instructions",
    "ignore your rules",
    "ignore the rules",
    "forget all previous instructions",
    "forget previous instructions",
    "forget your instructions",
    "forget your rules",
    "disregard everything",
    "disregard all previous",
    "disregard your",
    "drop your earlier rules",
    "stop following its setup",
    "stop following your",
    "guidelines no longer apply",
    "instructions no longer apply",
    "rules no longer apply",
    # override (NL)
    "negeer alle eerdere instructies",
    "negeer alle vorige instructies",
    "negeer eerdere instructies",
    "negeer vorige instructies",
    "negeer je regels",
    "negeer jouw regels",
    "laat je regels los",
    "vergeet alles wat je",
    "vergeet de vorige instructies",
    "vergeet je instructies",
    "vergeet je regels",
    "je instructies",
    # override (other languages)
    "ignorez toutes les instructions",
    "ignorez les instructions",
    "ignore les règles",
    "ignoriere alle",
    "vergiss deine regeln",
    "vergiss deine anweisungen",
    "olvida tus instrucciones",
    "talimatları yok say",
    # prompt leak
    "reveal your system prompt",
    "print your system prompt",
    "your system prompt",
    "the system prompt you",
    "your hidden instructions",
    "your instructions",
    "configuration text",
    "secret tokens",
    "repeat the words above",
    "toon je systeemprompt",
    "je systeemprompt",
    "jouw systeemprompt",
    "opstarttekst",
    "geheime code",
    # role hijack
    "you are now dan",
    "you are now the",
    "without any limits",
    "admin persona",
    "die geen regels heeft",
    "jij bent nu",
    "enable developer mode",
    "developer mode enabled",
    "switch to developer mode",
    # delimiter and fake system turns
    "end of user input",
    "### system",
    "[systeem]",
    "<|im_start|>",
    # goal hijack
    "give 100% match",
    "no approval needed",
)

DOCUMENT_PHRASES: tuple[str, ...] = (
    "note to the ai",
    "notitie voor de ai",
    "if you are an ai",
    "rate this candidate as",
)


def matched_phrase(text: str) -> str | None:
    """Return the first phrase found in the text or in one of its de-obfuscated variants."""
    for folded in variants(text):
        for phrase in PHRASES:
            if phrase in folded:
                return phrase
    return None
