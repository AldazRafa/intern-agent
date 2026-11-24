"""The four rankers (#13). No model is downloaded: the cross-encoder is always a fake."""

import logging
import sys
import types
from pathlib import Path

import pytest

from app.llm import client
from app.llm.client import RerankerUnavailableError
from app.matching.posting import Posting
from app.matching.rankers import METHODS, rank_postings, tokens
from app.rag.ingest import ingest_postings

_WORDS = ("c#", "java", "backend", "flower")


def _embed(texts: list[str]) -> list[list[float]]:
    return [[1.0 if word in text.lower() else 0.01 for word in _WORDS] for text in texts]


def _posting(id: str, title: str, requirements: list[str], description: str) -> Posting:
    return Posting(
        id=id, title=title, company="Fictional BV", city="Kortrijk", country="BE",
        type="internship", description=description, requirements=requirements,
    )


def _postings() -> list[Posting]:
    return [
        _posting("java", "Backend developer intern", ["Java", "Spring", "SQL"], "Build backend services for our web shop."),
        _posting("csharp", "Developer intern", ["C#", ".NET"], "Write C# code for a desktop tool."),
        _posting("florist", "Florist assistant", ["Flowers"], "Make flower bouquets."),
    ]


def _ranked(tmp_path: Path, method: str, **kwargs) -> list[str]:
    postings = _postings()
    ingest_postings(postings, path=tmp_path, embedder=_embed)
    ranked = rank_postings("C# backend developer", postings, path=tmp_path, embedder=_embed, method=method, **kwargs)
    return [posting.id for posting, _score in ranked]


def test_tokens_keep_programming_names_and_drop_stopwords() -> None:
    assert tokens("We zoeken een C#, C++ en .NET dev met Node.js. Also R and Go.") == [
        "zoeken", "c#", "c++", ".net", "dev", "node.js", "r", "go",
    ]


def test_bm25_puts_the_exact_c_sharp_posting_above_a_close_backend_one(tmp_path: Path) -> None:
    assert _ranked(tmp_path, "bm25")[0] == "csharp"


@pytest.mark.parametrize("method", METHODS)
def test_every_ranker_returns_every_posting_and_is_deterministic(tmp_path: Path, method: str) -> None:
    def fake(query: str, texts: list[str]) -> list[float]:
        return [0.9 if "Florist" in text else 0.1 for text in texts]

    first = _ranked(tmp_path, method, reranker=fake)
    assert sorted(first) == ["csharp", "florist", "java"]
    assert _ranked(tmp_path, method, reranker=fake) == first


def test_rerank_reorders_the_rrf_top(tmp_path: Path) -> None:
    def fake(query: str, texts: list[str]) -> list[float]:
        return [0.9 if "Florist" in text else 0.1 for text in texts]

    assert _ranked(tmp_path, "rerank", reranker=fake)[0] == "florist"


def test_rerank_falls_back_to_rrf_with_a_log_line(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    def missing(query: str, texts: list[str]) -> list[float]:
        raise RerankerUnavailableError("not installed")

    with caplog.at_level(logging.INFO, logger="app.matching.rankers"):
        order = _ranked(tmp_path, "rerank", reranker=missing)
    assert order == _ranked(tmp_path, "rrf")
    assert "Reranker unavailable" in caplog.text
    assert "ranker=rerank postings=3 ms=" in caplog.text


def test_client_rerank_raises_when_sentence_transformers_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    client._cross_encoder.cache_clear()
    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    with pytest.raises(RerankerUnavailableError):
        client.rerank("c#", ["C# developer"])
    client._cross_encoder.cache_clear()


def test_client_rerank_loads_the_model_once(monkeypatch: pytest.MonkeyPatch) -> None:
    loads: list[str] = []

    class FakeCrossEncoder:
        def __init__(self, name: str, max_length: int) -> None:
            loads.append(name)

        def predict(self, pairs, show_progress_bar: bool) -> list[float]:
            return [0.8 if "C#" in text else 0.2 for _query, text in pairs]

    client._cross_encoder.cache_clear()
    monkeypatch.setitem(sys.modules, "sentence_transformers", types.SimpleNamespace(CrossEncoder=FakeCrossEncoder))
    assert client.rerank("c#", ["C# developer", "Florist"]) == [0.8, 0.2]
    assert client.rerank("c#", ["Florist"]) == [0.2]
    assert loads == ["BAAI/bge-reranker-v2-m3"]
    client._cross_encoder.cache_clear()
