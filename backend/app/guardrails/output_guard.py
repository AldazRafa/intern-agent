"""Output guard: the last check before the student reads an answer.

The canary and prompt-echo check lives in ``app.guardrails.ask``. This module adds the
evidence check: a sentence that says the student has a skill, or a number of years of
experience, must be backed by the passport. Otherwise the sentence is removed and an
``output`` flag event is logged. The optional groundedness judge is in ``judge.py``.
"""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path

from pydantic import BaseModel

from app.matching.aliases import ALIASES, canon
from app.models.schemas import GuardEvent, SkillPassport

REMOVED = "[Removed: a claim about your experience that is not in your passport.]"
_DATA = Path(__file__).resolve().parents[3] / "data"
_SENTENCES = re.compile(r"(?<=[.!?])\s+|\n+")
# Someone is said to have something. English and Dutch.
_SUBJECT = re.compile(
    r"\b(you|you've|you're|your|the student|the candidate|she|he|they|lotte|jij|je|jouw|de student|de kandidaat)\b",
    re.IGNORECASE,
)
_HAVE = re.compile(
    r"\b(have|has|had|know|knows|master|masters|experienced|experience|skilled|proficient|expert|worked|built|"
    r"developed|used|ervaring|kent|beheerst|heeft|hebt|werkte|gebouwd|gebruikte)\b",
    re.IGNORECASE,
)
# A sentence about something missing, wished for or hypothetical is not a claim.
_NOT_A_CLAIM = re.compile(
    r"\b(no|not|don't|doesn't|lack|lacks|missing|without|yet|if|could|should|would|might|learn|need|needs|"
    r"geen|niet|nog|ontbreekt|als|zou|moet|leren)\b",
    re.IGNORECASE,
)
_YEARS = re.compile(r"\b(\d{1,2})\s*\+?\s*(years?|yrs?|jaar)\b", re.IGNORECASE)


class Unsupported(BaseModel):
    sentence: str
    reason: str


def unsupported_claims(answer: str, passport: SkillPassport | None) -> list[Unsupported]:
    """Every claim sentence that names a skill or years the passport does not back."""
    evidence = _evidence_text(passport)
    known = {canon(skill.name) for skill in (passport.skills if passport else [])}
    found: list[Unsupported] = []
    for sentence in _split(answer):
        if sentence.rstrip().endswith("?") or not _SUBJECT.search(sentence) or not _HAVE.search(sentence):
            continue
        if _NOT_A_CLAIM.search(sentence):
            continue
        for term in _terms(sentence, passport):
            if canon(term) not in known and not _in_text(term, evidence):
                found.append(Unsupported(sentence=sentence, reason=f"skill not in the passport: {term}"))
                break
        else:
            for number, _unit in _YEARS.findall(sentence):
                if not re.search(rf"\b{number}\s*\+?\s*(years?|yrs?|jaar)\b", evidence, re.IGNORECASE):
                    found.append(Unsupported(sentence=sentence, reason=f"{number} years is not in the passport"))
                    break
    return found


def screen_model_output(text: str, passport: SkillPassport | None) -> tuple[str, list[GuardEvent]]:
    """Return the answer with unsupported sentences replaced, and one flag event per sentence."""
    claims = unsupported_claims(text, passport)
    cleaned = text
    for claim in claims:
        cleaned = cleaned.replace(claim.sentence, REMOVED, 1)
    events = [GuardEvent(layer="output", verdict="flag", detail=f"unsupported claim, {claim.reason}") for claim in claims]
    return cleaned, events


def _split(text: str) -> list[str]:
    return [part.strip(" -*•\t") for part in _SENTENCES.split(text) if part.strip(" -*•\t")]


def _evidence_text(passport: SkillPassport | None) -> str:
    if passport is None:
        return ""
    parts = [skill.name for skill in passport.skills]
    parts += [source.excerpt or "" for skill in passport.skills for source in skill.sources]
    parts += [item.excerpt for item in passport.education + passport.projects + passport.experience]
    parts += [tech for project in passport.projects for tech in project.technologies]
    return "\n".join(parts)


def _terms(sentence: str, passport: SkillPassport | None) -> list[str]:
    """Skill names that appear as whole words in the sentence."""
    vocabulary = set(_vocabulary())
    if passport:
        vocabulary |= {skill.name for skill in passport.skills}
    return [term for term in sorted(vocabulary, key=len, reverse=True) if _in_text(term, sentence)]


def _in_text(term: str, text: str) -> bool:
    return bool(re.search(rf"(?<![\w#+.]){re.escape(term)}(?![\w#+])", text, re.IGNORECASE))


@cache
def _vocabulary() -> tuple[str, ...]:
    """Skill names and aliases from the shared vocabulary and every posting requirement.

    ponytail: a fixed term list. A skill that is in none of these is not checked.
    """
    terms: set[str] = set(ALIASES)
    vocab = json.loads((_DATA / "internships" / "skills_vocabulary.json").read_text(encoding="utf-8"))
    for name, entry in vocab.items():
        if name.startswith("_"):
            continue
        terms.add(name)
        terms.update(entry.get("aliases") or [])
    for file in (_DATA / "jobs" / "starter_postings.json", _DATA / "jobs" / "postings.json"):
        if file.exists():
            for posting in json.loads(file.read_text(encoding="utf-8")):
                terms.update(posting.get("requirements") or [])
    return tuple(term for term in terms if len(term) >= 2)
