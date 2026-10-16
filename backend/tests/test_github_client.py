"""Tests for GitHub REST API client, URL parsing, and file filtering."""

import base64

import pytest
from pytest_httpx import HTTPXMock

from app.ingestion.github_client import (
    GitHubAPIError,
    GitHubClient,
    GitHubRateLimitError,
    GitHubRepoNotFoundError,
    is_text_file,
    parse_repo_url,
)


class TestUrlParsingAndFiltering:
    """Tests for repository URL parsing and file extension filters."""

    @pytest.mark.parametrize(
        ("url", "expected_owner", "expected_repo"),
        [
            ("https://github.com/owner/repo", "owner", "repo"),
            ("https://github.com/owner/repo.git", "owner", "repo"),
            ("https://github.com/owner/repo/", "owner", "repo"),
            ("github.com/owner/repo", "owner", "repo"),
            ("owner/repo", "owner", "repo"),
            ("https://www.github.com/pallets/flask", "pallets", "flask"),
        ],
    )
    def test_parse_valid_repo_url(self, url: str, expected_owner: str, expected_repo: str) -> None:
        owner, repo = parse_repo_url(url)
        assert owner == expected_owner
        assert repo == expected_repo

    @pytest.mark.parametrize(
        "invalid_url",
        [
            "https://gitlab.com/owner/repo",
            "not-a-valid-url",
            "https://github.com/",
            "",
            "owner",
        ],
    )
    def test_parse_invalid_repo_url_raises(self, invalid_url: str) -> None:
        with pytest.raises(ValueError, match="Invalid GitHub repository URL"):
            parse_repo_url(invalid_url)

    def test_is_text_file_accepted(self) -> None:
        assert is_text_file("main.py") is True
        assert is_text_file("src/utils.ts") is True
        assert is_text_file("README.md") is True
        assert is_text_file("Cargo.toml") is True
        assert is_text_file("Makefile") is True

    def test_is_text_file_rejected(self) -> None:
        assert is_text_file("logo.png") is False
        assert is_text_file("video.mp4") is False
        assert is_text_file("node_modules/index.js") is False
        assert is_text_file(".venv/lib/site.py") is False
        assert is_text_file(".git/config") is False
        assert is_text_file("data.parquet") is False


class TestGitHubClientAPI:
    """Tests for GitHubClient HTTP operations using pytest-httpx mock."""

    @pytest.mark.asyncio
    async def test_get_default_branch(self, httpx_mock: HTTPXMock) -> None:
        httpx_mock.add_response(
            url="https://api.github.com/repos/test-owner/test-repo",
            json={"default_branch": "develop"},
            status_code=200,
        )

        client = GitHubClient(token="mock_token")
        branch = await client.get_default_branch("test-owner", "test-repo")
        assert branch == "develop"

    @pytest.mark.asyncio
    async def test_repo_not_found_raises_exception(self, httpx_mock: HTTPXMock) -> None:
        httpx_mock.add_response(
            url="https://api.github.com/repos/test-owner/private-repo",
            status_code=404,
            json={"message": "Not Found"},
        )

        client = GitHubClient(token="mock_token")
        with pytest.raises(GitHubRepoNotFoundError):
            await client.get_default_branch("test-owner", "private-repo")

    @pytest.mark.asyncio
    async def test_rate_limit_raises_exception(self, httpx_mock: HTTPXMock) -> None:
        httpx_mock.add_response(
            url="https://api.github.com/repos/test-owner/test-repo",
            status_code=403,
            text="API rate limit exceeded for user",
        )

        client = GitHubClient(token="mock_token")
        with pytest.raises(GitHubRateLimitError):
            await client.get_default_branch("test-owner", "test-repo")

    @pytest.mark.asyncio
    async def test_unexpected_api_error_raises(self, httpx_mock: HTTPXMock) -> None:
        httpx_mock.add_response(
            url="https://api.github.com/repos/test-owner/test-repo",
            status_code=500,
            text="Internal Server Error",
        )

        client = GitHubClient(token="mock_token")
        with pytest.raises(GitHubAPIError):
            await client.get_default_branch("test-owner", "test-repo")

    @pytest.mark.asyncio
    async def test_get_file_tree_filters_blobs(self, httpx_mock: HTTPXMock) -> None:
        httpx_mock.add_response(
            url="https://api.github.com/repos/test-owner/test-repo/git/trees/main?recursive=1",
            status_code=200,
            json={
                "tree": [
                    {"path": "src", "type": "tree"},
                    {"path": "src/main.py", "type": "blob", "size": 100, "sha": "sha1"},
                    {"path": "README.md", "type": "blob", "size": 50, "sha": "sha2"},
                ]
            },
        )

        client = GitHubClient(token="mock_token")
        tree = await client.get_file_tree("test-owner", "test-repo", "main")
        assert len(tree) == 2
        assert tree[0]["path"] == "src/main.py"
        assert tree[1]["path"] == "README.md"

    @pytest.mark.asyncio
    async def test_get_blob_content(self, httpx_mock: HTTPXMock) -> None:
        raw_code = "def hello():\n    return 'world'\n"
        encoded = base64.b64encode(raw_code.encode("utf-8")).decode("utf-8")

        httpx_mock.add_response(
            url="https://api.github.com/repos/test-owner/test-repo/git/blobs/blobsha",
            status_code=200,
            json={"content": encoded, "encoding": "base64"},
        )

        client = GitHubClient(token="mock_token")
        content = await client.get_blob_content("test-owner", "test-repo", "blobsha")
        assert content == raw_code

    @pytest.mark.asyncio
    async def test_fetch_repository_end_to_end(self, httpx_mock: HTTPXMock) -> None:
        # Mock repo endpoint
        httpx_mock.add_response(
            url="https://api.github.com/repos/test-owner/test-repo",
            status_code=200,
            json={"default_branch": "main"},
        )

        # Mock git tree endpoint
        httpx_mock.add_response(
            url="https://api.github.com/repos/test-owner/test-repo/git/trees/main?recursive=1",
            status_code=200,
            json={
                "tree": [
                    {"path": "app.py", "type": "blob", "size": 25, "sha": "sha_app"},
                    {"path": "icon.png", "type": "blob", "size": 1000, "sha": "sha_icon"},
                    {"path": "huge.txt", "type": "blob", "size": 999999, "sha": "sha_huge"},
                ]
            },
        )

        # Mock blob endpoint for valid text file
        code_b64 = base64.b64encode(b"print('hello')").decode("utf-8")
        httpx_mock.add_response(
            url="https://api.github.com/repos/test-owner/test-repo/git/blobs/sha_app",
            status_code=200,
            json={"content": code_b64, "encoding": "base64"},
        )

        client = GitHubClient(token="mock_token", max_files=10, max_file_bytes=500)
        repo_files = await client.fetch_repository("https://github.com/test-owner/test-repo")

        assert len(repo_files) == 1
        assert repo_files[0].path == "app.py"
        assert repo_files[0].content == "print('hello')"
        assert repo_files[0].size_bytes == 25
