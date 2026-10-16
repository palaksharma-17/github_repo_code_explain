"""Abstract base class interface for embedding providers."""

from abc import ABC, abstractmethod


class BaseEmbeddingModel(ABC):
    """Interface for embedding models.

    Allows swapping local sentence-transformers with alternative providers without
    changing business logic.
    """

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Vector dimensionality produced by this model."""
        ...

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Unique identifier or name of the underlying embedding model."""
        ...

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of text strings into vector representations.

        Args:
            texts: List of text strings to embed.

        Returns:
            List of float vectors, each of length self.dimension.
        """
        ...

    @abstractmethod
    def embed_query(self, query: str) -> list[float]:
        """Embed a single query string for semantic search.

        Args:
            query: User search query or question.

        Returns:
            Vector of floats of length self.dimension.
        """
        ...
