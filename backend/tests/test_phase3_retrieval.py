"""Phase 3 tests: hybrid BM25+vector retrieval, token budget, grounding, and SSE."""

import json
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import chromadb
import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import (
    get_metadata_store,
    get_query_service,
    get_state_tracker,
    get_vector_store,
)
from app.chunking.code_chunker import CodeChunker
from app.core.domain import CodeChunk, RepoFile
from app.embeddings.base import BaseEmbeddingModel
from app.generation.claude_llm import ClaudeLLMService
from app.ingestion.github_client import GitHubClient
from app.ingestion.indexing_service import IndexingService
from app.ingestion.repo_metadata import RepoMetadataStore
from app.ingestion.state import IndexStateTracker
from app.main import app
from app.retrieval.explain_service import RepoExplainService
from app.retrieval.hybrid import (
    apply_token_budget,
    bm25_search_chunks,
    estimate_tokens,
    hybrid_merge_and_rerank,
)
from app.retrieval.query_service import SYSTEM_PROMPT, QueryService
from app.vectorstore.chroma import ChromaVectorStore


class _KeywordContrastEmbedder(BaseEmbeddingModel):
    """Embedder where unrelated boilerplate scores higher cosine similarity than target code."""

    @property
    def dimension(self) -> int:
        return 4

    @property
    def model_name(self) -> str:
        return "mock-contrast-4d"

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vecs: list[list[float]] = []
        for t in texts:
            if "verify_access_token" in t:
                vecs.append([0.0, 1.0, 0.0, 0.0])  # Orthogonal to query vector
            else:
                vecs.append([1.0, 0.0, 0.0, 0.0])  # High cosine similarity to query
        return vecs

    def embed_query(self, query: str) -> list[float]:
        return [1.0, 0.0, 0.0, 0.0]


def test_bm25_and_hybrid_reranking_rescues_exact_symbol_miss(tmp_path: Path) -> None:
    store = ChromaVectorStore(
        persist_dir=str(tmp_path / "chroma"),
        collection_name=f"hybrid_{uuid.uuid4().hex[:8]}",
    )
    embedder = _KeywordContrastEmbedder()

    decoy_chunks = [
        CodeChunk(
            repo_id="acme/auth",
            file_path=f"src/noise_{i}.py",
            start_line=1,
            end_line=5,
            content=f"def helper_{i}():\n    return {i}",
            language="python",
        )
        for i in range(4)
    ]
    target_chunk = CodeChunk(
        repo_id="acme/auth",
        file_path="src/auth.py",
        start_line=10,
        end_line=20,
        content=(
            "def verify_access_token(token: str) -> dict:\n"
            "    return jwt.decode(token, SECRET_KEY)\n"
        ),
        language="python",
    )
    all_chunks = [*decoy_chunks, target_chunk]
    store.add_chunks(all_chunks, embedder.embed_texts([c.content for c in all_chunks]))

    llm = MagicMock(spec=ClaudeLLMService)
    llm.model = "claude-sonnet-5-5"
    service = QueryService(
        vector_store=store,
        embedding_model=embedder,
        llm_service=llm,
        default_top_k=3,
    )

    retrieved = service._retrieve_chunks("acme/auth", "How does verify_access_token validate JWT?")
    assert len(retrieved) == 3
    assert retrieved[0].chunk.file_path == "src/auth.py"
    assert "verify_access_token" in retrieved[0].chunk.content


def test_bm25_and_token_budget_helpers() -> None:
    chunks = [
        CodeChunk("r/a", "a.py", 1, 20, "\n".join(f"line_{i} = {i}" for i in range(20)), "python"),
        CodeChunk(
            "r/a",
            "b.py",
            1,
            40,
            "\n".join(f"extra_val_{i} = 'x' * 20" for i in range(40)),
            "python",
        ),
        CodeChunk("r/a", "c.py", 1, 5, "def unrelated(): pass", "python"),
    ]
    kw_hits = bm25_search_chunks("extra_val_12 b.py", chunks, limit=2)
    assert kw_hits
    assert kw_hits[0].chunk.file_path == "b.py"

    merged = hybrid_merge_and_rerank("extra_val_12", [], kw_hits, limit=2)
    assert len(merged) >= 1
    assert merged[0].chunk.file_path == "b.py"

    budgeted = apply_token_budget(merged, token_budget=160)
    assert len(budgeted) == 1
    kept = budgeted[0].chunk
    assert kept.file_path == "b.py"
    assert estimate_tokens(kept.content) <= 170
    assert "[truncated to fit context token budget]" in kept.content
    assert kept.end_line < 40


def test_configurable_k_and_grounding_system_prompt(tmp_path: Path) -> None:
    store = ChromaVectorStore(
        persist_dir=str(tmp_path / "chroma"),
        collection_name=f"topk_{uuid.uuid4().hex[:8]}",
    )
    embedder = _KeywordContrastEmbedder()
    chunks = [
        CodeChunk("o/r", f"mod_{i}.py", 1, 4, f"def fn_{i}():\n    return {i}", "python")
        for i in range(6)
    ]
    store.add_chunks(chunks, embedder.embed_texts([c.content for c in chunks]))

    llm = MagicMock(spec=ClaudeLLMService)
    llm.model = "claude-sonnet-5-5"
    service = QueryService(
        vector_store=store,
        embedding_model=embedder,
        llm_service=llm,
        default_top_k=2,
        context_token_budget=4000,
    )

    assert len(service._retrieve_chunks("o/r", "fn_1")) == 2
    assert len(service._retrieve_chunks("o/r", "fn_1", top_k=4)) == 4
    assert "insufficient" in SYSTEM_PROMPT.lower()
    assert "never invent" in SYSTEM_PROMPT.lower()


@pytest.mark.asyncio
async def test_explain_service_filters_hallucinations_and_returns_dependencies(
    tmp_path: Path,
) -> None:
    client = chromadb.EphemeralClient()
    vector_store = ChromaVectorStore(client=client, collection_name=f"g_{uuid.uuid4().hex[:8]}")
    embedder = _KeywordContrastEmbedder()
    metadata_store = RepoMetadataStore(base_dir=tmp_path)

    gh_client = MagicMock(spec=GitHubClient)
    gh_client.default_branches = {"acme/svc": "main"}
    gh_client.fetch_repository = AsyncMock(
        return_value=[
            RepoFile("README.md", "# Service\nRun `uvicorn main:app`.\n", 36, "s1"),
            RepoFile("requirements.txt", "fastapi==0.115.0\nchromadb==0.5.4\n", 33, "s2"),
            RepoFile("main.py", "from fastapi import FastAPI\napp = FastAPI()\n", 45, "s3"),
        ]
    )

    indexing = IndexingService(
        github_client=gh_client,
        chunker=CodeChunker(chunk_size_lines=40, chunk_overlap_lines=5),
        embedding_model=embedder,
        vector_store=vector_store,
        file_storage_dir=tmp_path / "files",
        metadata_store=metadata_store,
    )
    await indexing.index_repository("acme/svc")

    llm_output = {
        "summary": "FastAPI service [main.py#L1-L2].",
        "tech_stack": [
            {
                "name": "FastAPI",
                "category": "Framework",
                "details": "API framework",
                "citation": "main.py#L1-L2",
            },
            {
                "name": "ImaginaryLib",
                "category": "Cache",
                "details": "Hallucinated",
                "citation": "ghost/missing.py#L1-L5",
            },
        ],
        "architecture": {
            "overview": "Single FastAPI service [main.py#L1-L2].",
            "components": [
                {
                    "name": "HTTP API",
                    "responsibility": "Serves routes",
                    "files": ["main.py", "ghost/fake_module.py"],
                }
            ],
            "data_flow": "Request -> main.py",
        },
        "folder_structure_summary": "Root holds README.md, requirements.txt, and main.py.",
        "how_to_run": {
            "prerequisites": ["Python 3.11+"],
            "env_vars": ["PORT"],
            "steps": [
                {
                    "title": "Run API",
                    "command": "uvicorn main:app",
                    "notes": "Starts server",
                    "citation": "README.md#L1-L2",
                }
            ],
        },
        "key_modules": [
            {
                "file_path": "main.py",
                "start_line": 1,
                "end_line": 2,
                "title": "App entry",
                "description": "Initializes FastAPI",
            },
            {
                "file_path": "src/nonexistent.py",
                "start_line": 1,
                "end_line": 10,
                "title": "Fake",
                "description": "Should be stripped",
            },
        ],
        "notable_dependencies": [
            {
                "name": "fastapi",
                "version": "0.115.0",
                "purpose": "HTTP web framework",
                "citation": "requirements.txt#L1-L2",
            },
            {
                "name": "fake-pkg",
                "version": "1.0.0",
                "purpose": "Hallucinated source",
                "citation": "fake_manifest.toml#L1-L3",
            },
        ],
        "suggested_questions": ["How does main.py start FastAPI?"],
    }

    llm = MagicMock(spec=ClaudeLLMService)
    llm.model = "claude-sonnet-5-5"
    llm.generate_answer = AsyncMock(return_value=json.dumps(llm_output))

    explain = RepoExplainService(
        vector_store=vector_store,
        embedding_model=embedder,
        llm_service=llm,
        indexing_service=indexing,
        metadata_store=metadata_store,
    )
    res = await explain.explain_repository("acme/svc")

    # Hallucinated files/citations are stripped while real indexed citations survive
    assert res["architecture"]["components"][0]["files"] == ["main.py"]
    assert res["tech_stack"][0]["citation"] == "main.py#L1-L2"
    assert res["tech_stack"][1]["citation"] == ""
    assert res["how_to_run"]["steps"][0]["citation"] == "README.md#L1-L2"
    assert [m["file_path"] for m in res["key_modules"]] == ["main.py"]
    assert res["notable_dependencies"][0]["citation"] == "requirements.txt#L1-L2"
    assert res["notable_dependencies"][1]["citation"] == ""


def test_streaming_ask_emits_no_cache_sse_headers(tmp_path: Path) -> None:
    state_tracker = IndexStateTracker()
    state_tracker.mark_completed("acme/stream", 1, 1)
    vector_store = MagicMock()
    vector_store.repo_exists.return_value = True
    metadata_store = RepoMetadataStore(base_dir=tmp_path)

    async def fake_stream(*args: object, **kwargs: object) -> AsyncIterator[str]:
        yield 'event: citations\ndata: [{"file_path": "app.py"}]\n\n'
        yield 'event: token\ndata: {"text": "Grounded answer."}\n\n'
        yield "event: done\ndata: [DONE]\n\n"

    query_service = MagicMock(spec=QueryService)
    query_service.stream_question = fake_stream

    app.dependency_overrides[get_vector_store] = lambda: vector_store
    app.dependency_overrides[get_metadata_store] = lambda: metadata_store
    app.dependency_overrides[get_state_tracker] = lambda: state_tracker
    app.dependency_overrides[get_query_service] = lambda: query_service

    try:
        with TestClient(app) as client:
            resp = client.post(
                "/repos/acme/stream/ask",
                json={"question": "How does streaming work?", "stream": True},
            )
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]
        assert resp.headers.get("cache-control") == "no-cache"
        assert "event: citations" in resp.text
        assert "Grounded answer." in resp.text
        assert "event: done" in resp.text
    finally:
        app.dependency_overrides.clear()
