"""LLM_PROVIDER=anthropic sends chat to the Claude API; nothing here calls the network."""

from types import SimpleNamespace

import pytest
from pydantic import BaseModel, SecretStr

from app.config import Settings
from app.llm import client as llm


class Skill(BaseModel):
    name: str


def _settings(key: str = "test-key") -> Settings:
    return Settings(_env_file=None, llm_provider="anthropic", claude_api_key=SecretStr(key), claude_api_effort="low")


class FakeMessages:
    def __init__(self, reply):
        self.reply = reply
        self.requests: list[dict] = []

    def create(self, **request):
        self.requests.append(request)
        return self.reply

    def parse(self, **request):
        self.requests.append(request)
        return self.reply


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch):
    def install(reply):
        messages = FakeMessages(reply)
        monkeypatch.setattr(llm, "_claude_client", lambda key, base_url: SimpleNamespace(beta=SimpleNamespace(messages=messages)))
        return messages

    return install


def test_complete_sends_the_claude_model_with_fallbacks_and_reads_text_blocks(fake) -> None:
    reply = SimpleNamespace(
        stop_reason="end_turn",
        content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text="Hello")],
    )
    messages = fake(reply)
    out = llm.complete("Hi", system="Be short.", settings=_settings())
    assert out.content == "Hello"
    request = messages.requests[0]
    assert request["model"] == "claude-sonnet-5-5"
    assert request["system"] == "Be short."
    assert request["fallbacks"] == "default" and request["betas"] == llm.CLAUDE_BETAS
    assert request["output_config"] == {"effort": "low"}
    assert "temperature" not in request


def test_a_refusal_gives_no_text(fake) -> None:
    fake(SimpleNamespace(stop_reason="refusal", content=[SimpleNamespace(type="text", text="partial")]))
    assert llm.complete("x", settings=_settings()).content == ""


def test_structured_output_uses_the_pydantic_schema(fake) -> None:
    llm._STRUCTURED_SEEN.clear()
    messages = fake(SimpleNamespace(stop_reason="end_turn", parsed_output=Skill(name="Python")))
    assert llm.complete_structured("x", Skill, settings=_settings()) == Skill(name="Python")
    assert messages.requests[0]["output_format"] is Skill


def test_no_valid_object_raises(fake) -> None:
    llm._STRUCTURED_SEEN.clear()
    fake(SimpleNamespace(stop_reason="end_turn", parsed_output=None))
    with pytest.raises(llm.StructuredOutputError):
        llm.complete_structured("x", Skill, settings=_settings())


def test_an_empty_key_is_a_clear_error() -> None:
    with pytest.raises(llm.LLMUnavailableError, match="CLAUDE_API_KEY"):
        llm.complete("x", settings=_settings(key=""))


def test_the_agent_gets_a_claude_chat_model() -> None:
    model = llm.chat_model(_settings())
    assert type(model).__name__ == "ChatAnthropic"
    assert model.model == "claude-sonnet-5-5"


def test_ollama_stays_the_default() -> None:
    assert Settings(_env_file=None).llm_provider == "ollama"


def test_the_api_address_is_pinned() -> None:
    assert Settings(_env_file=None).claude_api_base_url == "https://api.anthropic.com"


def test_the_same_structured_prompt_is_sent_once(fake) -> None:
    llm._STRUCTURED_SEEN.clear()
    messages = fake(SimpleNamespace(stop_reason="end_turn", parsed_output=Skill(name="SQL")))
    first = llm.complete_structured("same", Skill, settings=_settings())
    first.name = "changed by caller"
    assert llm.complete_structured("same", Skill, settings=_settings()) == Skill(name="SQL")
    llm.complete_structured("other", Skill, settings=_settings())
    assert len(messages.requests) == 2
    llm._STRUCTURED_SEEN.clear()


def test_replies_are_capped_at_4000_tokens(fake) -> None:
    messages = fake(SimpleNamespace(stop_reason="end_turn", content=[]))
    llm.complete("x", settings=_settings())
    assert messages.requests[0]["max_tokens"] == 4000



def test_small_classifications_use_haiku_without_fallbacks(fake) -> None:
    llm._STRUCTURED_SEEN.clear()
    messages = fake(SimpleNamespace(stop_reason="end_turn", parsed_output=Skill(name="ok")))
    llm.complete_structured("is this on topic?", Skill, settings=_settings(), small=True)
    request = messages.requests[0]
    assert request["model"] == "claude-haiku-5-5"
    assert "fallbacks" not in request and "betas" not in request
    llm._STRUCTURED_SEEN.clear()


def test_the_topic_check_is_marked_small(monkeypatch) -> None:
    seen = {}

    def fake_structured(prompt, schema, **kwargs):
        seen.update(kwargs)
        return schema(on_topic=True, reason="on topic")

    from app.guardrails import topic_guard

    monkeypatch.setattr(topic_guard, "complete_structured", fake_structured)
    topic_guard.check_topic("Which course teaches SQL?")
    assert seen.get("small") is True


def test_the_judge_runs_on_the_small_claude_model(monkeypatch) -> None:
    seen = {}

    def fake_structured(prompt, schema, **kwargs):
        seen.update(kwargs, prompt=prompt)
        return schema(present=True)

    monkeypatch.setattr(llm, "complete_structured", fake_structured)
    assert llm.guardian_flags("groundedness", context="ctx", assistant="ans", settings=_settings()) is True
    assert seen["small"] is True and "<assistant>\nans\n</assistant>" in seen["prompt"]


def test_claude_picks_outfit_items_and_people_words_are_dropped(monkeypatch) -> None:
    from app import outfit

    monkeypatch.setattr(outfit, "get_settings", lambda: _settings())
    monkeypatch.setattr(
        outfit,
        "complete_structured",
        lambda prompt, schema, **kwargs: schema(items=["navy wool blazer", "smiling person in shirt", "brown loafers"]),
    )
    prompt, negative = outfit.build_prompt("business casual")
    assert prompt.startswith("flat lay product photo of navy wool blazer, brown loafers")
    assert "person" not in prompt and "person" in negative


def test_outfit_falls_back_to_the_template_when_claude_fails(monkeypatch) -> None:
    from app import outfit

    def boom(*args, **kwargs):
        raise llm.LLMUnavailableError("down")

    monkeypatch.setattr(outfit, "get_settings", lambda: _settings())
    monkeypatch.setattr(outfit, "complete_structured", boom)
    prompt, _negative = outfit.build_prompt("formal")
    assert "dark navy suit jacket" in prompt
