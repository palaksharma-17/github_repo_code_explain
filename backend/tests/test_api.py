"""Integration tests for all FastAPI REST endpoints, error envelopes, and middleware."""

from collections.abc import Generator
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import (
    get_indexing_service,
    get_query_service,
    get_rate_limiter,
    get_state_tracker,
    get_vector_store,
)
from app.api.middleware import InMemoryRateLimiter
from app.core.domain import AnswerResponse, Citation, IndexResult
from app.ingestion.indexing_service import IndexingService
from app.ingestion.state import IndexStateTracker
from app.main import app
from app.retrieval.query_service import QueryService
from app.vectorstore.base import BaseVectorStore


@pytest.fixture
def test_rate_limiter() -> InMemoryRateLimiter:
    """Fresh in-memory rate limiter for testing."""
    return InMemoryRateLimiter(max_requests=5, window_seconds=60.0)


@pytest.fixture
def test_state_tracker() -> IndexStateTracker:
    """Fresh state tracker for testing."""
    return IndexStateTracker()


@pytest.fixture
def mock_indexing_service() -> IndexingService:
    service = MagicMock(spec=IndexingService)
    service.index_repository = AsyncMock()
    service.delete_repository = MagicMock()
    return service


@pytest.fixture
def mock_query_service() -> QueryService:
    service = MagicMock(spec=QueryService)
    service.answer_question = AsyncMock()
    return service


@pytest.fixture
def mock_vector_store() -> BaseVectorStore:
    store = MagicMock(spec=BaseVectorStore)
    store.repo_exists.return_value = True
    store.count_chunks.return_value = 25
    return store


@pytest.fixture
def client(
    mock_indexing_service: IndexingService,
    mock_query_service: QueryService,
    mock_vector_store: BaseVectorStore,
    test_state_tracker: IndexStateTracker,
    test_rate_limiter: InMemoryRateLimiter,
) -> Generator[TestClient, None, None]:
    test_rate_limiter.reset()
    app.state.rate_limiter = test_rate_limiter

    app.dependency_overrides[get_indexing_service] = lambda: mock_indexing_service
    app.dependency_overrides[get_query_service] = lambda: mock_query_service
    app.dependency_overrides[get_vector_store] = lambda: mock_vector_store
    app.dependency_overrides[get_state_tracker] = lambda: test_state_tracker
    app.dependency_overrides[get_rate_limiter] = lambda: test_rate_limiter

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestCreateRepoEndpoint:
    """Tests for POST /repos endpoint."""

    def test_create_repo_starts_indexing(
        self,
        client: TestClient,
        mock_indexing_service: IndexingService,
        mock_vector_store: BaseVectorStore,
    ) -> None:
        mock_vector_store.repo_exists.return_value = False
        mock_indexing_service.index_repository.return_value = IndexResult(
            repo_id="octocat/Hello-World",
            files_indexed=3,
            chunks_indexed=10,
        )

        response = client.post(
            "/repos",
            json={"url": "https://github.com/octocat/Hello-World"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["repo_id"] == "octocat/Hello-World"
        assert data["status"] == "queued"
        assert data["progress"] == 0
        assert "queued" in data["message"].lower()

    def test_create_repo_already_indexed(
        self,
        client: TestClient,
        mock_vector_store: BaseVectorStore,
    ) -> None:
        mock_vector_store.repo_exists.return_value = True
        mock_vector_store.count_chunks.return_value = 50

        response = client.post(
            "/repos",
            json={"url": "octocat/Hello-World", "force": False},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["repo_id"] == "octocat/Hello-World"
        assert data["status"] == "ready"
        assert data["progress"] == 100
        assert "already indexed" in data["message"]

    def test_create_repo_accepts_tree_branch_url(
        self,
        client: TestClient,
        mock_indexing_service: IndexingService,
        mock_vector_store: BaseVectorStore,
    ) -> None:
        mock_vector_store.repo_exists.return_value = False
        mock_indexing_service.index_repository.return_value = IndexResult(
            repo_id="pallets/flask",
            files_indexed=2,
            chunks_indexed=4,
            branch="main",
        )

        response = client.post(
            "/repos",
            json={"url": "https://github.com/pallets/flask/tree/main"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["repo_id"] == "pallets/flask"
        assert data["branch"] == "main"
        assert data["status"] == "queued"

    def test_create_repo_bad_url_returns_consistent_error(self, client: TestClient) -> None:
        response = client.post(
            "/repos",
            json={"url": "not_a_valid_github_url"},
        )

        assert response.status_code == 422 or response.status_code == 400
        data = response.json()
        assert "error" in data
        assert data["error"]["code"] in ("BAD_REQUEST", "VALIDATION_ERROR")
        assert len(data["error"]["message"]) > 0


class TestGetStatusEndpoint:
    """Tests for GET /repos/{repo_id}/status."""

    def test_get_status_from_state_tracker(
        self,
        client: TestClient,
        test_state_tracker: IndexStateTracker,
    ) -> None:
        from app.ingestion.state import IndexStatus

        test_state_tracker.start_indexing("pallets/flask", branch="main")
        test_state_tracker.update_progress(
            "pallets/flask",
            IndexStatus.EMBEDDING,
            82,
            "Generating embeddings...",
            commit_sha="abc1234def",
        )

        response = client.get("/repos/pallets/flask/status")
        assert response.status_code == 200
        data = response.json()
        assert data["repo_id"] == "pallets/flask"
        assert data["status"] == "embedding"
        assert data["progress"] == 82
        assert data["commit_sha"] == "abc1234def"
        assert data["branch"] == "main"

    def test_get_status_unknown_repo_returns_404(
        self,
        client: TestClient,
        mock_vector_store: BaseVectorStore,
    ) -> None:
        mock_vector_store.repo_exists.return_value = False

        response = client.get("/repos/unknown/unindexed-repo/status")
        assert response.status_code == 404
        data = response.json()
        assert data["error"]["code"] == "NOT_FOUND"
        assert "has not been submitted" in data["error"]["message"]


class TestAskEndpoint:
    """Tests for POST /repos/{repo_id}/ask."""

    def test_ask_before_indexing_finishes_returns_409_conflict(
        self,
        client: TestClient,
        test_state_tracker: IndexStateTracker,
    ) -> None:
        # Mark repo as currently indexing
        test_state_tracker.start_indexing("octocat/Hello-World")

        response = client.post(
            "/repos/octocat/Hello-World/ask",
            json={"question": "What is the entrypoint?"},
        )

        assert response.status_code == 409
        data = response.json()
        assert data["error"]["code"] == "CONFLICT"
        assert "currently indexing" in data["error"]["message"].lower()

    def test_ask_unknown_repo_returns_404(
        self,
        client: TestClient,
        mock_vector_store: BaseVectorStore,
    ) -> None:
        mock_vector_store.repo_exists.return_value = False

        response = client.post(
            "/repos/unknown/repo/ask",
            json={"question": "How does it work?"},
        )

        assert response.status_code == 404
        data = response.json()
        assert data["error"]["code"] == "NOT_FOUND"

    def test_ask_success_returns_citations(
        self,
        client: TestClient,
        mock_query_service: QueryService,
        test_state_tracker: IndexStateTracker,
    ) -> None:
        test_state_tracker.mark_completed("octocat/Hello-World", 1, 1)

        citation = Citation(
            file_path="main.py",
            start_line=1,
            end_line=10,
            snippet="def main(): pass",
        )
        mock_query_service.answer_question.return_value = AnswerResponse(
            repo_id="octocat/Hello-World",
            question="Where is main?",
            answer="In `main.py` [main.py#L1-L10].",
            citations=[citation],
            model="claude-3-7-sonnet-20250219",
        )

        response = client.post(
            "/repos/octocat/Hello-World/ask",
            json={"question": "Where is main?", "top_k": 3},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["repo_id"] == "octocat/Hello-World"
        assert len(data["citations"]) == 1
        assert data["citations"][0]["label"] == "main.py#L1-L10"

    def test_ask_streaming_returns_sse(
        self,
        client: TestClient,
        mock_query_service: QueryService,
        test_state_tracker: IndexStateTracker,
    ) -> None:
        test_state_tracker.mark_completed("octocat/Hello-World", 1, 1)

        async def dummy_sse_stream(*args, **kwargs):
            yield 'event: citations\ndata: [{"label": "test.py#L1-L5"}]\n\n'
            yield 'event: token\ndata: {"text": "Hello"}\n\n'
            yield "event: done\ndata: [DONE]\n\n"

        mock_query_service.stream_question.return_value = dummy_sse_stream()

        response = client.post(
            "/repos/octocat/Hello-World/ask",
            json={"question": "Say hello", "stream": True},
        )

        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
        content = response.text
        assert "event: citations" in content
        assert "event: token" in content
        assert "event: done" in content


class TestDeleteEndpoint:
    """Tests for DELETE /repos/{repo_id}."""

    def test_delete_repo(
        self,
        client: TestClient,
        mock_indexing_service: IndexingService,
        test_state_tracker: IndexStateTracker,
    ) -> None:
        test_state_tracker.mark_completed("octocat/Hello-World", 2, 5)

        response = client.delete("/repos/octocat/Hello-World")
        assert response.status_code == 200
        assert "successfully removed" in response.json()["message"]
        assert test_state_tracker.get("octocat/Hello-World") is None
        mock_indexing_service.delete_repository.assert_called_once_with("octocat/Hello-World")


class TestSecurityAndMiddleware:
    """Tests for request size limiting and rate limiting."""

    def test_request_size_limit_rejects_oversized_payload(self, client: TestClient) -> None:
        # Create payload larger than 1MB
        oversized_data = "x" * (1_048_576 + 50)
        response = client.post(
            "/repos",
            content=oversized_data,
            headers={"Content-Length": str(len(oversized_data))},
        )
        assert response.status_code == 413
        data = response.json()
        assert data["error"]["code"] == "PAYLOAD_TOO_LARGE"

    def test_rate_limiting_enforcement(
        self,
        client: TestClient,
        test_rate_limiter: InMemoryRateLimiter,
    ) -> None:
        # Limit is 5 requests per minute for this fixture
        test_rate_limiter.max_requests = 3

        # Send 3 permitted requests
        for _ in range(3):
            res = client.get("/repos/octocat/Hello-World/status")
            assert res.status_code == 200

        # 4th request must be rate limited
        res = client.get("/repos/octocat/Hello-World/status")
        assert res.status_code == 429
        data = res.json()
        assert data["error"]["code"] == "RATE_LIMIT_EXCEEDED"
        assert "Retry-After" in res.headers


class TestGetRepositoryFileEndpoint:
    """Tests for GET /repos/{repo_id}/files endpoint and path traversal defenses."""

    def test_get_file_success(
        self,
        client: TestClient,
        mock_indexing_service: IndexingService,
        test_state_tracker: IndexStateTracker,
    ) -> None:
        test_state_tracker.mark_completed("octocat/Hello-World", 1, 1)
        mock_indexing_service.get_file_content = AsyncMock(
            return_value="def hello():\n    return 'world'\n"
        )

        response = client.get("/repos/octocat/Hello-World/files?path=src/hello.py")
        assert response.status_code == 200
        data = response.json()
        assert data["repo_id"] == "octocat/Hello-World"
        assert data["path"] == "src/hello.py"
        assert "def hello():" in data["content"]
        assert data["total_lines"] == 2

    @pytest.mark.parametrize(
        "invalid_path",
        [
            "",
            "   ",
            "../etc/passwd",
            "../../secret.py",
            "src/../../etc/shadow",
            "/etc/passwd",
            "/var/log/app.log",
            "C:\\Windows\\System32\\cmd.exe",
            "foo\\bar.py",
            "..\\..\\secret.py",
            "app.py%00.jpg",
            ".git/config",
            ".env",
            ".env.production",
        ],
    )
    def test_path_traversal_and_malicious_inputs_rejected(
        self,
        client: TestClient,
        test_state_tracker: IndexStateTracker,
        invalid_path: str,
    ) -> None:
        test_state_tracker.mark_completed("octocat/Hello-World", 1, 1)

        response = client.get("/repos/octocat/Hello-World/files", params={"path": invalid_path})
        assert response.status_code == 400
        data = response.json()
        assert data["error"]["code"] == "BAD_REQUEST"

    def test_raw_null_byte_validation_direct(self) -> None:
        from fastapi import HTTPException

        from app.api.routes import _validate_and_sanitize_path

        with pytest.raises(HTTPException) as exc_info:
            _validate_and_sanitize_path("foo\x00bar.py")
        assert exc_info.value.status_code == 400

    def test_get_file_not_found(
        self,
        client: TestClient,
        mock_indexing_service: IndexingService,
        test_state_tracker: IndexStateTracker,
    ) -> None:
        test_state_tracker.mark_completed("octocat/Hello-World", 1, 1)
        mock_indexing_service.get_file_content = AsyncMock(return_value=None)

        response = client.get("/repos/octocat/Hello-World/files?path=missing.py")
        assert response.status_code == 404
        data = response.json()
        assert data["error"]["code"] == "NOT_FOUND"

    def test_get_file_repo_not_indexed(
        self,
        client: TestClient,
        mock_vector_store: BaseVectorStore,
    ) -> None:
        mock_vector_store.repo_exists.return_value = False

        response = client.get("/repos/unknown/repo/files?path=main.py")
        assert response.status_code == 404
        data = response.json()
        assert data["error"]["code"] == "NOT_FOUND"

    def test_get_file_conflict_while_indexing(
        self,
        client: TestClient,
        test_state_tracker: IndexStateTracker,
    ) -> None:
        test_state_tracker.start_indexing("octocat/Hello-World")

        response = client.get("/repos/octocat/Hello-World/files?path=main.py")
        assert response.status_code == 409
        data = response.json()
        assert data["error"]["code"] == "CONFLICT"
