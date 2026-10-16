"""GitHub REST API client for fetching repository file trees and contents."""

import base64
import re

import httpx

from app.core.domain import RepoFile


class GitHubError(Exception):
    """Base exception for GitHub API errors."""


class GitHubRepoNotFoundError(GitHubError):
    """Raised when the specified repository does not exist or is inaccessible."""


class GitHubRateLimitError(GitHubError):
    """Raised when GitHub API rate limit is exceeded."""


class GitHubAPIError(GitHubError):
    """Raised when GitHub API returns an unexpected error."""


# Standard binary and media file extensions that should not be indexed as code
BINARY_EXTENSIONS: set[str] = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".ico",
    ".svg",
    ".webp",
    ".mp3",
    ".mp4",
    ".wav",
    ".mov",
    ".avi",
    ".zip",
    ".tar",
    ".gz",
    ".7z",
    ".rar",
    ".exe",
    ".dll",
    ".so",
    ".dylib",
    ".pyc",
    ".pyo",
    ".pyd",
    ".whl",
    ".egg",
    ".bin",
    ".pdf",
    ".docx",
    ".xlsx",
    ".pptx",
    ".woff",
    ".woff2",
    ".ttf",
    ".eot",
    ".parquet",
    ".db",
    ".sqlite",
    ".sqlite3",
}

# Directories to skip when scanning file trees
IGNORED_DIRECTORIES: tuple[str, ...] = (
    ".git/",
    "node_modules/",
    "__pycache__/",
    ".venv/",
    "venv/",
    "dist/",
    "build/",
    ".idea/",
    ".vscode/",
    ".next/",
    "vendor/",
    "target/",
)


def parse_repo_url(url: str) -> tuple[str, str]:
    """Parse a GitHub repository URL into (owner, repo) with strict SSRF protection.

    Enforces that only genuine GitHub repository URLs or 'owner/repo' paths are accepted.
    Rejects any internal IPs, alternate hostnames, userinfo tricks (@), or traversal segments.
    """
    clean_url = url.strip().rstrip("/")
    if clean_url.endswith(".git"):
        clean_url = clean_url[:-4]

    # Explicitly reject userinfo @ attempts (e.g. https://attacker@github.com)
    if "@" in clean_url:
        raise ValueError(f"SSRF Protection: URL cannot contain userinfo credentials: '{url}'")

    pattern = r"^(?:https?://)?(?:www\.)?github\.com/([^/]+)/([^/]+)$|^([^/]+)/([^/]+)$"
    match = re.match(pattern, clean_url)
    if not match:
        raise ValueError(
            f"Invalid GitHub repository URL: '{url}'. Expected format 'owner/repo' "
            "or 'https://github.com/owner/repo'."
        )

    owner = match.group(1) or match.group(3)
    repo = match.group(2) or match.group(4)

    # Validate against directory traversal or injection in owner/repo names
    name_pattern = r"^[a-zA-Z0-9_.-]+$"
    if not re.match(name_pattern, owner) or not re.match(name_pattern, repo):
        raise ValueError(
            f"Invalid repository characters in '{owner}/{repo}'. "
            "Names must be alphanumeric with - _ ."
        )

    if owner in (".", "..") or repo in (".", ".."):
        raise ValueError(f"Path traversal detected in repository name: '{owner}/{repo}'")

    return owner, repo


def is_text_file(path: str) -> bool:
    """Determine whether a repository path is an indexable text file with traversal checks."""
    # Reject path traversal, null bytes, absolute paths, or drive letters
    if "\x00" in path or ".." in path or path.startswith(("/", "\\")) or ":" in path:
        return False

    normalized = path.lower()
    for ignored_dir in IGNORED_DIRECTORIES:
        if normalized.startswith(ignored_dir) or f"/{ignored_dir}" in normalized:
            return False

    for ext in BINARY_EXTENSIONS:
        if normalized.endswith(ext):
            return False

    return True


class GitHubClient:
    """Client for fetching repository metadata and file contents via GitHub REST API."""

    BASE_URL = "https://api.github.com"

    def __init__(
        self,
        token: str,
        max_files: int = 500,
        max_file_bytes: int = 200_000,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.token = token
        self.max_files = max_files
        self.max_file_bytes = max_file_bytes
        self._client = client

    def _get_headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    async def get_default_branch(self, owner: str, repo: str) -> str:
        """Fetch the default branch name of a repository."""
        url = f"{self.BASE_URL}/repos/{owner}/{repo}"
        client = self._client or httpx.AsyncClient(timeout=30.0)
        close_client = self._client is None

        try:
            response = await client.get(url, headers=self._get_headers())
            self._handle_response_status(response, owner, repo)
            data = response.json()
            return data.get("default_branch", "main")
        finally:
            if close_client:
                await client.aclose()

    async def get_file_tree(
        self,
        owner: str,
        repo: str,
        branch: str,
    ) -> list[dict[str, str | int]]:
        """Fetch the recursive git tree for a given branch."""
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/git/trees/{branch}?recursive=1"
        client = self._client or httpx.AsyncClient(timeout=30.0)
        close_client = self._client is None

        try:
            response = await client.get(url, headers=self._get_headers())
            self._handle_response_status(response, owner, repo)
            data = response.json()
            tree = data.get("tree", [])
            return [item for item in tree if item.get("type") == "blob"]
        finally:
            if close_client:
                await client.aclose()

    async def get_blob_content(self, owner: str, repo: str, sha: str) -> str:
        """Fetch and decode the base64 content of a Git blob."""
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/git/blobs/{sha}"
        client = self._client or httpx.AsyncClient(timeout=30.0)
        close_client = self._client is None

        try:
            response = await client.get(url, headers=self._get_headers())
            self._handle_response_status(response, owner, repo)
            data = response.json()
            raw_b64 = data.get("content", "")
            raw_bytes = base64.b64decode(raw_b64)
            return raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            return ""  # Skip non-UTF-8 content cleanly
        finally:
            if close_client:
                await client.aclose()

    async def get_file_content_by_path(
        self,
        owner: str,
        repo: str,
        file_path: str,
        branch: str | None = None,
    ) -> str | None:
        """Fetch and decode the content of a specific file in a GitHub repository."""
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/contents/{file_path}"
        params: dict[str, str] = {}
        if branch:
            params["ref"] = branch

        client = self._client or httpx.AsyncClient(timeout=30.0)
        close_client = self._client is None

        try:
            response = await client.get(url, headers=self._get_headers(), params=params)
            if response.status_code == 404:
                return None
            self._handle_response_status(response, owner, repo)
            data = response.json()
            if isinstance(data, dict) and data.get("type") == "file":
                raw_b64 = data.get("content", "")
                raw_bytes = base64.b64decode(raw_b64)
                return raw_bytes.decode("utf-8", errors="replace")
            return None
        except UnicodeDecodeError:
            return None
        finally:
            if close_client:
                await client.aclose()

    async def fetch_repository(self, repo_url: str) -> list[RepoFile]:
        """Fetch all text files within repository constraints."""
        owner, repo = parse_repo_url(repo_url)
        default_branch = await self.get_default_branch(owner, repo)
        raw_tree = await self.get_file_tree(owner, repo, default_branch)

        files: list[RepoFile] = []
        for item in raw_tree:
            if len(files) >= self.max_files:
                break

            path = str(item.get("path", ""))
            size = int(item.get("size", 0))
            sha = str(item.get("sha", ""))

            if not path or not sha:
                continue
            if not is_text_file(path):
                continue
            if size > self.max_file_bytes:
                continue

            content = await self.get_blob_content(owner, repo, sha)
            if not content.strip():
                continue

            files.append(
                RepoFile(
                    path=path,
                    content=content,
                    size_bytes=size,
                    sha=sha,
                )
            )

        return files

    def _handle_response_status(
        self,
        response: httpx.Response,
        owner: str,
        repo: str,
    ) -> None:
        """Convert HTTP status codes to domain-specific exceptions."""
        if response.status_code == 404:
            raise GitHubRepoNotFoundError(f"Repository '{owner}/{repo}' not found or is private.")
        if response.status_code == 403:
            msg = response.text.lower()
            if "rate limit" in msg:
                raise GitHubRateLimitError(
                    "GitHub API rate limit exceeded. Please configure a valid GITHUB_TOKEN."
                )
            raise GitHubAPIError(f"GitHub access forbidden (403): {response.text}")
        if response.is_error:
            raise GitHubAPIError(f"GitHub API error {response.status_code}: {response.text}")
