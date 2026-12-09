"""Abstract base class interface for vector database storage and retrieval."""

from abc import ABC, abstractmethod
from typing import Any

from app.core.domain import CodeChunk, RetrievalResult


class BaseVectorStore(ABC):
    """Interface for vector store operations.

    Isolates vector storage specifics (ChromaDB, FAISS, Qdrant) behind a uniform API.
    """

    @abstractmethod
    def add_chunks(
        self,
        chunks: list[CodeChunk],
        embeddings: list[list[float]],
    ) -> None:
        """Store code chunks alongside their pre-computed vector embeddings.

        Args:
            chunks: List of CodeChunk objects to index.
            embeddings: Corresponding vector embeddings for each chunk.
        """
        ...

    @abstractmethod
    def search(
        self,
        query_embedding: list[float],
        repo_id: str,
        limit: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[RetrievalResult]:
        """Perform semantic search against indexed code chunks.

        Args:
            query_embedding: Embedding vector of the search query.
            repo_id: Repository ID to scope the search to.
            limit: Maximum number of matching chunks to return.
            filters: Optional metadata filtering criteria.

        Returns:
            List of RetrievalResult objects ordered by relevance score.
        """
        ...

    @abstractmethod
    def delete_repo(self, repo_id: str) -> None:
        """Remove all indexed chunks belonging to a repository.

        Args:
            repo_id: Repository identifier to delete.
        """
        ...

    @abstractmethod
    def repo_exists(self, repo_id: str) -> bool:
        """Check whether a repository has already been indexed.

        Args:
            repo_id: Repository identifier.

        Returns:
            True if repository chunks exist in the store, False otherwise.
        """
        ...

    @abstractmethod
    def count_chunks(self, repo_id: str | None = None) -> int:
        """Count the number of chunks stored, optionally filtered by repository.

        Args:
            repo_id: Optional repository identifier to filter by.

        Returns:
            Total number of matching chunks.
        """
        ...

    def get_repo_chunks(self, repo_id: str) -> list[CodeChunk]:
        """Return indexed chunks belonging to a repository for keyword/hybrid retrieval.

        Subclasses may override this method to expose stored chunks for BM25 scoring.
        """
        return []
