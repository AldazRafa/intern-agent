"""Outfit mood board (#26). No model and no network: the diffusion call is never made."""

import base64
import io
import logging
import sys
import types

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app import outfit, outfit_gemini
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


def _settings(monkeypatch: pytest.MonkeyPatch, **overrides: object) -> None:
    values: dict[str, object] = {
        "image_provider": "auto",
        "gemini_api_key": SecretStr(""),
        "gemini_image_model": "gemini-3.1-flash-lite-image",
        "llm_provider": "ollama",
    }
    values.update(overrides)
    monkeypatch.setattr(outfit, "get_settings", lambda: types.SimpleNamespace(**values))
    get_settings.cache_clear()


def _squares(image_module, color: str, count: int, size: int = 32):
    return [image_module.new("RGB", (size, size), color) for _ in range(count)]


def _jpeg_bytes(image_module) -> bytes:
    buffer = io.BytesIO()
    image_module.new("RGB", (32, 32), "white").save(buffer, "JPEG")
    return buffer.getvalue()


def test_empty_key_uses_one_sd_turbo_image(monkeypatch: pytest.MonkeyPatch) -> None:
    image_module = pytest.importorskip("PIL.Image")
    calls = {"sd": 0}

    def sd(prompt: str, negative: str, seed: int):
        calls["sd"] += 1
        assert "flat lay" in prompt
        return image_module.new("RGB", (32, 32), "blue"), 0.1

    def gemini(*_args, **_kwargs):
        raise AssertionError("Gemini should not be called")

    monkeypatch.setattr(outfit, "_sd_image", sd)
    monkeypatch.setattr(outfit_gemini, "generate_tiles", gemini)
    _settings(monkeypatch)
    board, _seconds = outfit.generate_board("formal")
    assert calls["sd"] == 1
    assert board.width == 32 and board.height > 32


def test_sd_turbo_provider_skips_gemini_even_with_a_key(monkeypatch: pytest.MonkeyPatch) -> None:
    image_module = pytest.importorskip("PIL.Image")
    calls = {"sd": 0}

    def sd(prompt: str, negative: str, seed: int):
        calls["sd"] += 1
        return image_module.new("RGB", (32, 32), "blue"), 0.1

    monkeypatch.setattr(outfit, "_sd_image", sd)
    monkeypatch.setattr(outfit_gemini, "generate_tiles", lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("gemini")))
    _settings(monkeypatch, image_provider="sd-turbo", gemini_api_key=SecretStr("gemini-test-key-do-not-log"))
    outfit.generate_board("casual")
    assert calls["sd"] == 1


def test_gemini_bytes_make_a_labelled_jpeg_board(monkeypatch: pytest.MonkeyPatch) -> None:
    image_module = pytest.importorskip("PIL.Image")

    def tiles(prompt: str, negative: str, count: int, _settings_obj: object):
        assert count == 1
        assert "flat lay" in prompt
        assert "face" in negative
        return _squares(image_module, "red", count)

    monkeypatch.setattr(outfit_gemini, "generate_tiles", tiles)
    monkeypatch.setattr(outfit, "_sd_image", lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("sd")))
    _settings(monkeypatch, gemini_api_key=SecretStr("gemini-test-key-do-not-log"))
    board, _seconds = outfit.generate_board("business casual")
    assert board.width == 32 and board.height > 32
    buffer = io.BytesIO()
    board.save(buffer, "JPEG")
    assert buffer.getvalue().startswith(b"\xff\xd8")


@pytest.mark.parametrize("reason", ["429", "error"])
def test_gemini_errors_fall_back_to_sd_turbo(reason: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    image_module = pytest.importorskip("PIL.Image")
    key = "gemini-test-key-do-not-log"

    def tiles(*_args, **_kwargs):
        raise outfit_gemini.GeminiImageError(reason)

    def sd(prompt: str, negative: str, seed: int):
        return image_module.new("RGB", (32, 32), "blue"), 0.2

    monkeypatch.setattr(outfit_gemini, "generate_tiles", tiles)
    monkeypatch.setattr(outfit, "_sd_image", sd)
    _settings(monkeypatch, gemini_api_key=SecretStr(key))
    with caplog.at_level(logging.WARNING):
        board, _seconds = outfit.generate_board("smart casual")
    assert board.width == 32
    assert reason in caplog.text
    assert key not in caplog.text


def test_sd_turbo_import_error_still_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    def sd(*_args, **_kwargs):
        raise ImportError("No module named 'torch'")

    monkeypatch.setattr(outfit_gemini, "generate_tiles", lambda *_a, **_k: (_ for _ in ()).throw(outfit_gemini.GeminiImageError("429")))
    monkeypatch.setattr(outfit, "_sd_image", sd)
    _settings(monkeypatch, gemini_api_key=SecretStr("gemini-test-key-do-not-log"))
    with pytest.raises(ImportError):
        outfit.generate_board("formal")


def _install_fake_genai(monkeypatch: pytest.MonkeyPatch, create) -> dict[str, object]:
    seen: dict[str, object] = {}

    class Client:
        def __init__(self, api_key: str) -> None:
            seen["api_key"] = api_key
            self.interactions = types.SimpleNamespace(create=create)

    google = types.ModuleType("google")
    genai = types.ModuleType("google.genai")
    genai.Client = Client
    google.genai = genai
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.genai", genai)
    return seen


def test_gemini_helper_decodes_the_official_response(monkeypatch: pytest.MonkeyPatch) -> None:
    image_module = pytest.importorskip("PIL.Image")
    jpeg = _jpeg_bytes(image_module)

    def create(**kwargs):
        seen["call"] = kwargs

        class Output:
            data = base64.b64encode(jpeg).decode()

        return types.SimpleNamespace(output_image=Output())

    seen = _install_fake_genai(monkeypatch, create)
    settings = types.SimpleNamespace(
        gemini_api_key=SecretStr("gemini-test-key-do-not-log"),
        gemini_image_model="gemini-3.1-flash-lite-image",
    )
    tiles = outfit_gemini.generate_tiles("flat lay of a navy suit", "person, face, hands", 2, settings)
    call = seen["call"]
    assert seen["api_key"] == "gemini-test-key-do-not-log"
    assert call["model"] == "gemini-3.1-flash-lite-image"
    assert call["response_format"] == {
        "type": "image",
        "mime_type": "image/jpeg",
        "aspect_ratio": "1:1",
        "image_size": "1K",
    }
    assert "face" in call["input"] and "person" in call["input"]
    assert len(tiles) == 2 and tiles[0].size == (32, 32)


def test_gemini_helper_maps_429_and_other_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    class Limited(Exception):
        status_code = 429

    def create(**_kwargs):
        raise Limited("quota")

    _install_fake_genai(monkeypatch, create)
    settings = types.SimpleNamespace(
        gemini_api_key=SecretStr("gemini-test-key-do-not-log"),
        gemini_image_model="gemini-3.1-flash-lite-image",
    )
    with pytest.raises(outfit_gemini.GeminiImageError) as rate_limit:
        outfit_gemini.generate_tiles("flat lay", "face", 1, settings)
    assert rate_limit.value.reason == "429"
    assert "gemini-test-key-do-not-log" not in str(rate_limit.value)

    def boom(**_kwargs):
        raise RuntimeError("upstream")

    _install_fake_genai(monkeypatch, boom)
    with pytest.raises(outfit_gemini.GeminiImageError) as generic:
        outfit_gemini.generate_tiles("flat lay", "face", 1, settings)
    assert generic.value.reason == "error"


def test_style_is_appended_and_the_safety_rules_stay_after_it() -> None:
    plain, negative = outfit.build_prompt("formal")
    assert outfit.build_prompt("formal", "")[0] == plain
    assert outfit.build_prompt("formal", " \n\t ")[0] == plain
    styled, same_negative = outfit.build_prompt("formal", " minimal, dark colours\n")
    assert same_negative == negative
    marker = "Style preference: minimal, dark colours."
    assert marker in styled
    assert styled.index(marker) < styled.lower().index("no people", styled.index(marker))
    assert "no faces" in styled[styled.index(marker):]
    assert "no text" in styled[styled.index(marker):]


@pytest.mark.parametrize(
    ("fit", "phrase"),
    [("women", "womenswear"), ("men", "menswear"), ("neutral", "gender-neutral clothing")],
)
def test_each_fit_names_the_cut(fit: str, phrase: str) -> None:
    prompt, negative = outfit.build_prompt("formal", "linen", fit)
    assert phrase in prompt
    assert "Style preference: linen." in prompt
    assert prompt.index(phrase) < prompt.index("Style preference:")
    assert "no people" in prompt.lower() and "no faces" in prompt.lower()
    assert "people" in negative


def test_women_formal_lists_womenswear_not_a_tie_and_oxfords() -> None:
    prompt, _negative = outfit.build_prompt("formal", fit="women")
    assert "blouse" in prompt and "pumps" in prompt
    assert "tie" not in prompt and "oxford" not in prompt


def test_the_default_fit_is_neutral() -> None:
    assert outfit.build_prompt("formal")[0] == outfit.build_prompt("formal", fit="neutral")[0]
    assert "gender-neutral clothing" in outfit.build_prompt("business casual")[0]


def test_an_invalid_fit_is_rejected(outfit_flag) -> None:
    outfit_flag("1")
    assert client.post("/outfit/board", json={"dress_code": "formal", "fit": "kids"}).status_code == 422
    with pytest.raises(ValueError):
        outfit.build_prompt("formal", fit="kids")


def test_style_over_80_characters_is_rejected(outfit_flag) -> None:
    outfit_flag("1")
    response = client.post("/outfit/board", json={"dress_code": "formal", "style": "x" * 81})
    assert response.status_code == 422


def test_a_plain_exception_from_gemini_uses_sd_turbo(monkeypatch: pytest.MonkeyPatch) -> None:
    image_module = pytest.importorskip("PIL.Image")
    calls = {"sd": 0}

    def create(**_kwargs):
        raise Exception("sdk blew up")

    def sd(prompt: str, negative: str, seed: int):
        calls["sd"] += 1
        return image_module.new("RGB", (32, 32), "blue"), 0.1

    _install_fake_genai(monkeypatch, create)
    monkeypatch.setattr(outfit, "_sd_image", sd)
    _settings(monkeypatch, gemini_api_key=SecretStr("gemini-test-key-do-not-log"))
    board, _seconds = outfit.generate_board("formal")
    assert calls["sd"] == 1
    assert board.width == 32


def test_a_reply_with_no_image_is_a_gemini_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def create(**_kwargs):
        return types.SimpleNamespace(output_image=None)

    _install_fake_genai(monkeypatch, create)
    settings = types.SimpleNamespace(
        gemini_api_key=SecretStr("gemini-test-key-do-not-log"),
        gemini_image_model="gemini-3.1-flash-lite-image",
    )
    with pytest.raises(outfit_gemini.GeminiImageError) as missing:
        outfit_gemini.generate_tiles("flat lay", "face", 1, settings)
    assert missing.value.reason == "error"
