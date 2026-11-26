"""The slow parts of a search are done once per process, not per call."""

from app.rag import embeddings, vector_store


def test_the_chroma_client_is_opened_once_per_folder(tmp_path) -> None:
    assert vector_store._client(tmp_path) is vector_store._client(tmp_path)
    assert vector_store._client(tmp_path / "other") is not vector_store._client(tmp_path)


def test_a_repeated_query_is_embedded_once(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake(texts):
        calls.append(texts)
        return [[float(len(text)), 1.0] for text in texts]

    monkeypatch.setattr(embeddings, "embed", fake)
    embeddings._embed_one.cache_clear()
    first = embeddings.embed_texts(["python sql"])
    second = embeddings.embed_texts(["python sql"])
    assert first == second == [[10.0, 1.0]]
    assert calls == [["python sql"]]
    embeddings.embed_texts(["a", "b"])
    assert calls[-1] == ["a", "b"]
    embeddings._embed_one.cache_clear()
