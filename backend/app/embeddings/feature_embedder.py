"""Local zero-dependency feature embedder for offline environments and benchmarking."""

from sklearn.feature_extraction.text import HashingVectorizer

from app.embeddings.base import BaseEmbeddingModel


class LocalFeatureEmbedder(BaseEmbeddingModel):
    """Deterministic hashing-based text embedder requiring zero external downloads."""

    def __init__(self, dimension: int = 256, model_name: str = "local-hashing-embedder") -> None:
        self._dimension = dimension
        self._model_name = model_name
        self._vectorizer = HashingVectorizer(
            n_features=dimension,
            alternate_sign=False,
            norm="l2",
            lowercase=True,
            token_pattern=r"(?u)\b[A-Za-z_][A-Za-z0-9_]*\b",
        )

    @property
    def dimension(self) -> int:
        return self._dimension

    @property
    def model_name(self) -> str:
        return self._model_name

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        sparse_matrix = self._vectorizer.transform(texts)
        dense_array = sparse_matrix.toarray()
        return [row.tolist() for row in dense_array]

    def embed_query(self, query: str) -> list[float]:
        if not query.strip():
            raise ValueError("Query string cannot be empty")
        return self.embed_texts([query])[0]
