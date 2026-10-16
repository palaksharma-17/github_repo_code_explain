"""Tests for embedding and vector store interface abstractions."""

from typing import Any

import pytest

from app.core.domain import CodeChunk, RetrievalResult
from app.embeddings.base import BaseEmbeddingModel
from app.vectorstore.base import BaseVectorStore


class TestInterfaceContracts:
    """Ensure interfaces cannot be instantiated directly without implementations."""

    def test_base_embedding_model_cannot_be_instantiated(self) -> None:
        with pytest.raises(TypeError, match="Can't instantiate abstract class"):
            BaseEmbeddingModel()  # type: ignore[abstract]

    def test_base_vector_store_cannot_be_instantiated(self) -> None:
        with pytest.raises(TypeError, match="Can't instantiate abstract class"):
            BaseVectorStore()  # type: ignore[abstract]

    def test_concrete_embedding_implementation(self) -> None:
        class DummyEmbedder(BaseEmbeddingModel):
            @property
            def dimension(self) -> int:
                return 384

            @property
            def model_name(self) -> str:
                return "dummy-model"

            def embed_texts(self, texts: list[str]) -> list[list[float]]:
                return [[0.1] * 384 for _ in texts]

            def embed_query(self, query: str) -> list[float]:
                return [0.1] * 384

        embedder = DummyEmbedder()
        assert embedder.dimension == 384
        assert embedder.model_name == "dummy-model"
        assert len(embedder.embed_texts(["hello", "world"])) == 2
        assert len(embedder.embed_query("question")) == 384

    def test_concrete_vector_store_implementation(self) -> None:
        class DummyVectorStore(BaseVectorStore):
            def __init__(self) -> None:
                self.store: dict[str, list[CodeChunk]] = {}

            def add_chunks(self, chunks: list[CodeChunk], embeddings: list[list[float]]) -> None:
                for chunk in chunks:
                    self.store.setdefault(chunk.repo_id, []).append(chunk)

            def search(
                self,
                query_embedding: list[float],
                repo_id: str,
                limit: int = 5,
                filters: dict[str, Any] | None = None,
            ) -> list[RetrievalResult]:
                chunks = self.store.get(repo_id, [])[:limit]
                return [RetrievalResult(chunk=c, score=0.9) for c in chunks]

            def delete_repo(self, repo_id: str) -> None:
                self.store.pop(repo_id, None)

            def repo_exists(self, repo_id: str) -> bool:
                return repo_id in self.store and len(self.store[repo_id]) > 0

            def count_chunks(self, repo_id: str | None = None) -> int:
                if repo_id:
                    return len(self.store.get(repo_id, []))
                return sum(len(chunks) for chunks in self.store.values())

        store = DummyVectorStore()
        chunk = CodeChunk(
            repo_id="test/repo",
            file_path="foo.py",
            start_line=1,
            end_line=5,
            content="print(1)",
        )
        store.add_chunks([chunk], [[0.1] * 384])
        assert store.repo_exists("test/repo") is True
        assert store.count_chunks("test/repo") == 1
        results = store.search([0.1] * 384, repo_id="test/repo")
        assert len(results) == 1
        store.delete_repo("test/repo")
        assert store.repo_exists("test/repo") is False
