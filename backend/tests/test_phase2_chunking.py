"""Phase 2 tests: AST chunking, doc/config sections, metadata, batching, and repo map."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import (
    get_embedding_model,
    get_github_client,
    get_indexing_service,
    get_llm_service,
    get_metadata_store,
    get_state_tracker,
    get_vector_store,
)
from app.chunking.code_chunker import CodeChunker
from app.chunking.repo_map import REPO_MAP_FILE_PATH, build_repo_map
from app.core.domain import CodeChunk, RepoFile
from app.embeddings.base import BaseEmbeddingModel
from app.generation.claude_llm import ClaudeLLMService
from app.ingestion.github_client import GitHubClient, GitHubFetchBundle
from app.ingestion.indexing_service import IndexingService
from app.ingestion.repo_metadata import RepoMetadataStore
from app.ingestion.state import IndexStateTracker
from app.main import app
from app.retrieval.query_service import QueryService
from app.vectorstore.chroma import ChromaVectorStore


class _DeterministicEmbedder(BaseEmbeddingModel):
    """Fast 8-dimensional embedder that records batch sizes."""

    def __init__(self) -> None:
        self.batch_sizes: list[int] = []

    @property
    def dimension(self) -> int:
        return 8

    @property
    def model_name(self) -> str:
        return "mock-phase2-embedder"

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        self.batch_sizes.append(len(texts))
        return [[float((len(t) + i) % 10) + 0.1 for i in range(8)] for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return [float((len(query) + i) % 10) + 0.1 for i in range(8)]


def test_python_tree_sitter_ast_chunking_splits_functions_and_classes() -> None:
    code = '''"""Module docstring."""
import os


def greet(name: str) -> str:
    return f"Hello {name}"


class Calculator:
    def add(self, a: int, b: int) -> int:
        return a + b

    def sub(self, a: int, b: int) -> int:
        return a - b
'''
    chunker = CodeChunker(chunk_size_lines=60, chunk_overlap_lines=10)
    chunks = chunker.chunk_file("owner/repo", "app/calc.py", code, commit_sha="abc1234")

    chunk_types = [c.chunk_type for c in chunks]
    assert "function" in chunk_types
    assert "class" in chunk_types
    assert any("def greet" in c.content and c.chunk_type == "function" for c in chunks)
    assert any("class Calculator" in c.content and c.chunk_type == "class" for c in chunks)
    for c in chunks:
        assert c.commit_sha == "abc1234"
        assert c.language == "python"
        assert 1 <= c.start_line <= c.end_line


def test_oversized_python_class_splits_into_methods() -> None:
    lines = ["class BigService:", "    '''Oversized class.'''"]
    for idx in range(1, 5):
        lines.append(f"    def method_{idx}(self) -> int:")
        lines.extend(["        x = 1"] * 12)
        lines.append(f"        return x + {idx}")
        lines.append("")
    code = "\n".join(lines)

    chunker = CodeChunker(chunk_size_lines=30, chunk_overlap_lines=5)
    chunks = chunker.chunk_file("owner/repo", "services/big.py", code)

    method_chunks = [c for c in chunks if c.chunk_type == "method"]
    assert len(method_chunks) >= 4
    assert all("def method_" in c.content for c in method_chunks)


def test_typescript_javascript_go_rust_ast_chunking() -> None:
    chunker = CodeChunker(chunk_size_lines=60, chunk_overlap_lines=10)

    ts_code = """export interface User {
  id: string;
}

export function formatUser(user: User): string {
  return user.id.toUpperCase();
}
"""
    ts_chunks = chunker.chunk_file("o/r", "src/user.ts", ts_code)
    assert any(c.chunk_type == "interface" for c in ts_chunks)
    assert any(c.chunk_type == "function" and "formatUser" in c.content for c in ts_chunks)

    js_code = """export function ping() {
  return "pong";
}

export class Client {
  send() {
    return true;
  }
}
"""
    js_chunks = chunker.chunk_file("o/r", "src/client.js", js_code)
    assert any(c.chunk_type == "function" for c in js_chunks)
    assert any(c.chunk_type == "class" for c in js_chunks)

    go_code = """package main

func Health() string {
    return "ok"
}

type Server struct {
    Port int
}
"""
    go_chunks = chunker.chunk_file("o/r", "cmd/main.go", go_code)
    assert any(c.chunk_type == "function" and "Health" in c.content for c in go_chunks)
    assert any(c.chunk_type == "type" and "Server" in c.content for c in go_chunks)

    rs_code = """pub struct Config {
    pub port: u16,
}

pub fn run(cfg: &Config) -> u16 {
    cfg.port
}
"""
    rs_chunks = chunker.chunk_file("o/r", "src/lib.rs", rs_code)
    assert any(
        c.chunk_type in ("class", "struct") and "struct Config" in c.content for c in rs_chunks
    )
    assert any(c.chunk_type == "function" and "pub fn run" in c.content for c in rs_chunks)


def test_invalid_syntax_falls_back_to_overlapping_line_windows() -> None:
    broken_lines = [f"def broken_{i}( -> ???" for i in range(1, 101)]
    chunker = CodeChunker(chunk_size_lines=30, chunk_overlap_lines=10)
    chunks = chunker.chunk_file("owner/repo", "broken.py", "\n".join(broken_lines))

    assert len(chunks) == 5
    assert [(c.start_line, c.end_line) for c in chunks] == [
        (1, 30),
        (21, 50),
        (41, 70),
        (61, 90),
        (81, 100),
    ]
    assert all(c.chunk_type == "code_window" for c in chunks)


def test_markdown_and_config_section_chunking_ignores_fenced_comments() -> None:
    md_doc = """# Overview
Intro paragraph.

```python
# This comment inside code fence is NOT a heading
def demo():
    pass
```

## Architecture
Details about services.

## Deployment
Run with Docker.
"""
    chunker = CodeChunker(chunk_size_lines=60, chunk_overlap_lines=10)
    md_chunks = chunker.chunk_file("owner/repo", "README.md", md_doc, commit_sha="sha-doc")

    assert len(md_chunks) == 3
    assert all(c.chunk_type == "doc_section" for c in md_chunks)
    assert all(c.commit_sha == "sha-doc" for c in md_chunks)
    assert "# Overview" in md_chunks[0].content
    assert "def demo()" in md_chunks[0].content
    assert "## Architecture" in md_chunks[1].content
    assert "## Deployment" in md_chunks[2].content

    toml_doc = """[project]
name = "demo-app"
version = "1.0.0"

[tool.ruff]
line-length = 100
"""
    toml_chunks = chunker.chunk_file("owner/repo", "pyproject.toml", toml_doc)
    assert len(toml_chunks) == 2
    assert all(c.chunk_type == "config_section" for c in toml_chunks)

    dockerfile = """FROM python:3.11-slim AS builder
RUN pip install poetry

FROM python:3.11-slim AS runtime
COPY --from=builder /app /app
"""
    docker_chunks = chunker.chunk_file("owner/repo", "Dockerfile", dockerfile)
    assert len(docker_chunks) == 2
    assert all(c.chunk_type == "config_section" for c in docker_chunks)


def test_chroma_preserves_phase2_metadata_and_repo_map(tmp_path: Path) -> None:
    store = ChromaVectorStore(
        persist_dir=str(tmp_path / "chroma"),
        collection_name="phase2_meta_test",
    )
    chunk = CodeChunk(
        repo_id="owner/repo",
        file_path="app/main.py",
        start_line=10,
        end_line=22,
        content="def handler():\n    return {'ok': True}",
        language="python",
        commit_sha="deadbeef1234",
        chunk_type="function",
    )
    map_chunk, _ = build_repo_map(
        "owner/repo",
        [RepoFile("app/main.py", chunk.content, 40, "sha1")],
        commit_sha="deadbeef1234",
        branch="main",
    )

    store.add_chunks(
        [chunk, map_chunk],
        [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]],
    )

    results = store.search([1.0, 0.0, 0.0, 0.0], repo_id="owner/repo", limit=2)
    code_hit = next(r.chunk for r in results if r.chunk.file_path == "app/main.py")
    assert code_hit.repo_id == "owner/repo"
    assert code_hit.commit_sha == "deadbeef1234"
    assert code_hit.chunk_type == "function"
    assert code_hit.language == "python"
    assert code_hit.start_line == 10
    assert code_hit.end_line == 22

    stored_map = store.get_repo_map("owner/repo")
    assert stored_map is not None
    assert stored_map.chunk_type == "repo_map"
    assert stored_map.file_path == REPO_MAP_FILE_PATH
    assert stored_map.commit_sha == "deadbeef1234"


def test_build_repo_map_extracts_manifests_entrypoints_and_ci() -> None:
    files = [
        RepoFile(
            "package.json",
            json.dumps(
                {
                    "name": "web-ui",
                    "dependencies": {"next": "14.0.0", "react": "18.2.0"},
                    "scripts": {"dev": "next dev", "build": "next build"},
                }
            ),
            120,
            "s1",
        ),
        RepoFile("requirements.txt", "fastapi>=0.110\nchromadb==0.5.4\n", 40, "s2"),
        RepoFile("app/main.py", "from fastapi import FastAPI\napp = FastAPI()\n", 50, "s3"),
        RepoFile("Dockerfile", "FROM python:3.11-slim\n", 25, "s4"),
        RepoFile(".github/workflows/ci.yml", "name: CI\non: [push]\n", 20, "s5"),
    ]

    map_chunk, map_dict = build_repo_map(
        "acme/fullstack",
        files,
        commit_sha="99887766",
        branch="main",
    )

    assert map_dict["repo_id"] == "acme/fullstack"
    assert map_dict["commit_sha"] == "99887766"
    assert map_dict["branch"] == "main"
    assert map_dict["total_files"] == 5
    manifest_paths = {m["path"] for m in map_dict["manifests"]}
    assert manifest_paths == {"package.json", "requirements.txt"}
    assert "app/main.py" in map_dict["entry_points"]
    assert "Dockerfile" in map_dict["docker_and_ci"]
    assert ".github/workflows/ci.yml" in map_dict["docker_and_ci"]
    assert "## Package Manifests" in map_chunk.content
    assert "## Entry Points" in map_chunk.content
    assert "## Dockerfile & CI Configuration" in map_chunk.content
    assert map_chunk.chunk_type == "repo_map"


@pytest.mark.asyncio
async def test_indexing_batches_embeddings_and_persists_repo_map(tmp_path: Path) -> None:
    embedder = _DeterministicEmbedder()
    store = ChromaVectorStore(
        persist_dir=str(tmp_path / "chroma"),
        collection_name="phase2_batch_test",
    )
    metadata_store = RepoMetadataStore(base_dir=tmp_path)

    # Create 8 files x 10 distinct Python functions = 80 code chunks + 1 repo_map chunk = 81 total
    files: list[RepoFile] = []
    for file_idx in range(8):
        fn_blocks = [
            f"def func_{file_idx}_{fn_idx}(x: int) -> int:\n    return x + {fn_idx}\n"
            for fn_idx in range(10)
        ]
        content = "\n".join(fn_blocks)
        files.append(RepoFile(f"pkg/mod_{file_idx}.py", content, len(content), f"sha{file_idx}"))

    github_client = MagicMock(spec=GitHubClient)
    github_client.fetch_repository_bundle = AsyncMock(
        return_value=GitHubFetchBundle(
            repo_id="acme/batched",
            files=files,
            commit_sha="batchsha123",
            branch="main",
            total_bytes=sum(f.size_bytes for f in files),
            truncated=False,
            truncation_reason=None,
            total_discovered=len(files),
            skipped_count=0,
        )
    )
    github_client.default_branches = {"acme/batched": "main"}

    service = IndexingService(
        github_client=github_client,
        chunker=CodeChunker(chunk_size_lines=60, chunk_overlap_lines=10),
        embedding_model=embedder,
        vector_store=store,
        file_storage_dir=tmp_path / "files",
        metadata_store=metadata_store,
    )

    result = await service.index_repository("acme/batched")

    assert result.chunks_indexed == 81
    assert len(embedder.batch_sizes) == 2
    assert embedder.batch_sizes == [64, 17]
    assert metadata_store.get_repo_map("acme/batched") is not None


@pytest.mark.asyncio
async def test_query_service_uses_repo_map_context_but_excludes_map_from_citations(
    tmp_path: Path,
) -> None:
    store = ChromaVectorStore(
        persist_dir=str(tmp_path / "chroma"),
        collection_name="phase2_cite_filter",
    )
    embedder = _DeterministicEmbedder()

    real_chunk = CodeChunk(
        repo_id="owner/app",
        file_path="app/server.py",
        start_line=1,
        end_line=5,
        content="def start():\n    return 'running'",
        language="python",
        commit_sha="c1",
        chunk_type="function",
    )
    map_chunk, _ = build_repo_map(
        "owner/app",
        [RepoFile("app/server.py", real_chunk.content, 34, "s1")],
        commit_sha="c1",
    )
    store.add_chunks(
        [real_chunk, map_chunk],
        [embedder.embed_query("how does server start")] * 2,
    )

    llm = MagicMock(spec=ClaudeLLMService)
    llm.model = "claude-mock"
    llm.generate_answer = AsyncMock(return_value="Starts via [app/server.py#L1-L5].")

    service = QueryService(vector_store=store, embedding_model=embedder, llm_service=llm)
    response = await service.answer_question("owner/app", "how does server start", top_k=5)

    prompt_sent = llm.generate_answer.call_args.kwargs["prompt"]
    assert REPO_MAP_FILE_PATH in prompt_sent
    citation_paths = [c.file_path for c in response.citations]
    assert "app/server.py" in citation_paths
    assert REPO_MAP_FILE_PATH not in citation_paths


def test_api_get_repo_map_endpoint(tmp_path: Path) -> None:
    store = ChromaVectorStore(
        persist_dir=str(tmp_path / "chroma"),
        collection_name="phase2_api_map",
    )
    metadata_store = RepoMetadataStore(base_dir=tmp_path)
    state_tracker = IndexStateTracker()
    embedder = _DeterministicEmbedder()
    github_client = MagicMock(spec=GitHubClient)
    llm = MagicMock(spec=ClaudeLLMService)

    files = [
        RepoFile("requirements.txt", "fastapi==0.115.0\n", 16, "s1"),
        RepoFile("app/main.py", "def main():\n    return 1\n", 26, "s2"),
    ]
    map_chunk, map_dict = build_repo_map("owner/mapped", files, commit_sha="m1", branch="main")
    store.add_chunks([map_chunk], [embedder.embed_query("map")])
    metadata_store.save_repo_metadata(
        repo_id="owner/mapped",
        files=files,
        chunks_indexed=1,
        duration_seconds=0.05,
        default_branch="main",
        commit_sha="m1",
        repo_map=map_dict,
    )

    indexing_service = IndexingService(
        github_client=github_client,
        chunker=CodeChunker(),
        embedding_model=embedder,
        vector_store=store,
        file_storage_dir=tmp_path / "files",
        metadata_store=metadata_store,
    )

    app.dependency_overrides[get_vector_store] = lambda: store
    app.dependency_overrides[get_metadata_store] = lambda: metadata_store
    app.dependency_overrides[get_state_tracker] = lambda: state_tracker
    app.dependency_overrides[get_embedding_model] = lambda: embedder
    app.dependency_overrides[get_github_client] = lambda: github_client
    app.dependency_overrides[get_llm_service] = lambda: llm
    app.dependency_overrides[get_indexing_service] = lambda: indexing_service

    try:
        with TestClient(app) as client:
            resp = client.get("/repos/owner/mapped/map")
        assert resp.status_code == 200
        body = resp.json()
        assert body["repo_id"] == "owner/mapped"
        assert body["commit_sha"] == "m1"
        assert body["entry_points"] == ["app/main.py"]
        assert body["manifests"][0]["path"] == "requirements.txt"
    finally:
        app.dependency_overrides.clear()
