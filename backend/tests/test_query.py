"""Tests for Claude LLM service, QueryService RAG pipeline, and citation generation."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.domain import CodeChunk, RetrievalResult
from app.embeddings.base import BaseEmbeddingModel
from app.generation.claude_llm import ClaudeLLMService
from app.retrieval.query_service import QueryService, RepositoryNotIndexedError
from app.vectorstore.base import BaseVectorStore


class TestClaudeLLMService:
    """Tests for ClaudeLLMService wrapper."""

    def test_init_validation(self) -> None:
        with pytest.raises(ValueError, match="API key cannot be empty"):
            ClaudeLLMService(api_key="   ")
        with pytest.raises(ValueError, match="model name cannot be empty"):
            ClaudeLLMService(api_key="sk-ant-test", model=" ")

    @pytest.mark.asyncio
    async def test_generate_answer_empty_prompt_raises(self) -> None:
        service = ClaudeLLMService(api_key="sk-ant-test")
        with pytest.raises(ValueError, match="Prompt cannot be empty"):
            await service.generate_answer("   ")

    @pytest.mark.asyncio
    async def test_generate_answer_success(self) -> None:
        mock_client = MagicMock()
        mock_client.messages.create = AsyncMock()

        # Simulate Claude response with text content block
        mock_block = MagicMock()
        mock_block.text = "This function initializes the database connection."
        mock_response = MagicMock()
        mock_response.content = [mock_block]
        mock_client.messages.create.return_value = mock_response

        service = ClaudeLLMService(
            api_key="sk-ant-test",
            model="claude-3-7-sonnet-20250219",
            client=mock_client,
        )

        answer = await service.generate_answer(
            prompt="What does init_db do?",
            system_prompt="You are an expert.",
        )

        assert answer == "This function initializes the database connection."
        mock_client.messages.create.assert_called_once()
        call_kwargs = mock_client.messages.create.call_args.kwargs
        assert call_kwargs["model"] == "claude-3-7-sonnet-20250219"
        assert call_kwargs["system"] == "You are an expert."
        assert call_kwargs["messages"] == [{"role": "user", "content": "What does init_db do?"}]


class DummyEmbedder(BaseEmbeddingModel):
    @property
    def dimension(self) -> int:
        return 4

    @property
    def model_name(self) -> str:
        return "dummy-4d"

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[0.1] * 4 for _ in texts]

    def embed_query(self, query: str) -> list[float]:
        return [0.1] * 4


class DummyVectorStore(BaseVectorStore):
    def __init__(self, indexed_repos: set[str] | None = None) -> None:
        self.indexed_repos = indexed_repos or set()
        self.stored_chunks: list[RetrievalResult] = []

    def add_chunks(self, chunks: list[CodeChunk], embeddings: list[list[float]]) -> None:
        for c in chunks:
            self.stored_chunks.append(RetrievalResult(chunk=c, score=0.95))
            self.indexed_repos.add(c.repo_id)

    def search(
        self,
        query_embedding: list[float],
        repo_id: str,
        limit: int = 5,
        filters: dict | None = None,
    ) -> list[RetrievalResult]:
        return [r for r in self.stored_chunks if r.chunk.repo_id == repo_id][:limit]

    def delete_repo(self, repo_id: str) -> None:
        self.indexed_repos.discard(repo_id)
        self.stored_chunks = [r for r in self.stored_chunks if r.chunk.repo_id != repo_id]

    def repo_exists(self, repo_id: str) -> bool:
        return repo_id in self.indexed_repos

    def count_chunks(self, repo_id: str | None = None) -> int:
        if repo_id:
            return len([r for r in self.stored_chunks if r.chunk.repo_id == repo_id])
        return len(self.stored_chunks)


class TestQueryService:
    """Tests for QueryService RAG workflow and citation assembly."""

    @pytest.fixture
    def mock_llm_service(self) -> ClaudeLLMService:
        service = MagicMock(spec=ClaudeLLMService)
        service.model = "claude-3-7-sonnet-20250219"
        service.generate_answer = AsyncMock()
        return service

    @pytest.mark.asyncio
    async def test_empty_question_raises(self, mock_llm_service: ClaudeLLMService) -> None:
        store = DummyVectorStore()
        embedder = DummyEmbedder()
        service = QueryService(store, embedder, mock_llm_service)

        with pytest.raises(ValueError, match="Question cannot be empty"):
            await service.answer_question("owner/repo", "   ")

    @pytest.mark.asyncio
    async def test_unindexed_repo_raises_error(self, mock_llm_service: ClaudeLLMService) -> None:
        store = DummyVectorStore(indexed_repos=set())
        embedder = DummyEmbedder()
        service = QueryService(store, embedder, mock_llm_service)

        with pytest.raises(RepositoryNotIndexedError, match="has not been indexed yet"):
            await service.answer_question("owner/unindexed", "How does it work?")

    @pytest.mark.asyncio
    async def test_indexed_repo_generates_answer_with_citations(
        self, mock_llm_service: ClaudeLLMService
    ) -> None:
        store = DummyVectorStore()
        embedder = DummyEmbedder()

        # Add sample chunk
        chunk = CodeChunk(
            repo_id="octocat/Hello-World",
            file_path="src/server.py",
            start_line=15,
            end_line=30,
            content="def start_server():\n    app.run()",
            language="python",
        )
        store.add_chunks([chunk], [[0.1] * 4])

        mock_llm_service.generate_answer.return_value = (
            "The server is started by `start_server()` [src/server.py#L15-L30]."
        )

        service = QueryService(store, embedder, mock_llm_service)
        response = await service.answer_question(
            repo_url_or_id="https://github.com/octocat/Hello-World",
            question="How is the server started?",
        )

        assert response.repo_id == "octocat/Hello-World"
        assert response.question == "How is the server started?"
        assert "start_server()" in response.answer
        assert len(response.citations) == 1

        citation = response.citations[0]
        assert citation.file_path == "src/server.py"
        assert citation.start_line == 15
        assert citation.end_line == 30
        assert citation.label == "src/server.py#L15-L30"
        assert citation.snippet == "def start_server():\n    app.run()"

    @pytest.mark.asyncio
    async def test_no_matching_chunks_returns_graceful_message(
        self, mock_llm_service: ClaudeLLMService
    ) -> None:
        store = DummyVectorStore(indexed_repos={"octocat/Hello-World"})
        # No chunks in stored_chunks
        embedder = DummyEmbedder()
        service = QueryService(store, embedder, mock_llm_service)

        response = await service.answer_question("octocat/Hello-World", "What database is used?")

        assert "No relevant code chunks were found" in response.answer
        assert response.citations == []
        mock_llm_service.generate_answer.assert_not_called()
