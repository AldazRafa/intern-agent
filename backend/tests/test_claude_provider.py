"""LLM_PROVIDER=anthropic sends chat to the Claude API; nothing here calls the network."""

import sys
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


def test_visible_text_keeps_text_blocks_and_real_newlines() -> None:
    blocks = [
        {"signature": "sig", "type": "thinking", "thinking": "plan"},
        {"type": "text", "text": "Hello\n\nWorld"},
    ]
    assert llm.visible_text(blocks) == "Hello\n\nWorld"
    assert "thinking" not in llm.visible_text(blocks)
    assert "signature" not in llm.visible_text(blocks)
    assert "\\n" not in llm.visible_text(blocks)
    leaked = str(blocks)
    assert "signature" in leaked
    assert llm.visible_text(leaked) == "Hello\n\nWorld"
    assert "\\n" not in llm.visible_text(leaked)
    assert llm.visible_text(blocks) != leaked


def test_stream_complete_forwards_only_text_deltas(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeStream:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def __iter__(self):
            yield SimpleNamespace(
                type="content_block_delta",
                delta=SimpleNamespace(type="thinking_delta", thinking="secret"),
            )
            yield SimpleNamespace(
                type="content_block_delta",
                delta=SimpleNamespace(type="text_delta", text="Hello\n\nWorld"),
            )

        def get_final_message(self):
            return SimpleNamespace(stop_reason="end_turn")

    monkeypatch.setattr(
        llm,
        "_claude_client",
        lambda key, base_url: SimpleNamespace(
            beta=SimpleNamespace(messages=SimpleNamespace(stream=lambda **_k: FakeStream()))
        ),
    )
    text = "".join(llm.stream_complete("Hi", settings=_settings()))
    assert text == "Hello\n\nWorld"
    assert "thinking" not in text and "secret" not in text
    assert "\\n" not in text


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


def test_an_empty_key_is_a_clear_error_when_fallback_is_off() -> None:
    settings = _settings(key="")
    settings = settings.model_copy(update={"llm_fallback": "none"})
    with pytest.raises(llm.LLMUnavailableError, match="CLAUDE_API_KEY"):
        llm.complete("x", settings=settings)


def test_an_empty_key_uses_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict = {}

    def post(path, payload, settings):
        seen["model"] = payload["model"]
        return {"message": {"content": "from ollama"}}

    monkeypatch.setattr(llm, "_post_json", post)
    out = llm.complete("x", settings=_settings(key=""))
    assert out.content == "from ollama"
    assert seen["model"] == "qwen3:8b"
    configured, active, reason = llm.provider_status(_settings(key=""))
    assert (configured, active, reason) == ("anthropic", "ollama", "empty_key")


def test_a_rejected_key_uses_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    class AuthenticationError(Exception):
        status_code = 401

    monkeypatch.setattr(llm, "_claude_client", lambda key, url: (_ for _ in ()).throw(AuthenticationError("no")))
    monkeypatch.setattr(llm, "_post_json", lambda path, payload, settings: {"message": {"content": "local"}})
    assert llm.complete("x", settings=_settings()).content == "local"
    assert llm.provider_status(_settings())[2] == "auth"


def test_an_overload_with_status_200_or_no_status_uses_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    class APIStatusError(Exception):
        def __init__(self, status, kind: str) -> None:
            self.status_code = status
            self.body = {"type": "error", "error": {"type": kind, "message": "Overloaded"}}

    def fail(status, kind: str):
        monkeypatch.setattr(
            llm,
            "_claude_client",
            lambda key, url: (_ for _ in ()).throw(APIStatusError(status, kind)),
        )
        monkeypatch.setattr(llm, "_post_json", lambda path, payload, settings: {"message": {"content": "local"}})
        assert llm.complete("x", settings=_settings()).content == "local"
        assert llm.provider_status(_settings())[2] == "http_5xx"
        llm._STATUS["active"] = None
        llm._STATUS["reason"] = None

    fail(200, "overloaded_error")
    fail(None, "api_error")


def test_a_server_error_uses_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    class APIStatusError(Exception):
        status_code = 503

    monkeypatch.setattr(llm, "_claude_client", lambda key, url: (_ for _ in ()).throw(APIStatusError("down")))
    monkeypatch.setattr(llm, "_post_json", lambda path, payload, settings: {"message": {"content": "local"}})
    assert llm.complete("x", settings=_settings()).content == "local"
    assert llm.provider_status(_settings())[2] == "http_5xx"


def test_chat_model_uses_ollama_when_the_package_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    import builtins

    real_import = builtins.__import__

    def blocked(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "langchain_anthropic":
            raise ImportError("no module")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", blocked)
    model = llm.chat_model(_settings())
    assert type(model).__name__ == "ChatOllama"
    assert llm.provider_status(_settings())[2] == "missing_package"


def test_a_connection_error_uses_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    class APIConnectionError(Exception):
        pass

    monkeypatch.setattr(llm, "_claude_client", lambda key, url: (_ for _ in ()).throw(APIConnectionError("down")))
    monkeypatch.setattr(llm, "_post_json", lambda path, payload, settings: {"message": {"content": "local"}})
    assert llm.complete("x", settings=_settings()).content == "local"
    assert llm.provider_status(_settings())[2] == "connection"


def test_a_refusal_does_not_fall_back(fake, monkeypatch: pytest.MonkeyPatch) -> None:
    fake(SimpleNamespace(stop_reason="refusal", content=[SimpleNamespace(type="text", text="partial")]))

    def post(*args, **kwargs):
        raise AssertionError("a refusal must stay on Claude")

    monkeypatch.setattr(llm, "_post_json", post)
    assert llm.complete("x", settings=_settings()).content == ""
    assert llm.provider_status(_settings())[2] is None


def test_a_bad_request_does_not_fall_back(monkeypatch: pytest.MonkeyPatch) -> None:
    class APIStatusError(Exception):
        status_code = 400

    monkeypatch.setattr(llm, "_claude_client", lambda key, url: (_ for _ in ()).throw(APIStatusError("bad")))

    def post(*args, **kwargs):
        raise AssertionError("an invalid request must not be sent to Ollama")

    monkeypatch.setattr(llm, "_post_json", post)
    with pytest.raises(RuntimeError, match="HTTP 400"):
        llm.complete("x", settings=_settings())


def test_fallback_none_keeps_the_hard_error(monkeypatch: pytest.MonkeyPatch) -> None:
    class APIConnectionError(Exception):
        pass

    monkeypatch.setattr(llm, "_claude_client", lambda key, url: (_ for _ in ()).throw(APIConnectionError("down")))
    settings = _settings().model_copy(update={"llm_fallback": "none"})
    with pytest.raises(llm.LLMUnavailableError, match="not reachable"):
        llm.complete("x", settings=settings)


def test_a_small_call_falls_back_to_qwen(monkeypatch: pytest.MonkeyPatch) -> None:
    class RateLimitError(Exception):
        status_code = 429

    seen: dict = {}

    def client(key, url):
        class Messages:
            def parse(self, **request):
                raise RateLimitError("slow")

        return SimpleNamespace(beta=SimpleNamespace(messages=Messages()))

    def post(path, payload, settings):
        seen["model"] = payload["model"]
        return {"message": {"content": '{"name": "SQL"}'}}

    monkeypatch.setattr(llm, "_claude_client", client)
    monkeypatch.setattr(llm, "_post_json", post)
    llm._STRUCTURED_SEEN.clear()
    assert llm.complete_structured("x", Skill, settings=_settings(), small=True) == Skill(name="SQL")
    assert seen["model"] == "qwen3:8b"
    assert llm.provider_status(_settings())[2] == "rate_limit"
    llm._STRUCTURED_SEEN.clear()


def test_embeddings_always_use_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    def client(*args, **kwargs):
        raise AssertionError("embeddings must not call Claude")

    monkeypatch.setattr(llm, "_claude_client", client)
    monkeypatch.setattr(
        llm,
        "_post_json",
        lambda path, payload, settings: {"embeddings": [[0.1, 0.2]]} if path == "/api/embed" else {},
    )
    assert llm.embed(["hello"], settings=_settings()) == [[0.1, 0.2]]


def test_a_missing_package_uses_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    def client(key, url):
        raise llm._ClaudeProblem(
            "missing_package",
            llm.LLMUnavailableError("pip install -r requirements.txt"),
        )

    monkeypatch.setattr(llm, "_claude_client", client)
    monkeypatch.setattr(llm, "_post_json", lambda path, payload, settings: {"message": {"content": "local"}})
    assert llm.complete("x", settings=_settings()).content == "local"
    assert llm.provider_status(_settings())[2] == "missing_package"


def test_chat_model_uses_ollama_when_the_key_is_empty() -> None:
    model = llm.chat_model(_settings(key=""))
    assert type(model).__name__ == "ChatOllama"


def test_chat_model_retries_one_step_on_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    class AuthenticationError(Exception):
        status_code = 401

    class Claude:
        def bind_tools(self, tools, **kwargs):
            return self

        def invoke(self, *args, **kwargs):
            raise AuthenticationError("no")

    class Ollama:
        def __init__(self) -> None:
            self.calls = 0

        def bind_tools(self, tools, **kwargs):
            return self

        def invoke(self, *args, **kwargs):
            self.calls += 1
            return "from-ollama"

    ollama = Ollama()
    model = llm._FallbackChat(claude=Claude(), ollama=ollama, app_settings=_settings())
    assert model.bind_tools([{"name": "get_passport"}]).invoke("hi") == "from-ollama"
    assert ollama.calls == 1
    assert llm.provider_status(_settings())[2] == "auth"


def test_the_agent_gets_a_claude_chat_model(monkeypatch: pytest.MonkeyPatch) -> None:
    class ChatAnthropic:
        def __init__(self, **kwargs):
            self.model = kwargs["model"]
            self.kwargs = kwargs

    monkeypatch.setitem(sys.modules, "langchain_anthropic", SimpleNamespace(ChatAnthropic=ChatAnthropic))
    model = llm.chat_model(_settings())
    assert model.claude.model == "claude-sonnet-5-5"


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
