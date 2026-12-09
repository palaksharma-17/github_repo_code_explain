"""Tests for repository metadata persistence, folder trees, explain service, and chat history."""

import json
import os
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import chromadb
import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import (
    get_explain_service,
    get_indexing_service,
    get_metadata_store,
    get_query_service,
    get_rate_limiter,
    get_state_tracker,
    get_vector_store,
)
from app.api.middleware import InMemoryRateLimiter
from app.chunking.code_chunker import CodeChunker
from app.core.config import Settings, is_placeholder_secret
from app.core.domain import CodeChunk, RepoFile
from app.embeddings.base import BaseEmbeddingModel
from app.generation.claude_llm import ClaudeLLMService, LLMError
from app.ingestion.github_client import GitHubClient, is_text_file
from app.ingestion.indexing_service import IndexingService
from app.ingestion.repo_metadata import RepoMetadataStore, build_folder_tree
from app.ingestion.state import IndexStateTracker
from app.main import app
from app.retrieval.explain_service import RepoExplainService
from app.retrieval.query_service import QueryService, RepositoryNotIndexedError
from app.vectorstore.chroma import ChromaVectorStore


class StubEmbedder(BaseEmbeddingModel):
    @property
    def dimension(self) -> int:
        return 4

    @property
    def model_name(self) -> str:
        return "stub-4d"

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[0.25] * 4 for _ in texts]

    def embed_query(self, query: str) -> list[float]:
        return [0.25] * 4


class TestConfigSecretsAndGitHubFiltering:
    """Verify template placeholder detection and lockfile filtering."""

    def test_placeholder_detection(self) -> None:
        assert is_placeholder_secret("ghp_your_github_personal_access_token_here") is True
        assert is_placeholder_secret("sk-ant-your_anthropic_api_key_here") is True
        assert is_placeholder_secret("   ") is True
        assert is_placeholder_secret("ghp_realTokenValue123456") is False
        assert is_placeholder_secret("sk-ant-api03-realkey") is False

    def test_settings_effective_token_and_key_flag(self) -> None:
        env = {
            "GITHUB_TOKEN": "ghp_your_github_personal_access_token_here",
            "ANTHROPIC_API_KEY": "sk-ant-your_anthropic_api_key_here",
        }
        with patch.dict(os.environ, env, clear=True):
            s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.effective_github_token == ""
        assert s.has_anthropic_api_key is False

    def test_github_client_omits_auth_header_for_placeholder(self) -> None:
        client = GitHubClient(token="ghp_your_github_personal_access_token_here")
        headers = client._get_headers()
        assert "Authorization" not in headers

    def test_is_text_file_rejects_lockfiles_and_minified(self) -> None:
        assert is_text_file("frontend/package-lock.json") is False
        assert is_text_file("yarn.lock") is False
        assert is_text_file("dist/bundle.min.js") is False
        assert is_text_file("package.json") is True


class TestRepoMetadataStoreAndTree:
    """Tests for metadata persistence, fallback scanning, and nested folder trees."""

    def test_save_load_and_list_repos(self, tmp_path: Path) -> None:
        store = RepoMetadataStore(base_dir=tmp_path)
        files = [
            RepoFile("README.md", "# Demo\nHello\n", 14, "sha1"),
            RepoFile("src/main.py", "def run():\n    return 1\n", 24, "sha2"),
        ]
        store.save_repo_metadata(
            repo_id="acme/demo",
            files=files,
            chunks_indexed=2,
            duration_seconds=1.25,
            default_branch="main",
        )

        loaded = store.get_repo_metadata("acme/demo")
        assert loaded is not None
        assert loaded["files_indexed"] == 2
        assert loaded["chunks_indexed"] == 2
        assert loaded["default_branch"] == "main"

        repos = store.list_repos()
        assert len(repos) == 1
        assert repos[0]["repo_id"] == "acme/demo"

        tree = build_folder_tree(loaded["files"])
        assert tree["type"] == "dir"
        names = [c["name"] for c in tree["children"]]
        assert names == ["src", "README.md"]
        assert tree["children"][0]["children"][0]["language"] == "python"

    def test_fallback_scans_cached_files_without_meta_json(self, tmp_path: Path) -> None:
        store = RepoMetadataStore(base_dir=tmp_path)
        target = tmp_path / "files" / "demo-corp" / "svc" / "app.py"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("print('hi')\n", encoding="utf-8")

        loaded = store.get_repo_metadata("demo-corp/svc")
        assert loaded is not None
        assert loaded["files_indexed"] == 1
        assert loaded["files"][0]["path"] == "app.py"


class TestMultiTurnChatAndStreaming:
    """Tests for multi-turn chat history and SSE error propagation."""

    @pytest.mark.asyncio
    async def test_claude_service_sanitizes_history_and_rejects_placeholder(self) -> None:
        service = ClaudeLLMService(api_key="sk-ant-your_anthropic_api_key_here")
        with pytest.raises(LLMError, match="not configured"):
            await service.generate_answer("Explain main.py")

        mock_client = MagicMock()
        mock_block = MagicMock()
        mock_block.text = "Follow-up answer"
        mock_resp = MagicMock()
        mock_resp.content = [mock_block]
        mock_client.messages.create = AsyncMock(return_value=mock_resp)

        llm = ClaudeLLMService(api_key="sk-ant-valid-test", client=mock_client)
        result = await llm.generate_answer(
            prompt="What does it return?",
            history=[
                {"role": "assistant", "content": "Orphan assistant turn ignored"},
                {"role": "user", "content": "Where is login?"},
                {"role": "assistant", "content": "In auth.py."},
            ],
        )
        assert result == "Follow-up answer"
        sent_messages = mock_client.messages.create.call_args.kwargs["messages"]
        assert sent_messages == [
            {"role": "user", "content": "Where is login?"},
            {"role": "assistant", "content": "In auth.py."},
            {"role": "user", "content": "What does it return?"},
        ]

    @pytest.mark.asyncio
    async def test_query_service_streams_error_event_on_llm_failure(self) -> None:
        client = chromadb.EphemeralClient()
        store = ChromaVectorStore(client=client, collection_name=f"q_{uuid.uuid4().hex[:8]}")
        chunk = CodeChunk("acme/app", "main.py", 1, 3, "def run():\n    pass", "python")
        store.add_chunks([chunk], [[0.25] * 4])

        llm = MagicMock(spec=ClaudeLLMService)
        llm.model = "claude-test"

        async def failing_stream(*args: object, **kwargs: object) -> AsyncIterator[str]:
            raise LLMError("Anthropic API key invalid")
            yield ""  # pragma: no cover

        llm.stream_answer = failing_stream

        service = QueryService(store, StubEmbedder(), llm)
        events: list[str] = []
        async for ev in service.stream_question(
            "acme/app",
            "How does it run?",
            history=[{"role": "user", "content": "Tell me about main.py"}],
        ):
            events.append(ev)

        joined = "".join(events)
        assert "event: citations" in joined
        assert "event: error" in joined
        assert "Anthropic API key invalid" in joined


class TestRepoExplainService:
    """Tests for RAG-grounded structured repository explanation and caching."""

    @pytest.mark.asyncio
    async def test_explain_repository_generates_and_caches(self, tmp_path: Path) -> None:
        client = chromadb.EphemeralClient()
        vector_store = ChromaVectorStore(
            client=client, collection_name=f"exp_{uuid.uuid4().hex[:8]}"
        )
        embedder = StubEmbedder()
        chunker = CodeChunker(chunk_size_lines=40, chunk_overlap_lines=5)
        gh_client = MagicMock(spec=GitHubClient)
        gh_client.default_branches = {"acme/api": "main"}
        gh_client.fetch_repository = AsyncMock(
            return_value=[
                RepoFile(
                    path="README.md",
                    content="# Acme API\nRun with `uvicorn main:app`.\n",
                    size_bytes=40,
                    sha="s1",
                ),
                RepoFile(
                    path="main.py",
                    content="from fastapi import FastAPI\napp = FastAPI()\n",
                    size_bytes=45,
                    sha="s2",
                ),
            ]
        )

        metadata_store = RepoMetadataStore(base_dir=tmp_path)
        indexing = IndexingService(
            github_client=gh_client,
            chunker=chunker,
            embedding_model=embedder,
            vector_store=vector_store,
            file_storage_dir=tmp_path / "files",
            metadata_store=metadata_store,
        )
        await indexing.index_repository("acme/api")

        llm_payload = {
            "summary": "Acme API is a FastAPI service [main.py#L1-L2].",
            "tech_stack": [
                {
                    "name": "FastAPI",
                    "category": "Framework",
                    "details": "HTTP API layer",
                    "citation": "main.py#L1-L2",
                }
            ],
            "architecture": {
                "overview": "Single-module FastAPI app.",
                "components": [
                    {
                        "name": "API App",
                        "responsibility": "Handles HTTP requests",
                        "files": ["main.py"],
                    }
                ],
                "data_flow": "Incoming request -> FastAPI app.",
            },
            "folder_structure_summary": "Root holds README and main.py.",
            "how_to_run": {
                "prerequisites": ["Python 3.11+"],
                "env_vars": [],
                "steps": [
                    {"title": "Start server", "command": "uvicorn main:app", "notes": "Local dev"}
                ],
            },
            "key_modules": [
                {
                    "file_path": "main.py",
                    "start_line": 1,
                    "end_line": 99,
                    "title": "App Entrypoint",
                    "description": "Creates the FastAPI app.",
                }
            ],
            "suggested_questions": ["How are routes configured?"],
        }

        llm = MagicMock(spec=ClaudeLLMService)
        llm.model = "claude-sonnet-5-5"
        llm.generate_answer = AsyncMock(return_value=f"```json\n{json.dumps(llm_payload)}\n```")

        explain = RepoExplainService(
            vector_store=vector_store,
            embedding_model=embedder,
            llm_service=llm,
            indexing_service=indexing,
            metadata_store=metadata_store,
        )

        first = await explain.explain_repository("acme/api")
        assert first["cached"] is False
        assert "FastAPI" in first["summary"]
        assert first["key_modules"][0]["end_line"] == 2  # Clamped to real file line count
        assert llm.generate_answer.call_count == 1

        second = await explain.explain_repository("acme/api")
        assert second["cached"] is True
        assert llm.generate_answer.call_count == 1

        refreshed = await explain.explain_repository("acme/api", force=True)
        assert refreshed["cached"] is False
        assert llm.generate_answer.call_count == 2

    @pytest.mark.asyncio
    async def test_explain_unindexed_repo_raises(self, tmp_path: Path) -> None:
        client = chromadb.EphemeralClient()
        vector_store = ChromaVectorStore(
            client=client, collection_name=f"empty_{uuid.uuid4().hex[:8]}"
        )
        indexing = MagicMock(spec=IndexingService)
        indexing.metadata_store = RepoMetadataStore(base_dir=tmp_path)
        llm = MagicMock(spec=ClaudeLLMService)
        llm.model = "claude-test"
        explain = RepoExplainService(
            vector_store=vector_store,
            embedding_model=StubEmbedder(),
            llm_service=llm,
            indexing_service=indexing,
        )
        with pytest.raises(RepositoryNotIndexedError):
            await explain.explain_repository("acme/missing")


class TestNewApiEndpoints:
    """Integration tests for /repos list, /tree, /explain, and /ask history."""

    def test_list_tree_explain_and_chat_history(self, tmp_path: Path) -> None:
        rate_limiter = InMemoryRateLimiter(max_requests=50, window_seconds=60.0)
        state_tracker = IndexStateTracker()
        metadata_store = RepoMetadataStore(base_dir=tmp_path)
        metadata_store.save_repo_metadata(
            repo_id="acme/web",
            files=[RepoFile("src/index.ts", "export const ok = true;\n", 24, "sha")],
            chunks_indexed=1,
            duration_seconds=0.8,
            default_branch="main",
        )

        vector_store = MagicMock()
        vector_store.repo_exists.return_value = True
        vector_store.count_chunks.return_value = 1
        vector_store.list_repos.return_value = ["acme/web"]

        meta_record = metadata_store.get_repo_metadata("acme/web")
        assert meta_record is not None
        indexing = MagicMock(spec=IndexingService)
        indexing.get_repo_files_manifest.return_value = meta_record["files"]

        explain_service = MagicMock(spec=RepoExplainService)
        explain_service.explain_repository = AsyncMock(
            return_value={
                "repo_id": "acme/web",
                "summary": "Web app summary",
                "tech_stack": [],
                "architecture": {"overview": "Simple", "components": [], "data_flow": ""},
                "folder_structure_summary": "src holds code",
                "how_to_run": {"prerequisites": [], "env_vars": [], "steps": []},
                "key_modules": [],
                "suggested_questions": ["What does index.ts export?"],
                "citations": [],
                "model": "claude-test",
                "cached": False,
            }
        )

        query_service = MagicMock(spec=QueryService)
        query_service.answer_question = AsyncMock(
            return_value=MagicMock(
                repo_id="acme/web",
                question="Tell me more",
                answer="It exports `ok`.",
                citations=[],
                model="claude-test",
            )
        )

        app.state.rate_limiter = rate_limiter
        app.dependency_overrides[get_metadata_store] = lambda: metadata_store
        app.dependency_overrides[get_vector_store] = lambda: vector_store
        app.dependency_overrides[get_state_tracker] = lambda: state_tracker
        app.dependency_overrides[get_rate_limiter] = lambda: rate_limiter
        app.dependency_overrides[get_indexing_service] = lambda: indexing
        app.dependency_overrides[get_explain_service] = lambda: explain_service
        app.dependency_overrides[get_query_service] = lambda: query_service

        try:
            with TestClient(app) as client:
                list_res = client.get("/repos")
                assert list_res.status_code == 200
                assert list_res.json()["repos"][0]["repo_id"] == "acme/web"

                status_res = client.get("/repos/acme/web/status")
                assert status_res.status_code == 200
                assert status_res.json()["files_indexed"] == 1

                tree_res = client.get("/repos/acme/web/tree")
                assert tree_res.status_code == 200
                assert tree_res.json()["total_files"] == 1
                assert tree_res.json()["languages"][0]["language"] == "typescript"

                exp_res = client.get("/repos/acme/web/explain")
                assert exp_res.status_code == 200
                assert exp_res.json()["summary"] == "Web app summary"

                post_exp = client.post("/repos/acme/web/explain", json={"force": True})
                assert post_exp.status_code == 200
                explain_service.explain_repository.assert_called_with("acme/web", force=True)

                ask_res = client.post(
                    "/repos/acme/web/ask",
                    json={
                        "question": "Tell me more",
                        "history": [{"role": "user", "content": "What is index.ts?"}],
                    },
                )
                assert ask_res.status_code == 200
                assert query_service.answer_question.call_args.kwargs["history"] == [
                    {"role": "user", "content": "What is index.ts?"}
                ]
        finally:
            app.dependency_overrides.clear()
