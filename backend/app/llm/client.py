"""Chat and embedding calls.

The rest of the backend must not import a vendor SDK. Configuration comes
from the environment (see .env.example):

- LLM_PROVIDER: ``ollama`` (default) or ``azure`` (optional fallback)
- OLLAMA_BASE_URL: default ``http://localhost:11434``
- LLM_MODEL: local instruct model, ``qwen2.5:7b`` or ``llama3.1:8b``
- EMBEDDING_MODEL: ``nomic-embed-text``, or a local bge / MiniLM model

Day-to-day generation uses Ollama. There is no paid OpenAI API. Azure is
optional and is reserved for the fine-tuning experiment and the demo
(about 30 EUR of student credits). Do not log API keys.

TODO: dispatch ``complete`` and ``embed`` to Ollama's HTTP API, and add an
Azure branch that runs only when LLM_PROVIDER is ``azure``.
"""


def complete(prompt: str) -> str:
    """TODO: generate text or a tool call with the configured chat model."""
    raise NotImplementedError


def embed(texts: list[str]) -> list[list[float]]:
    """TODO: embed texts with EMBEDDING_MODEL."""
    raise NotImplementedError
