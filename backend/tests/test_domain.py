"""Tests for core domain models and validation logic."""

import pytest

from app.core.domain import AnswerResponse, Citation, CodeChunk, RepoFile, RetrievalResult


class TestRepoFile:
    """Tests for RepoFile domain model."""

    def test_valid_repo_file(self) -> None:
        rf = RepoFile(
            path="src/main.py",
            content="print('hello')",
            size_bytes=14,
            sha="a1b2c3d4",
        )
        assert rf.path == "src/main.py"
        assert rf.content == "print('hello')"
        assert rf.size_bytes == 14
        assert rf.sha == "a1b2c3d4"

    def test_empty_path_raises(self) -> None:
        with pytest.raises(ValueError, match="path cannot be empty"):
            RepoFile(path="  ", content="data", size_bytes=4, sha="abc")

    def test_negative_size_raises(self) -> None:
        with pytest.raises(ValueError, match="size_bytes cannot be negative"):
            RepoFile(path="src/main.py", content="data", size_bytes=-1, sha="abc")


class TestCodeChunk:
    """Tests for CodeChunk domain model and citation formatting."""

    def test_valid_code_chunk(self) -> None:
        chunk = CodeChunk(
            repo_id="octocat/Hello-World",
            file_path="main.py",
            start_line=10,
            end_line=25,
            content="def example():\n    pass",
            language="python",
        )
        assert chunk.repo_id == "octocat/Hello-World"
        assert chunk.start_line == 10
        assert chunk.end_line == 25
        assert chunk.citation_label == "main.py#L10-L25"
        assert chunk.chunk_id.startswith("main.py:10-25:")

    def test_single_line_citation_label(self) -> None:
        chunk = CodeChunk(
            repo_id="octocat/Hello-World",
            file_path="main.py",
            start_line=5,
            end_line=5,
            content="x = 1",
        )
        assert chunk.citation_label == "main.py#L5"

    def test_start_line_zero_raises(self) -> None:
        with pytest.raises(ValueError, match="start_line must be positive"):
            CodeChunk(
                repo_id="octocat/Hello-World",
                file_path="main.py",
                start_line=0,
                end_line=10,
                content="data",
            )

    def test_end_line_before_start_line_raises(self) -> None:
        with pytest.raises(ValueError, match="end_line .* cannot be less than start_line"):
            CodeChunk(
                repo_id="octocat/Hello-World",
                file_path="main.py",
                start_line=20,
                end_line=15,
                content="data",
            )

    def test_empty_content_raises(self) -> None:
        with pytest.raises(ValueError, match="content cannot be empty"):
            CodeChunk(
                repo_id="octocat/Hello-World",
                file_path="main.py",
                start_line=1,
                end_line=5,
                content="   \n   ",
            )

    def test_empty_repo_id_raises(self) -> None:
        with pytest.raises(ValueError, match="repo_id cannot be empty"):
            CodeChunk(
                repo_id="",
                file_path="main.py",
                start_line=1,
                end_line=5,
                content="code",
            )


class TestRetrievalResult:
    """Tests for RetrievalResult domain model."""

    def test_valid_retrieval_result(self) -> None:
        chunk = CodeChunk(
            repo_id="octocat/Hello-World",
            file_path="main.py",
            start_line=1,
            end_line=5,
            content="code",
        )
        result = RetrievalResult(chunk=chunk, score=0.85)
        assert result.chunk == chunk
        assert result.score == 0.85

    def test_score_out_of_bounds_raises(self) -> None:
        chunk = CodeChunk(
            repo_id="octocat/Hello-World",
            file_path="main.py",
            start_line=1,
            end_line=5,
            content="code",
        )
        with pytest.raises(ValueError, match="score must be between"):
            RetrievalResult(chunk=chunk, score=2.5)


class TestCitationAndAnswer:
    """Tests for Citation and AnswerResponse domain models."""

    def test_citation_label(self) -> None:
        cit_range = Citation("app/main.py", 1, 10, "code")
        cit_single = Citation("app/main.py", 7, 7, "code")
        assert cit_range.label == "app/main.py#L1-L10"
        assert cit_single.label == "app/main.py#L7"

    def test_answer_response_structure(self) -> None:
        citation = Citation("app/main.py", 1, 5, "print('hi')")
        ans = AnswerResponse(
            repo_id="test/repo",
            question="What does it do?",
            answer="It prints hi.",
            citations=[citation],
            model="claude-3-7-sonnet-20250219",
        )
        assert ans.repo_id == "test/repo"
        assert len(ans.citations) == 1
        assert ans.citations[0].label == "app/main.py#L1-L5"
