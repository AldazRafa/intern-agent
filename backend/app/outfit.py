"""Optional interview outfit mood board from a dress code (#26).

Off by default. It runs only when OUTFIT_IMAGES=1. With a Gemini key the one
image comes from Gemini; any Gemini problem, or no key, uses local SD-Turbo
(requirements-outfit.txt). torch, diffusers, Pillow and google-genai are
imported inside the functions.

The images are flat-lays of clothes only: the prompts ask for no people and the
negative prompt bans people, faces, hands, text and logos. Every board carries
an "AI-generated" caption.

Run once from the repo root with the outfit venv:
    python backend/app/outfit.py "business casual" docs/img/outfit_board.jpg
"""

from __future__ import annotations

import logging
import re
import sys
import time
from functools import lru_cache
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import BaseModel, Field  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.llm.client import LLMUnavailableError, StructuredOutputError, complete_structured  # noqa: E402
from app.skills.loader import load_skill  # noqa: E402

MODEL_ID = "stabilityai/sd-turbo"
DRESS_CODES = ("formal", "business casual", "smart casual", "casual")
FITS = {"women": "womenswear", "men": "menswear", "neutral": "gender-neutral clothing"}
LABEL = "AI-generated outfit idea. Not a real person or product."
_LOG = logging.getLogger(__name__)


class OutfitItems(BaseModel):
    """Clothing items for one dress code, written by the chat model."""

    items: list[str] = Field(min_length=3, max_length=6)


def clean_style(style: str) -> str:
    """Drop newlines and surrounding whitespace. The caller rejects more than 80 characters."""
    return style.replace("\r", " ").replace("\n", " ").strip()


def build_prompt(dress_code: str, style: str = "", fit: str = "neutral") -> tuple[str, str]:
    """Return (prompt, negative prompt) for one dress code.

    An optional style is appended to the preset. The clothes-only rules stay after
    that line. An empty style leaves the preset unchanged. ``fit`` names the cut:
    womenswear, menswear, or gender-neutral clothing. The default is neutral.

    With the Claude API the small model picks the clothing items; the image is still drawn
    by SD-Turbo or Gemini, because Claude does not generate images. Items that name a person
    are dropped, and the fixed template from SKILL.md is the fallback.
    """
    key = dress_code.strip().lower().replace("-", " ")
    if key not in DRESS_CODES:
        raise ValueError(f"unknown dress code: {dress_code!r}")
    if fit not in FITS:
        raise ValueError(f"unknown fit: {fit!r}")
    _meta, body = load_skill("outfit-moodboard")
    lines = dict(line.split(": ", 1) for line in body.splitlines() if ": " in line)
    negative = lines["negative"]
    preset = lines.get(f"{fit} {key}", lines[key])
    # Women and men use the written list. A chat model keeps picking a suit and tie.
    if fit == "neutral" and get_settings().llm_provider == "anthropic":
        items = _claude_items(key, lines["designer"], negative)
        if items:
            prompt = (
                f"flat lay product photo of {', '.join(items)}, neatly arranged "
                "on a light grey background, soft studio light, top-down view"
            )
            return _append_style(_with_fit(prompt, fit), style), negative
    return _append_style(_with_fit(preset, fit), style), negative


def _with_fit(prompt: str, fit: str) -> str:
    """Name the cut once, in front of the arrangement line. Same text for Gemini and SD-Turbo."""
    phrase = FITS[fit]
    needle = ", neatly arranged"
    if needle in prompt:
        return prompt.replace(needle, f", {phrase}, neatly arranged", 1)
    return f"{prompt} {phrase}."


def _append_style(prompt: str, style: str) -> str:
    cleaned = clean_style(style)
    if not cleaned:
        return prompt
    return (
        f"{prompt} Style preference: {cleaned}. "
        "Clothes and accessories only. No people, no faces, no text."
    )


def _claude_items(dress_code: str, instruction: str, negative: str) -> list[str]:
    banned = [word.strip() for word in negative.split(",")]
    try:
        proposal = complete_structured(f"{instruction}\n\nDress code: {dress_code}", OutfitItems, small=True)
    except (LLMUnavailableError, StructuredOutputError):
        return []
    items = [item.strip()[:60] for item in proposal.items]
    return [item for item in items if item and not any(re.search(rf"\b{re.escape(word)}\b", item, re.I) for word in banned)]


def add_label(image, text: str = LABEL):
    """Return a copy of a PIL image with a dark caption strip at the bottom."""
    from PIL import Image, ImageDraw, ImageFont

    strip = max(28, image.height // 16)
    out = Image.new("RGB", (image.width, image.height + strip), "black")
    out.paste(image.convert("RGB"), (0, 0))
    font = ImageFont.load_default(size=strip // 2)
    ImageDraw.Draw(out).text((12, image.height + strip // 4), text, fill="white", font=font)
    return out


@lru_cache(maxsize=1)
def _pipeline():
    import torch
    from diffusers import AutoPipelineForText2Image

    if torch.cuda.is_available():
        device, dtype = "cuda", torch.float16
    elif torch.backends.mps.is_available():
        device, dtype = "mps", torch.float16
    else:
        device, dtype = "cpu", torch.float32
    pipe = AutoPipelineForText2Image.from_pretrained(MODEL_ID, torch_dtype=dtype, variant="fp16")
    return pipe.to(device)


def _gemini_first(settings) -> bool:
    """True when this board should try Gemini before SD-Turbo."""
    if settings.image_provider == "sd-turbo":
        return False
    return bool(settings.gemini_api_key.get_secret_value())


def _sd_image(prompt: str, negative: str, seed: int):
    """Draw one image with local SD-Turbo. Raises ImportError when torch is missing."""
    import torch

    pipe = _pipeline()
    start = time.perf_counter()
    # 2 steps with guidance 1.5: SD-Turbo needs guidance > 1 or the negative prompt is ignored.
    image = pipe(
        prompt=prompt,
        negative_prompt=negative,
        num_inference_steps=2,
        guidance_scale=1.5,
        generator=torch.Generator("cpu").manual_seed(seed),
    ).images[0]
    return image, time.perf_counter() - start


def generate_board(dress_code: str, style: str = "", seed: int = 0, fit: str = "neutral"):
    """Make one labelled flat-lay. Returns (PIL image, seconds)."""
    from app.outfit_gemini import GeminiImageError, failure_reason, generate_tiles

    prompt, negative = build_prompt(dress_code, style, fit)
    settings = get_settings()
    image = None
    seconds = 0.0
    if _gemini_first(settings):
        start = time.perf_counter()
        try:
            image = generate_tiles(prompt, negative, 1, settings)[0]
            seconds = time.perf_counter() - start
        except ImportError as exc:
            if "google" not in str(exc).lower() and "genai" not in str(exc).lower():
                raise
            _LOG.warning("Outfit images fell back to SD-Turbo (missing_package).")
        except GeminiImageError as exc:
            _LOG.warning("Outfit images fell back to SD-Turbo (%s).", failure_reason(exc))
    if image is None:
        image, seconds = _sd_image(prompt, negative, seed)
    return add_label(image), seconds


if __name__ == "__main__":
    code, target = sys.argv[1], Path(sys.argv[2])
    generate_board(code)  # warm-up: loads the model and compiles the MPS/CUDA kernels
    board, seconds = generate_board(code)
    board.resize((board.width // 2, board.height // 2)).save(target, quality=80)
    print(f"{seconds:.2f} s per image, saved {target} ({target.stat().st_size // 1024} KB)")
