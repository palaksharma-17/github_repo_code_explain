"""Sentence-transformers embedding model implementation."""

from typing import Any

from app.embeddings.base import BaseEmbeddingModel


class SentenceTransformerEmbedder(BaseEmbeddingModel):
    """Local embedding model powered by HuggingFace sentence-transformers."""

    def __init__(
        self,
        model_name: str = "all-MiniLM-L6-v2",
        model_instance: Any | None = None,
    ) -> None:
        self._model_name = model_name
        self._model = model_instance
        self._dimension: int | None = None

    def _get_model(self) -> Any:
        """Lazy load SentenceTransformer model, preferring local HuggingFace cache first."""
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            try:
                self._model = SentenceTransformer(self._model_name, local_files_only=True)
            except Exception:
                self._model = SentenceTransformer(self._model_name)
        return self._model

    @property
    def dimension(self) -> int:
        """Vector dimension produced by the model."""
        if self._dimension is None:
            model = self._get_model()
            self._dimension = int(
                model.get_sentence_embedding_dimension()
                if hasattr(model, "get_sentence_embedding_dimension")
                else 384
            )
        return self._dimension

    @property
    def model_name(self) -> str:
        """Name or HuggingFace repo identifier of the model."""
        return self._model_name

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of text strings into normalized float vectors."""
        if not texts:
            return []

        model = self._get_model()
        embeddings = model.encode(
            texts,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return [vec.tolist() if hasattr(vec, "tolist") else list(vec) for vec in embeddings]

    def embed_query(self, query: str) -> list[float]:
        """Embed a single query string for semantic similarity search."""
        if not query.strip():
            raise ValueError("Query string cannot be empty")

        result = self.embed_texts([query])
        return result[0]
