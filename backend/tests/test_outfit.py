"""Outfit mood board (#26). No model and no network: the diffusion call is never made."""

import pytest
from fastapi.testclient import TestClient

from app import outfit
from app.config import get_settings
from app.main import app

client = TestClient(app)


@pytest.fixture
def outfit_flag(monkeypatch: pytest.MonkeyPatch):
    def set_flag(value: str | None) -> None:
        if value is None:
            monkeypatch.delenv("OUTFIT_IMAGES", raising=False)
        else:
            monkeypatch.setenv("OUTFIT_IMAGES", value)
        get_settings.cache_clear()

    yield set_flag
    get_settings.cache_clear()


def test_off_by_default(outfit_flag) -> None:
    outfit_flag(None)
    assert client.get("/outfit/status").json() == {"enabled": False}
    response = client.post("/outfit/board", json={"dress_code": "formal"})
    assert response.status_code == 404


def test_flag_turns_it_on(outfit_flag) -> None:
    outfit_flag("1")
    assert client.get("/outfit/status").json() == {"enabled": True}


def test_unknown_dress_code_is_rejected(outfit_flag) -> None:
    outfit_flag("1")
    assert client.post("/outfit/board", json={"dress_code": "pyjamas"}).status_code == 422
    with pytest.raises(ValueError):
        outfit.build_prompt("pyjamas")


@pytest.mark.parametrize(
    ("code", "word"),
    [("formal", "suit"), ("business casual", "blazer"), ("smart casual", "sweater"), ("Casual", "t-shirt")],
)
def test_each_dress_code_has_a_flat_lay_prompt_and_the_negative_prompt(code: str, word: str) -> None:
    prompt, negative = outfit.build_prompt(code)
    assert word in prompt and "flat lay" in prompt
    for banned in ("people", "face", "hands", "text", "logo"):
        assert banned in negative


def test_label_is_added() -> None:
    image_module = pytest.importorskip("PIL.Image")
    image = image_module.new("RGB", (256, 256), "white")
    labelled = outfit.add_label(image)
    assert labelled.height > image.height
    # The caption strip is dark with white text on it.
    strip = labelled.crop((0, image.height, labelled.width, labelled.height)).convert("L")
    assert min(strip.getdata()) < 50 and max(strip.getdata()) > 200
    assert "AI-generated" in outfit.LABEL
