"""Tests for IndexingService pipeline orchestrating ingestion, chunking, and storage."""

import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import chromadb
import pytest

from app.chunking.code_chunker import CodeChunker
from app.core.domain import RepoFile
from app.embeddings.base import BaseEmbeddingModel
from app.ingestion.github_client import GitHubClient
from app.ingestion.indexing_service import IndexingService
from app.vectorstore.chroma import ChromaVectorStore


class MockEmbedder(BaseEmbeddingModel):
    """Test embedder returning deterministic float vectors."""

    @property
    def dimension(self) -> int:
        return 8

    @property
    def model_name(self) -> str:
        return "mock-embedder-8d"

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[0.2] * 8 for _ in texts]

    def embed_query(self, query: str) -> list[float]:
        return [0.2] * 8


@pytest.fixture
def mock_github_client() -> GitHubClient:
    client = MagicMock(spec=GitHubClient)
    client.fetch_repository = AsyncMock()
    return client


@pytest.fixture
def ephemeral_store() -> ChromaVectorStore:
    client = chromadb.EphemeralClient()
    name = f"index_test_{uuid.uuid4().hex[:10]}"
    return ChromaVectorStore(client=client, collection_name=name)


@pytest.fixture
def indexing_service(
    mock_github_client: GitHubClient,
    ephemeral_store: ChromaVectorStore,
    tmp_path: Path,
) -> IndexingService:
    chunker = CodeChunker(chunk_size_lines=20, chunk_overlap_lines=5)
    embedder = MockEmbedder()
    return IndexingService(
        github_client=mock_github_client,
        chunker=chunker,
        embedding_model=embedder,
        vector_store=ephemeral_store,
        file_storage_dir=tmp_path / "files",
    )


@pytest.mark.asyncio
async def test_index_repository_success(
    indexing_service: IndexingService,
    mock_github_client: GitHubClient,
    ephemeral_store: ChromaVectorStore,
) -> None:
    # 2 sample repo files
    files = [
        RepoFile("app/main.py", "line 1\nline 2\nline 3\nline 4\nline 5", 35, "sha1"),
        RepoFile("app/utils.py", "def helper():\n    return True\n", 30, "sha2"),
    ]
    mock_github_client.fetch_repository.return_value = files

    result = await indexing_service.index_repository("https://github.com/owner/demo-repo")

    assert result.repo_id == "owner/demo-repo"
    assert result.files_indexed == 2
    assert result.chunks_indexed == 2
    assert result.already_indexed is False
    assert result.duration_seconds >= 0.0

    assert ephemeral_store.repo_exists("owner/demo-repo") is True
    assert ephemeral_store.count_chunks("owner/demo-repo") == 2


@pytest.mark.asyncio
async def test_index_repository_already_indexed_skips_fetch(
    indexing_service: IndexingService,
    mock_github_client: GitHubClient,
) -> None:
    files = [RepoFile("main.py", "x = 1", 5, "sha1")]
    mock_github_client.fetch_repository.return_value = files

    # First indexing
    res1 = await indexing_service.index_repository("owner/demo-repo")
    assert res1.already_indexed is False
    assert mock_github_client.fetch_repository.call_count == 1

    # Second indexing without force
    res2 = await indexing_service.index_repository("owner/demo-repo", force=False)
    assert res2.already_indexed is True
    assert res2.files_indexed == 0
    assert res2.chunks_indexed == 1
    # Verify GitHub fetch was NOT called a second time
    assert mock_github_client.fetch_repository.call_count == 1


@pytest.mark.asyncio
async def test_index_repository_force_reindexes(
    indexing_service: IndexingService,
    mock_github_client: GitHubClient,
    ephemeral_store: ChromaVectorStore,
) -> None:
    files_v1 = [RepoFile("main.py", "x = 1", 5, "sha1")]
    mock_github_client.fetch_repository.return_value = files_v1
    await indexing_service.index_repository("owner/demo-repo")

    # Update files for v2
    files_v2 = [
        RepoFile("main.py", "x = 2", 5, "sha2"),
        RepoFile("extra.py", "y = 3", 5, "sha3"),
    ]
    mock_github_client.fetch_repository.return_value = files_v2

    # Force re-index
    res = await indexing_service.index_repository("owner/demo-repo", force=True)
    assert res.already_indexed is False
    assert res.files_indexed == 2
    assert res.chunks_indexed == 2
    assert ephemeral_store.count_chunks("owner/demo-repo") == 2


@pytest.mark.asyncio
async def test_index_empty_repository(
    indexing_service: IndexingService,
    mock_github_client: GitHubClient,
) -> None:
    mock_github_client.fetch_repository.return_value = []
    res = await indexing_service.index_repository("owner/empty-repo")
    assert res.files_indexed == 0
    assert res.chunks_indexed == 0
    assert res.already_indexed is False


def test_delete_repository(
    indexing_service: IndexingService,
    ephemeral_store: ChromaVectorStore,
) -> None:
    indexing_service.delete_repository("https://github.com/owner/demo-repo")
    assert ephemeral_store.repo_exists("owner/demo-repo") is False
