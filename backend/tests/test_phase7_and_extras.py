"""Tests for Nice-to-Have features: Mermaid diagrams, reading guide, and explain-item."""

import json
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import chromadb
import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import (
    get_explain_service,
    get_metadata_store,
    get_state_tracker,
    get_vector_store,
)
from app.chunking.code_chunker import CodeChunker
from app.chunking.diagrams import build_code_diagrams, build_reading_guide
from app.chunking.repo_map import build_repo_map
from app.core.domain import RepoFile
from app.embeddings.base import BaseEmbeddingModel
from app.generation.claude_llm import ClaudeLLMService
from app.ingestion.github_client import GitHubClient
from app.ingestion.indexing_service import IndexingService
from app.ingestion.repo_metadata import RepoMetadataStore
from app.ingestion.state import IndexStateTracker
from app.main import app
from app.retrieval.explain_service import RepoExplainService
from app.vectorstore.chroma import ChromaVectorStore


class _DummyEmbedder(BaseEmbeddingModel):
    @property
    def dimension(self) -> int:
        return 4

    @property
    def model_name(self) -> str:
        return "dummy-4d"

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[0.25] * 4 for _ in texts]

    def embed_query(self, query: str) -> list[float]:
        return [0.25] * 4


def test_diagrams_and_reading_guide_generated_from_code() -> None:
    files = [
        RepoFile("README.md", "# App\nDocs.\n", 14, "s1"),
        RepoFile("requirements.txt", "fastapi==0.115.0\npyjwt==2.8.0\n", 33, "s2"),
        RepoFile(
            "src/auth.py",
            "import jwt\ndef verify(tok: str) -> bool:\n    return bool(tok)\n",
            60,
            "s3",
        ),
        RepoFile(
            "src/server.py",
            "from src.auth import verify\ndef start():\n    return verify('ok')\n",
            64,
            "s4",
        ),
    ]
    _, map_dict = build_repo_map("acme/app", files, branch="main")
    diagrams = build_code_diagrams("acme/app", files, repo_map=map_dict)
    guide = build_reading_guide(files, repo_map=map_dict)

    assert diagrams["architecture_mermaid"].startswith("flowchart TD")
    assert "src/server.py" in diagrams["architecture_mermaid"]
    assert "src/auth.py" in diagrams["architecture_mermaid"]
    assert "-->" in diagrams["architecture_mermaid"]

    assert diagrams["dependency_mermaid"].startswith("flowchart LR")
    assert "requirements.txt" in diagrams["dependency_mermaid"]
    assert "fastapi" in diagrams["dependency_mermaid"]

    assert [step["file_path"] for step in guide[:3]] == [
        "README.md",
        "requirements.txt",
        "src/server.py",
    ]
    assert guide[0]["category"] == "Overview"
    assert guide[2]["category"] == "Entry Point"


@pytest.mark.asyncio
async def test_explain_item_endpoint_handles_files_folders_and_validation(
    tmp_path: Path,
) -> None:
    client = chromadb.EphemeralClient()
    vector_store = ChromaVectorStore(
        client=client, collection_name=f"extras_{uuid.uuid4().hex[:8]}"
    )
    embedder = _DummyEmbedder()
    metadata_store = RepoMetadataStore(base_dir=tmp_path)
    state_tracker = IndexStateTracker()

    files = [
        RepoFile("README.md", "# Demo\nDocs\n", 12, "s1"),
        RepoFile(
            "src/auth.py",
            "import jwt\ndef create_token(uid: str) -> str:\n    return uid\n",
            61,
            "s2",
        ),
        RepoFile(
            "src/server.py",
            "from src.auth import create_token\ndef main():\n    return create_token('1')\n",
            72,
            "s3",
        ),
    ]
    gh = MagicMock(spec=GitHubClient)
    gh.default_branches = {"acme/extras": "main"}
    gh.fetch_repository = AsyncMock(return_value=files)

    indexing = IndexingService(
        github_client=gh,
        chunker=CodeChunker(chunk_size_lines=40, chunk_overlap_lines=5),
        embedding_model=embedder,
        vector_store=vector_store,
        file_storage_dir=tmp_path / "files",
        metadata_store=metadata_store,
    )
    await indexing.index_repository("acme/extras")
    state_tracker.mark_completed("acme/extras", len(files), 4, commit_sha="abc987")

    # Placeholder key triggers deterministic structural AST explanation fallback
    llm = ClaudeLLMService(api_key="sk-ant-your_placeholder_key_here", model="claude-sonnet-5-5")
    explain_service = RepoExplainService(
        vector_store=vector_store,
        embedding_model=embedder,
        llm_service=llm,
        indexing_service=indexing,
        metadata_store=metadata_store,
    )

    app.dependency_overrides[get_vector_store] = lambda: vector_store
    app.dependency_overrides[get_metadata_store] = lambda: metadata_store
    app.dependency_overrides[get_state_tracker] = lambda: state_tracker
    app.dependency_overrides[get_explain_service] = lambda: explain_service

    try:
        with TestClient(app) as client_http:
            map_resp = client_http.get("/repos/acme/extras/map")
            assert map_resp.status_code == 200
            map_json = map_resp.json()
            assert "flowchart TD" in map_json["diagrams"]["architecture_mermaid"]
            assert len(map_json["start_reading"]) >= 2

            file_resp = client_http.post(
                "/repos/acme/extras/explain-item",
                json={"path": "src/auth.py", "target_type": "file"},
            )
            assert file_resp.status_code == 200
            f_body = file_resp.json()
            assert f_body["source"] == "structural"
            assert any("create_token" in s for s in f_body["key_symbols"])
            assert "jwt" in f_body["dependencies"]

            dir_resp = client_http.post(
                "/repos/acme/extras/explain-item",
                json={"path": "src", "target_type": "dir"},
            )
            assert dir_resp.status_code == 200
            d_body = dir_resp.json()
            assert d_body["target_type"] == "dir"
            assert "src/auth.py" in d_body["summary"]

            missing_resp = client_http.post(
                "/repos/acme/extras/explain-item",
                json={"path": "src/missing.py", "target_type": "file"},
            )
            assert missing_resp.status_code == 404

            bad_resp = client_http.post(
                "/repos/acme/extras/explain-item",
                json={"path": "../etc/passwd", "target_type": "file"},
            )
            assert bad_resp.status_code == 400
    finally:
        app.dependency_overrides.clear()
        _ = json
