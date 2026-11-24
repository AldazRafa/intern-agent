"""Fence untrusted text so a model treats it as data, not as instructions."""

from __future__ import annotations

import re

_TAG = re.compile(
    r"</?\s*(?:document|external_data|untrusted)\b[^>]*>",
    re.IGNORECASE,
)


def wrap_document(chunk_id: str, source: str, text: str) -> str:
    """Wrap one CV chunk. The id and source stay outside the untrusted text."""
    return (
        f'<document id="{_attr(chunk_id)}" source="{_attr(source)}">\n'
        f"{_escape_tags(text)}\n"
        "</document>"
    )


def wrap_external(tool_name: str, payload: str) -> str:
    """Wrap one tool result or one student question."""
    return (
        f'<external_data tool="{_attr(tool_name)}">\n'
        f"{_escape_tags(payload)}\n"
        "</external_data>"
    )


def escape_tags(text: str) -> str:
    """Turn a fence tag inside the payload into text, so it cannot close the fence.

    Neutralises ``<document>``, ``<external_data>`` and ``<untrusted>`` (and
    their closing tags). Other angle brackets stay as written.
    """

    def replace(match: re.Match[str]) -> str:
        return match.group(0).replace("<", "&lt;").replace(">", "&gt;")

    return _TAG.sub(replace, text)


def _escape_tags(text: str) -> str:
    return escape_tags(text)


def _attr(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("<", "")
        .replace(">", "")
    )
