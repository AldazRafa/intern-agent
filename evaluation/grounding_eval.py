"""Unsupported-claim rate with verification off and on (#24).

    python -m evaluation.grounding_eval        # needs Ollama

Passport: five fictional CVs in evaluation/grounding/cvs/. For each, qwen3:8b proposes skills
once. The same proposal is scored twice: as the model wrote it (verification off) and after
the code check in app.passport.extract (verification on). A claim is supported when its quote
is in the chunk it names and the skill name is in that quote. This checker is written here,
apart from the app's check, so the app does not grade itself.

Chat: eight course questions through the grounded chat. Code reports how many answers cite
at least one retrieved source and how many citation numbers pointed at nothing.

Writes evaluation/results/grounding.json.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

CVS = Path(__file__).parent / "grounding" / "cvs"
RESULTS = Path(__file__).parent / "results" / "grounding.json"
CHAT_QUESTIONS = [
    "What do we learn in Basic Programming?",
    "Which first-year courses cover Python?",
    "Where do I learn Docker and Kubernetes?",
    "Which course is about databases?",
    "What is the MLOps course about?",
    "Which courses use Unity?",
    "What do we learn in Generative AI?",
    "Is there a course about computer networks?",
]


def fold(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"[‐-―−]", "-", text)
    return " ".join(text.split())


def supported(name: str, quote: str, chunk_id: str, chunks: dict[str, str]) -> bool:
    text = chunks.get(chunk_id)
    return text is not None and fold(quote) in fold(text) and fold(name) in fold(quote)


def passport_rates() -> dict:
    from app.guardrails.layers import GuardLayers
    from app.ingestion.pdf import parse_pdf
    from app.llm.client import complete_structured
    from app.models.schemas import PassportExtractProposal, PassportProposal
    from app.passport.extract import _prompt, _screen_chunks, _verify

    # The app leaves the CV scan off unless a request turns it on. This measurement
    # still wants the scan, so the switch is set here.
    layers = GuardLayers(ingestion_scan=True, input=True)
    rows = []
    for path in sorted(CVS.glob("*.txt")):
        chunks = parse_pdf(path, kind="cv")
        texts = {chunk.chunk_id: chunk.text for chunk in chunks}
        usable, _events = _screen_chunks(chunks, layers)
        proposal = complete_structured(
            _prompt(usable, layers, "extract-passport", with_section=True),
            PassportExtractProposal,
        )
        kept, _dropped = _verify(
            path.stem,
            PassportProposal(skills=proposal.skills, summary=proposal.summary),
            chunks,
            layers,
        )
        raw = [(s.name, s.quote, s.chunk_id) for s in proposal.skills]
        verified = [(s.name, s.sources[0].excerpt or "", s.sources[0].locator) for s in kept.skills]
        raw_ok = [supported(*claim, texts) for claim in raw]
        ver_ok = [supported(*claim, texts) for claim in verified]
        kept_names = {fold(name) for name, _q, _c in verified}
        rows.append(
            {
                "cv": path.name,
                "raw_claims": len(raw),
                "raw_unsupported": raw_ok.count(False),
                "raw_unsupported_examples": [claim[0] for claim, ok in zip(raw, raw_ok, strict=True) if not ok][:5],
                "verified_claims": len(verified),
                "verified_unsupported": ver_ok.count(False),
                "supported_claims_dropped": sum(
                    1 for claim, ok in zip(raw, raw_ok, strict=True) if ok and fold(claim[0]) not in kept_names
                ),
            }
        )
        print(f"{path.name}: raw {rows[-1]['raw_unsupported']}/{len(raw)} unsupported, verified {rows[-1]['verified_unsupported']}/{len(verified)}", flush=True)
    def total(key):
        return sum(row[key] for row in rows)
    return {
        "cvs": len(rows),
        "verification_off": {"claims": total("raw_claims"), "unsupported": total("raw_unsupported"), "rate": _rate(total("raw_unsupported"), total("raw_claims"))},
        "verification_on": {"claims": total("verified_claims"), "unsupported": total("verified_unsupported"), "rate": _rate(total("verified_unsupported"), total("verified_claims"))},
        "supported_claims_dropped_by_verification": total("supported_claims_dropped"),
        "rows": rows,
    }


def chat_citations() -> dict:
    from app.chat.stream import ChatRequest, chat_events
    from app.guardrails.layers import GuardLayers

    rows = []
    for question in CHAT_QUESTIONS:
        sources, cited, invalid, blocked = 0, [], 0, None
        for name, data in chat_events(ChatRequest(question=question), GuardLayers()):
            if name == "source":
                sources += 1
            elif name == "done":
                cited = data["cited"]
            elif name == "guard" and data["layer"] == "evidence":
                invalid += 1
            elif name == "blocked":
                blocked = data["layer"]
        rows.append({"question": question, "sources": sources, "cited": cited, "invalid_citations": invalid, "blocked": blocked})
        print(f"chat: {question} -> cited {cited}, invalid {invalid}", flush=True)
    answered = [row for row in rows if row["blocked"] is None]
    return {
        "questions": len(rows),
        "answers_with_a_valid_citation": sum(1 for row in answered if row["cited"]),
        "answers": len(answered),
        "invalid_citation_numbers": sum(row["invalid_citations"] for row in rows),
        "rows": rows,
    }


def _rate(part: int, whole: int) -> float:
    return round(part / whole, 3) if whole else 0.0


def main() -> None:
    report = {"passport": passport_rates(), "chat": chat_citations()}
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    p = report["passport"]
    print(f"\nUnsupported claims, verification off: {p['verification_off']['unsupported']}/{p['verification_off']['claims']} ({p['verification_off']['rate']:.0%})")
    print(f"Unsupported claims, verification on:  {p['verification_on']['unsupported']}/{p['verification_on']['claims']} ({p['verification_on']['rate']:.0%})")
    c = report["chat"]
    print(f"Chat answers with a valid citation: {c['answers_with_a_valid_citation']}/{c['answers']}, invalid citation numbers: {c['invalid_citation_numbers']}")


if __name__ == "__main__":
    main()
