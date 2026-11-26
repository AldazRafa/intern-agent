"""Optional interview outfit mood board from a dress code (#26).

Off by default. It runs only when OUTFIT_IMAGES=1 and the extra packages from
requirements-outfit.txt are installed. torch, diffusers and Pillow are imported
inside the functions, so the app and CI never need them.

The images are flat-lays of clothes only: the prompts ask for no people and the
negative prompt bans people, faces, hands, text and logos. Every board carries
an "AI-generated" caption.

Run once from the repo root with the outfit venv:
    python backend/app/outfit.py "business casual" docs/img/outfit_board.jpg
"""

from __future__ import annotations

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
LABEL = "AI-generated outfit idea. Not a real person or product."


class OutfitItems(BaseModel):
    """Clothing items for one dress code, written by the chat model."""

    items: list[str] = Field(min_length=3, max_length=6)


def build_prompt(dress_code: str) -> tuple[str, str]:
    """Return (prompt, negative prompt) for one dress code.

    With the Claude API the small model picks the clothing items; the image is still drawn
    by SD-Turbo, because Claude does not generate images. Items that name a person are
    dropped, and the fixed template from SKILL.md is the fallback.
    """
    key = dress_code.strip().lower().replace("-", " ")
    if key not in DRESS_CODES:
        raise ValueError(f"unknown dress code: {dress_code!r}")
    _meta, body = load_skill("outfit-moodboard")
    lines = dict(line.split(": ", 1) for line in body.splitlines() if ": " in line)
    negative = lines["negative"]
    if get_settings().llm_provider == "anthropic":
        items = _claude_items(key, lines["designer"], negative)
        if items:
            return f"flat lay product photo of {', '.join(items)}, neatly arranged on a light grey background, soft studio light, top-down view", negative
    return lines[key], negative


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


def generate_board(dress_code: str, images: int = 4, seed: int = 0):
    """Make a 2x2 labelled board. Returns (PIL image, seconds per image)."""
    import torch
    from PIL import Image

    prompt, negative = build_prompt(dress_code)
    pipe = _pipeline()
    start = time.perf_counter()
    # 2 steps with guidance 1.5: SD-Turbo needs guidance > 1 or the negative prompt is ignored.
    tiles = pipe(
        prompt=[prompt] * images,
        negative_prompt=[negative] * images,
        num_inference_steps=2,
        guidance_scale=1.5,
        generator=torch.Generator("cpu").manual_seed(seed),
    ).images
    per_image = (time.perf_counter() - start) / images
    size = tiles[0].width
    grid = Image.new("RGB", (size * 2, size * ((images + 1) // 2)), "white")
    for i, tile in enumerate(tiles):
        grid.paste(tile, ((i % 2) * size, (i // 2) * size))
    return add_label(grid), per_image


if __name__ == "__main__":
    code, target = sys.argv[1], Path(sys.argv[2])
    generate_board(code)  # warm-up: loads the model and compiles the MPS/CUDA kernels
    board, seconds = generate_board(code)
    board.resize((board.width // 2, board.height // 2)).save(target, quality=80)
    print(f"{seconds:.2f} s per image, saved {target} ({target.stat().st_size // 1024} KB)")
