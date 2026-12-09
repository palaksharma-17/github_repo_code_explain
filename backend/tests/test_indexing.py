"""Tests for IndexingService pipeline orchestrating ingestion, chunking, and storage."""

import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import chromadb
import httpx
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
def mock_github_client() -> MagicMock:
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
    mock_github_client: MagicMock,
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
    mock_github_client: MagicMock,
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
    assert result.chunks_indexed == 3  # 2 code chunks + 1 repo_map chunk
    assert result.already_indexed is False
    assert result.duration_seconds >= 0.0

    assert ephemeral_store.repo_exists("owner/demo-repo") is True
    assert ephemeral_store.count_chunks("owner/demo-repo") == 3
    repo_map_chunk = ephemeral_store.get_repo_map("owner/demo-repo")
    assert repo_map_chunk is not None
    assert repo_map_chunk.chunk_type == "repo_map"
    assert "app/main.py" in repo_map_chunk.content


@pytest.mark.asyncio
async def test_index_repository_already_indexed_skips_fetch(
    indexing_service: IndexingService,
    mock_github_client: MagicMock,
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
    assert res2.chunks_indexed == 2  # 1 code chunk + 1 repo_map chunk
    # Verify GitHub fetch was NOT called a second time
    assert mock_github_client.fetch_repository.call_count == 1


@pytest.mark.asyncio
async def test_index_repository_force_reindexes(
    indexing_service: IndexingService,
    mock_github_client: MagicMock,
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
    assert res.chunks_indexed == 3  # 2 code chunks + 1 repo_map chunk
    assert ephemeral_store.count_chunks("owner/demo-repo") == 3


@pytest.mark.asyncio
async def test_index_empty_repository(
    indexing_service: IndexingService,
    mock_github_client: MagicMock,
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


@pytest.mark.asyncio
async def test_index_skips_when_commit_sha_unchanged_and_tracks_progress(
    ephemeral_store: ChromaVectorStore,
    tmp_path: Path,
) -> None:
    import base64

    from app.ingestion.state import IndexStatus

    class FakeGitHubClient(GitHubClient):
        def __init__(self) -> None:
            super().__init__(token="", max_files=10, max_file_bytes=50_000)
            self.sha = "sha_v1_123456"
            self.fetch_calls = 0

        async def get_default_branch(
            self,
            owner: str,
            repo: str,
            client: httpx.AsyncClient | None = None,
        ) -> str:
            return "main"

        async def get_commit_sha(
            self,
            owner: str,
            repo: str,
            ref: str,
            client: httpx.AsyncClient | None = None,
        ) -> str | None:
            return self.sha

        async def get_file_tree_with_meta(
            self,
            owner: str,
            repo: str,
            branch: str,
            client: httpx.AsyncClient | None = None,
        ) -> tuple[list[dict[str, str | int]], bool, str | None]:
            return (
                [{"path": "app.py", "type": "blob", "size": 15, "sha": "b1"}],
                False,
                "tree_sha",
            )

        async def _get_blob_content_with_client(
            self,
            owner: str,
            repo: str,
            sha: str,
            client: httpx.AsyncClient | None = None,
        ) -> str:
            self.fetch_calls += 1
            raw = base64.b64encode(b"def main():\n    return 1\n")
            return base64.b64decode(raw).decode("utf-8")

    gh = FakeGitHubClient()
    service = IndexingService(
        github_client=gh,
        chunker=CodeChunker(chunk_size_lines=20, chunk_overlap_lines=5),
        embedding_model=MockEmbedder(),
        vector_store=ephemeral_store,
        file_storage_dir=tmp_path / "files",
    )

    stages: list[tuple[IndexStatus, int]] = []
    res1 = await service.index_repository(
        "https://github.com/acme/svc",
        progress_callback=lambda st, pct, _msg: stages.append((st, pct)),
    )
    assert res1.already_indexed is False
    assert res1.commit_sha == "sha_v1_123456"
    assert res1.branch == "main"
    assert gh.fetch_calls == 1
    assert any(st == IndexStatus.FETCHING for st, _ in stages)
    assert any(st == IndexStatus.CHUNKING for st, _ in stages)
    assert any(st == IndexStatus.EMBEDDING for st, _ in stages)

    # Even with force=True, identical remote commit SHA skips re-indexing
    res2 = await service.index_repository("https://github.com/acme/svc", force=True)
    assert res2.already_indexed is True
    assert res2.commit_sha == "sha_v1_123456"
    assert gh.fetch_calls == 1

    # When remote commit SHA advances, repository is re-indexed
    gh.sha = "sha_v2_abcdef"
    res3 = await service.index_repository("https://github.com/acme/svc", force=True)
    assert res3.already_indexed is False
    assert res3.commit_sha == "sha_v2_abcdef"
    assert gh.fetch_calls == 2
