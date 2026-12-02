"""Gemini tiles for the outfit board. Imported only when a key is set.

The key is passed into the client. It is never logged. A missing package, a
429, or any other API error becomes GeminiImageError so the caller can use
SD-Turbo instead.
"""

from __future__ import annotations

import base64
import io

from app.config import Settings


class GeminiImageError(RuntimeError):
    """Gemini could not draw the tiles. ``reason`` is safe to log."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def failure_reason(exc: BaseException) -> str:
    """A short reason with no key and no prompt."""
    if isinstance(exc, GeminiImageError):
        return exc.reason
    for attr in ("status_code", "code"):
        if getattr(exc, attr, None) == 429:
            return "429"
    name = type(exc).__name__.lower()
    if "quota" in name or "ratelimit" in name or "resourceexhausted" in name:
        return "quota"
    return "error"


def _reason_from(exc: BaseException) -> str:
    if failure_reason(exc) == "429":
        return "429"
    text = str(exc).lower()
    if "quota" in text or "resource_exhausted" in text:
        return "quota"
    return "error"


def _image_bytes(data: str | bytes) -> bytes:
    if isinstance(data, str):
        return base64.b64decode(data)
    raw = bytes(data)
    if raw.startswith(b"\xff\xd8") or raw.startswith(b"\x89PNG"):
        return raw
    try:
        return base64.b64decode(raw, validate=True)
    except Exception:
        return raw


def generate_tiles(prompt: str, negative: str, count: int, settings: Settings):
    """Draw ``count`` 1K square tiles. Raises GeminiImageError on any failure."""
    try:
        from google import genai
        from PIL import Image
    except ImportError as exc:
        raise GeminiImageError("missing_package") from exc

    text = f"{prompt}\nDo not include: {negative}."
    try:
        client = genai.Client(api_key=settings.gemini_api_key.get_secret_value())
        tiles = []
        for _ in range(count):
            interaction = client.interactions.create(
                model=settings.gemini_image_model,
                input=text,
                response_format={
                    "type": "image",
                    "mime_type": "image/jpeg",
                    "aspect_ratio": "1:1",
                    "image_size": "1K",
                },
            )
            image = getattr(interaction, "output_image", None)
            data = getattr(image, "data", None)
            if not data:
                raise GeminiImageError("error")
            raw = _image_bytes(data)
            tiles.append(Image.open(io.BytesIO(raw)).convert("RGB"))
        return tiles
    except GeminiImageError:
        raise
    except Exception as exc:
        raise GeminiImageError(_reason_from(exc)) from exc
