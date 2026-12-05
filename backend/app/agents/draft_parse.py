"""Turn a growing ApplicationProposal JSON string into clean draft stream events."""

from __future__ import annotations

from typing import Any

from pydantic_core import from_json

_JSON_KEYS = ("email_subject", "email_paragraphs", "cv_highlights", "chunk_ids")


class DraftJsonStream:
    """Emit subject / paragraph / highlight events from incomplete JSON."""

    def __init__(self) -> None:
        self.failed = False
        self._fallback_sent = False
        self._subject = ""
        self._para_text: dict[int, str] = {}
        self._para_done: set[int] = set()
        self._highlights_done: set[int] = set()

    def push(self, visible: str, *, end: bool = False) -> list[dict[str, Any]]:
        if self.failed:
            return []
        blob = _json_prefix(visible)
        if blob is None:
            if end and visible.strip():
                return self._fallback()
            return []
        try:
            data = from_json(blob.encode("utf-8"), allow_partial="trailing-strings")
        except ValueError:
            return self._fallback()
        if not isinstance(data, dict):
            return self._fallback()
        return self._events(data, at_end=end)

    def _fallback(self) -> list[dict[str, Any]]:
        self.failed = True
        if self._fallback_sent:
            return []
        self._fallback_sent = True
        return [{"type": "fallback"}]

    def _events(self, data: dict[str, Any], *, at_end: bool) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        subject = data.get("email_subject")
        if isinstance(subject, str) and subject != self._subject:
            self._subject = subject
            events.append({"type": "subject", "text": subject})

        paragraphs = data.get("email_paragraphs")
        if not isinstance(paragraphs, list):
            paragraphs = []
        highlights_started = "cv_highlights" in data
        for index, item in enumerate(paragraphs):
            if not isinstance(item, dict):
                continue
            text = item.get("text")
            if not isinstance(text, str):
                continue
            if text != self._para_text.get(index, ""):
                self._para_text[index] = text
                events.append({"type": "paragraph_delta", "index": index, "text": text})
            last = index == len(paragraphs) - 1
            closed = (not last) or highlights_started or at_end
            if closed and index not in self._para_done:
                self._para_done.add(index)
                events.append(
                    {
                        "type": "paragraph_done",
                        "index": index,
                        "chunk_ids": _ids(item.get("chunk_ids")),
                    }
                )

        highlights = data.get("cv_highlights")
        if not isinstance(highlights, list):
            highlights = []
        for index, item in enumerate(highlights):
            if index in self._highlights_done or not isinstance(item, dict):
                continue
            text = item.get("text")
            if not isinstance(text, str):
                continue
            last = index == len(highlights) - 1
            if last and not at_end:
                continue
            self._highlights_done.add(index)
            events.append({"type": "highlight", "text": text, "chunk_ids": _ids(item.get("chunk_ids"))})
        return events


def looks_like_json_leak(events: list[dict[str, Any]]) -> bool:
    """True when a text field still looks like the raw proposal JSON."""
    for event in events:
        text = event.get("text")
        if not isinstance(text, str):
            continue
        if "{" in text or "}" in text:
            return True
        if any(key in text for key in _JSON_KEYS):
            return True
    return False


def _ids(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


def _json_prefix(text: str) -> str | None:
    start = text.find("{")
    if start < 0:
        return None
    return text[start:]
