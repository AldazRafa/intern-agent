"""Embedding calls.

This module asks app.llm.client for vectors. It does not choose a vendor.
Default model is nomic-embed-text on Ollama. sentence-transformers (bge or
MiniLM) is an allowed local alternative selected with EMBEDDING_MODEL.
"""


def embed_texts(texts: list[str]) -> list[list[float]]:
    """TODO: return one vector per text via the shared LLM client."""
    raise NotImplementedError
