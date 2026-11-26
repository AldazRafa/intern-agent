"""Local Chroma collection. The folder is gitignored."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import chromadb
from chromadb.config import Settings

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_PATH = _REPO_ROOT / "chroma_data"


class SuppliedEmbeddings:
    """Refuse Chroma's default ONNX model. Callers pass vectors themselves."""

    @staticmethod
    def name() -> str:
        return "supplied"

    def is_legacy(self) -> bool:
        """Chroma must not try to rebuild an embedding model from this config."""
        return True

    def __call__(self, input: list[str]) -> list[list[float]]:
        raise RuntimeError("Pass embeddings from app.rag.embeddings.")


def _client(path: Path | None) -> chromadb.PersistentClient:
    directory = path or _DEFAULT_PATH
    directory.mkdir(parents=True, exist_ok=True)
    return _open(str(directory))


@lru_cache(maxsize=8)
def _open(directory: str) -> chromadb.PersistentClient:
    """One client per folder for the whole process. Opening one costs about 80 ms."""
    return chromadb.PersistentClient(path=directory, settings=Settings(anonymized_telemetry=False))


def get_collection(name: str, path: Path | None = None):
    """Return the named collection. Cosine is set on the HNSW config."""
    client = _client(path)
    return client.get_or_create_collection(
        name=name,
        configuration={"hnsw": {"space": "cosine"}},
        embedding_function=SuppliedEmbeddings(),
    )


def reset_collection(name: str, path: Path | None = None) -> None:
    """Drop one collection so the next ingest starts empty."""
    client = _client(path)
    try:
        client.delete_collection(name)
    except Exception:
        return
