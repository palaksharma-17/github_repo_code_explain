"""Tests for ChromaVectorStore implementation with ephemeral ChromaDB."""

import uuid

import chromadb
import pytest

from app.core.domain import CodeChunk
from app.vectorstore.chroma import ChromaVectorStore


@pytest.fixture
def vector_store() -> ChromaVectorStore:
    """Fixture providing an isolated ephemeral ChromaVectorStore for each test."""
    client = chromadb.EphemeralClient()
    unique_name = f"test_{uuid.uuid4().hex[:12]}"
    return ChromaVectorStore(client=client, collection_name=unique_name)


def test_add_chunks_mismatch_raises(vector_store: ChromaVectorStore) -> None:
    chunk = CodeChunk(
        repo_id="test/repo",
        file_path="main.py",
        start_line=1,
        end_line=5,
        content="x = 1",
    )
    with pytest.raises(ValueError, match="does not match"):
        vector_store.add_chunks([chunk], [])


def test_add_and_count_chunks(vector_store: ChromaVectorStore) -> None:
    chunks = [
        CodeChunk(
            repo_id="owner/repo1",
            file_path="src/a.py",
            start_line=1,
            end_line=10,
            content="def a(): pass",
            language="python",
        ),
        CodeChunk(
            repo_id="owner/repo1",
            file_path="src/b.py",
            start_line=1,
            end_line=15,
            content="def b(): pass",
            language="python",
        ),
        CodeChunk(
            repo_id="owner/repo2",
            file_path="index.ts",
            start_line=1,
            end_line=20,
            content="const x = 10;",
            language="typescript",
        ),
    ]
    embeddings = [
        [0.1] * 8,
        [0.2] * 8,
        [0.9] * 8,
    ]

    vector_store.add_chunks(chunks, embeddings)

    assert vector_store.count_chunks() == 3
    assert vector_store.count_chunks("owner/repo1") == 2
    assert vector_store.count_chunks("owner/repo2") == 1
    assert vector_store.repo_exists("owner/repo1") is True
    assert vector_store.repo_exists("owner/repo2") is True
    assert vector_store.repo_exists("owner/nonexistent") is False


def test_search_scoped_to_repository(vector_store: ChromaVectorStore) -> None:
    chunks = [
        CodeChunk(
            repo_id="repo-alpha",
            file_path="login.py",
            start_line=1,
            end_line=10,
            content="def authenticate(user, password): pass",
            language="python",
        ),
        CodeChunk(
            repo_id="repo-beta",
            file_path="login.py",
            start_line=1,
            end_line=10,
            content="def authenticate_oauth(token): pass",
            language="python",
        ),
    ]
    embeddings = [
        [0.5] * 8,
        [0.5] * 8,
    ]

    vector_store.add_chunks(chunks, embeddings)

    # Search specifically in repo-alpha
    results = vector_store.search(
        query_embedding=[0.5] * 8,
        repo_id="repo-alpha",
        limit=5,
    )

    assert len(results) == 1
    retrieved = results[0]
    assert retrieved.chunk.repo_id == "repo-alpha"
    assert retrieved.chunk.file_path == "login.py"
    assert retrieved.chunk.start_line == 1
    assert retrieved.chunk.end_line == 10
    assert 0.0 <= retrieved.score <= 2.0


def test_delete_repo(vector_store: ChromaVectorStore) -> None:
    chunks = [
        CodeChunk("repo-x", "foo.py", 1, 5, "pass"),
        CodeChunk("repo-y", "bar.py", 1, 5, "pass"),
    ]
    embeddings = [[0.1] * 8, [0.2] * 8]

    vector_store.add_chunks(chunks, embeddings)
    assert vector_store.count_chunks() == 2

    vector_store.delete_repo("repo-x")

    assert vector_store.repo_exists("repo-x") is False
    assert vector_store.repo_exists("repo-y") is True
    assert vector_store.count_chunks() == 1
