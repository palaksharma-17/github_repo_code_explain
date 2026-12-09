"""GitHub REST API client for fetching repository file trees, commit SHAs, and contents."""

import asyncio
import base64
import posixpath
import re
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import quote

import httpx

from app.core.config import is_placeholder_secret
from app.core.domain import RepoFile


class GitHubError(Exception):
    """Base exception for GitHub API errors."""


class GitHubRepoNotFoundError(GitHubError):
    """Raised when the specified repository or branch does not exist or is private."""


class GitHubRateLimitError(GitHubError):
    """Raised when GitHub API rate limit is exceeded."""


class GitHubAPIError(GitHubError):
    """Raised when GitHub API returns an unexpected or authentication error."""


@dataclass(frozen=True)
class GitHubFetchBundle:
    """Result of fetching a repository tree and text files from GitHub."""

    repo_id: str
    branch: str
    commit_sha: str | None
    files: list[RepoFile]
    total_bytes: int
    truncated: bool
    truncation_reason: str | None
    total_discovered: int
    skipped_count: int


# Standard binary, image, archive, and compiled file extensions skipped from RAG indexing
BINARY_EXTENSIONS: set[str] = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".ico",
    ".icns",
    ".svg",
    ".webp",
    ".avif",
    ".bmp",
    ".tiff",
    ".mp3",
    ".mp4",
    ".wav",
    ".mov",
    ".avi",
    ".webm",
    ".ogg",
    ".flac",
    ".zip",
    ".tar",
    ".gz",
    ".tgz",
    ".bz2",
    ".xz",
    ".7z",
    ".rar",
    ".exe",
    ".dll",
    ".so",
    ".dylib",
    ".wasm",
    ".o",
    ".a",
    ".lib",
    ".class",
    ".jar",
    ".war",
    ".pyc",
    ".pyo",
    ".pyd",
    ".whl",
    ".egg",
    ".bin",
    ".dat",
    ".pdf",
    ".docx",
    ".xlsx",
    ".pptx",
    ".woff",
    ".woff2",
    ".ttf",
    ".otf",
    ".eot",
    ".parquet",
    ".db",
    ".sqlite",
    ".sqlite3",
    ".pkl",
    ".pt",
    ".pth",
    ".safetensors",
    ".onnx",
}

# Build, dependency, cache, and VCS directories skipped when scanning file trees
IGNORED_DIRECTORIES: tuple[str, ...] = (
    ".git/",
    "node_modules/",
    "__pycache__/",
    ".venv/",
    "venv/",
    "env/",
    "dist/",
    "build/",
    "out/",
    "coverage/",
    ".cache/",
    ".turbo/",
    ".pytest_cache/",
    ".mypy_cache/",
    ".ruff_cache/",
    ".idea/",
    ".vscode/",
    ".next/",
    ".nuxt/",
    ".svelte-kit/",
    "vendor/",
    "target/",
)

# Auto-generated lockfiles and dependency checksums that bloat retrieval
IGNORED_FILENAMES: set[str] = {
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "bun.lock",
    "bun.lockb",
    "poetry.lock",
    "uv.lock",
    "pipfile.lock",
    "cargo.lock",
    "composer.lock",
    "gemfile.lock",
    "flake.lock",
    "go.sum",
    "shrinkwrap.yaml",
}

IGNORED_SUFFIXES: tuple[str, ...] = (
    ".min.js",
    ".min.css",
    ".min.mjs",
    ".bundle.js",
    ".chunk.js",
    ".map",
)

PRIORITY_FILENAMES: set[str] = {
    "readme.md",
    "readme.rst",
    "readme.txt",
    "readme",
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "setup.py",
    "cargo.toml",
    "go.mod",
    "dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "compose.yml",
    "compose.yaml",
    "makefile",
    ".env.example",
}

_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_.-]+$")
_BRANCH_PATTERN = re.compile(r"^[a-zA-Z0-9_./-]+$")
_GITHUB_URL_PATTERN = re.compile(
    r"^(?:(?:https?://)?(?:www\.)?github\.com/)([^/]+)/([^/]+?)(?:/tree/(.+))?$|"
    r"^([^/]+)/([^/]+)$"
)


def parse_repo_url_with_branch(url: str) -> tuple[str, str, str | None]:
    """Parse a GitHub URL or shorthand into (owner, repo, optional_branch) with SSRF protection.

    Supports:
      - https://github.com/owner/repo
      - https://github.com/owner/repo.git
      - https://github.com/owner/repo/
      - https://github.com/owner/repo/tree/branch (including nested branch names)
      - github.com/owner/repo
      - owner/repo
    """
    raw = url.strip()
    if not raw:
        raise ValueError(
            "Invalid GitHub repository URL: ''. Expected 'https://github.com/owner/repo' "
            "or 'owner/repo'."
        )

    # Explicitly reject userinfo @ attempts (e.g. https://github.com@evil.com)
    if "@" in raw:
        raise ValueError(f"SSRF Protection: URL cannot contain userinfo credentials: '{url}'")

    # Reject non-HTTP(S) schemes before matching
    if "://" in raw and not raw.lower().startswith(("https://", "http://")):
        raise ValueError(
            f"Invalid GitHub repository URL: '{url}'. Only http(s) GitHub URLs are supported."
        )

    clean_url = raw.rstrip("/")
    match = _GITHUB_URL_PATTERN.match(clean_url)
    if not match:
        raise ValueError(
            f"Invalid GitHub repository URL: '{url}'. Expected format 'owner/repo', "
            "'https://github.com/owner/repo', or 'https://github.com/owner/repo/tree/branch'."
        )

    owner = match.group(1) or match.group(4) or ""
    repo = match.group(2) or match.group(5) or ""
    branch_raw = match.group(3)

    if repo.endswith(".git") and not branch_raw:
        repo = repo[:-4]

    if not _NAME_PATTERN.match(owner) or not _NAME_PATTERN.match(repo):
        raise ValueError(
            f"Invalid repository characters in '{owner}/{repo}'. "
            "Names must be alphanumeric with - _ ."
        )

    if owner in (".", "..") or repo in (".", ".."):
        raise ValueError(f"Path traversal detected in repository name: '{owner}/{repo}'")

    branch: str | None = None
    if branch_raw is not None:
        branch_clean = branch_raw.strip("/")
        if (
            not branch_clean
            or ".." in branch_clean
            or branch_clean.startswith("/")
            or not _BRANCH_PATTERN.match(branch_clean)
        ):
            raise ValueError(
                f"Invalid branch reference in GitHub URL: '{url}'. "
                "Branch names cannot be empty or contain traversal sequences."
            )
        branch = branch_clean

    return owner, repo, branch


def parse_repo_url(url: str) -> tuple[str, str]:
    """Parse a GitHub repository URL into (owner, repo) with strict SSRF protection."""
    owner, repo, _ = parse_repo_url_with_branch(url)
    return owner, repo


def is_text_file(path: str) -> bool:
    """Determine whether a repository path is an indexable text file with traversal checks."""
    if "\x00" in path or ".." in path or path.startswith(("/", "\\")) or ":" in path:
        return False

    normalized = path.lower()
    for ignored_dir in IGNORED_DIRECTORIES:
        if normalized.startswith(ignored_dir) or f"/{ignored_dir}" in normalized:
            return False

    basename = posixpath.basename(normalized)
    if basename in IGNORED_FILENAMES or normalized.endswith(IGNORED_SUFFIXES):
        return False

    for ext in BINARY_EXTENSIONS:
        if normalized.endswith(ext):
            return False

    return True


def _tree_priority_key(item: dict[str, str | int]) -> tuple[int, int, str]:
    """Rank repository files so README, manifests, and core source precede tests/docs."""
    path = str(item.get("path", ""))
    lower = path.lower()
    basename = posixpath.basename(lower)
    depth = path.count("/")

    if basename in PRIORITY_FILENAMES:
        tier = 0
    elif any(seg in lower for seg in ("test/", "tests/", "__tests__/", "fixtures/", "docs/")):
        tier = 3
    elif lower.startswith(("src/", "app/", "lib/", "backend/", "frontend/", "cmd/", "pkg/")):
        tier = 1
    else:
        tier = 2

    return (tier, depth, lower)


class GitHubClient:
    """Client for fetching repository metadata, commit SHAs, and contents via GitHub API."""

    BASE_URL = "https://api.github.com"
    RAW_BASE_URL = "https://raw.githubusercontent.com"

    def __init__(
        self,
        token: str = "",
        max_files: int = 500,
        max_file_bytes: int = 200_000,
        max_repo_bytes: int = 10_000_000,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.token = token
        self.max_files = max_files
        self.max_file_bytes = max_file_bytes
        self.max_repo_bytes = max_repo_bytes
        self._client = client
        self.default_branches: dict[str, str] = {}

    @property
    def has_token(self) -> bool:
        """Return True when a non-placeholder GitHub token is configured."""
        return bool(self.token and not is_placeholder_secret(self.token))

    def _get_headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.has_token:
            headers["Authorization"] = f"Bearer {self.token.strip()}"
        return headers

    async def get_default_branch(
        self,
        owner: str,
        repo: str,
        client: httpx.AsyncClient | None = None,
    ) -> str:
        """Fetch the default branch name of a repository."""
        url = f"{self.BASE_URL}/repos/{owner}/{repo}"
        active_client = client or self._client or httpx.AsyncClient(timeout=30.0)
        close_client = client is None and self._client is None

        try:
            response = await active_client.get(url, headers=self._get_headers())
            self._handle_response_status(response, owner, repo)
            data = response.json()
            branch = str(data.get("default_branch", "main"))
            self.default_branches[f"{owner}/{repo}"] = branch
            return branch
        finally:
            if close_client:
                await active_client.aclose()

    async def get_commit_sha(
        self,
        owner: str,
        repo: str,
        ref: str,
        client: httpx.AsyncClient | None = None,
    ) -> str | None:
        """Fetch the head commit SHA for a branch or ref."""
        encoded_ref = quote(ref, safe="/")
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/commits/{encoded_ref}"
        active_client = client or self._client or httpx.AsyncClient(timeout=30.0)
        close_client = client is None and self._client is None

        try:
            response = await active_client.get(url, headers=self._get_headers())
            self._handle_response_status(response, owner, repo, ref=ref)
            data = response.json()
            if isinstance(data, dict) and data.get("sha"):
                return str(data["sha"])
            return None
        finally:
            if close_client:
                await active_client.aclose()

    async def get_file_tree_with_meta(
        self,
        owner: str,
        repo: str,
        branch: str,
        client: httpx.AsyncClient | None = None,
    ) -> tuple[list[dict[str, str | int]], bool, str | None]:
        """Fetch recursive git tree blobs along with GitHub truncation flag and tree SHA."""
        encoded_branch = quote(branch, safe="/")
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/git/trees/{encoded_branch}?recursive=1"
        active_client = client or self._client or httpx.AsyncClient(timeout=30.0)
        close_client = client is None and self._client is None

        try:
            response = await active_client.get(url, headers=self._get_headers())
            self._handle_response_status(response, owner, repo, ref=branch)
            data = response.json()
            tree = data.get("tree", [])
            blobs = [item for item in tree if isinstance(item, dict) and item.get("type") == "blob"]
            is_truncated = bool(data.get("truncated", False))
            tree_sha = str(data["sha"]) if data.get("sha") else None
            return blobs, is_truncated, tree_sha
        finally:
            if close_client:
                await active_client.aclose()

    async def get_file_tree(
        self,
        owner: str,
        repo: str,
        branch: str,
        client: httpx.AsyncClient | None = None,
    ) -> list[dict[str, str | int]]:
        """Fetch the recursive git tree blobs for a given branch."""
        blobs, _, _ = await self.get_file_tree_with_meta(owner, repo, branch, client=client)
        return blobs

    async def _get_blob_content_with_client(
        self,
        owner: str,
        repo: str,
        sha: str,
        client: httpx.AsyncClient | None = None,
    ) -> str:
        """Fetch and decode base64 blob content, optionally reusing a shared client."""
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/git/blobs/{sha}"
        active_client = client or self._client or httpx.AsyncClient(timeout=30.0)
        close_client = client is None and self._client is None

        try:
            response = await active_client.get(url, headers=self._get_headers())
            self._handle_response_status(response, owner, repo)
            data = response.json()
            raw_b64 = str(data.get("content", ""))
            raw_bytes = base64.b64decode(raw_b64)
            decoded = raw_bytes.decode("utf-8")
            return "" if "\x00" in decoded else decoded
        except UnicodeDecodeError:
            return ""  # Skip non-UTF-8 binary content cleanly
        finally:
            if close_client:
                await active_client.aclose()

    async def _get_raw_content_fallback(
        self,
        owner: str,
        repo: str,
        ref: str,
        path: str,
        client: httpx.AsyncClient,
    ) -> str:
        """Gracefully fetch raw public file content when unauthenticated API rate limit hits."""
        if not is_text_file(path):
            return ""
        encoded_path = quote(path, safe="/")
        encoded_ref = quote(ref, safe="/")
        url = f"{self.RAW_BASE_URL}/{owner}/{repo}/{encoded_ref}/{encoded_path}"
        response = await client.get(url)
        if response.status_code == 404:
            return ""
        if response.is_error:
            raise GitHubAPIError(
                f"Failed to fetch raw content for '{path}' (HTTP {response.status_code})."
            )
        if b"\x00" in response.content:
            return ""
        try:
            return response.content.decode("utf-8")
        except UnicodeDecodeError:
            return ""

    async def get_blob_content(self, owner: str, repo: str, sha: str) -> str:
        """Fetch and decode the base64 content of a Git blob."""
        return await self._get_blob_content_with_client(owner, repo, sha)

    async def get_file_content_by_path(
        self,
        owner: str,
        repo: str,
        file_path: str,
        branch: str | None = None,
    ) -> str | None:
        """Fetch and decode the content of a specific file in a GitHub repository."""
        encoded_path = quote(file_path, safe="/")
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/contents/{encoded_path}"
        params: dict[str, str] = {}
        if branch:
            params["ref"] = branch

        active_client = self._client or httpx.AsyncClient(timeout=30.0)
        close_client = self._client is None

        try:
            response = await active_client.get(url, headers=self._get_headers(), params=params)
            if response.status_code == 404:
                return None
            self._handle_response_status(response, owner, repo, ref=branch)
            data = response.json()
            if isinstance(data, dict) and data.get("type") == "file":
                raw_b64 = str(data.get("content", ""))
                raw_bytes = base64.b64decode(raw_b64)
                return raw_bytes.decode("utf-8", errors="replace")
            return None
        except UnicodeDecodeError:
            return None
        finally:
            if close_client:
                await active_client.aclose()

    def _build_truncation_reason(
        self,
        *,
        git_tree_truncated: bool,
        eligible_count: int,
        oversized_count: int,
        hit_bytes_cap: bool,
        kept_files: int,
    ) -> tuple[bool, str | None]:
        """Build a plain-language summary whenever repository ingestion is capped or truncated."""
        reasons: list[str] = []
        if git_tree_truncated:
            reasons.append("GitHub's git tree API truncated the directory listing")
        if eligible_count > self.max_files:
            reasons.append(
                f"kept top {self.max_files} of {eligible_count} eligible text files "
                f"(MAX_REPO_FILES={self.max_files})"
            )
        if hit_bytes_cap:
            reasons.append(
                f"stopped after {kept_files} files upon reaching the "
                f"{self.max_repo_bytes:,}-byte repository cap (MAX_REPO_BYTES)"
            )
        if oversized_count > 0:
            reasons.append(
                f"skipped {oversized_count} file(s) exceeding {self.max_file_bytes:,} bytes"
            )

        if not reasons:
            return False, None
        return True, "; ".join(reasons) + "."

    async def fetch_repository_bundle(
        self,
        repo_url: str,
        *,
        resolve_commit_sha: bool = False,
        progress_callback: Callable[[int, str], None] | None = None,
    ) -> GitHubFetchBundle:
        """Fetch prioritized text files with branch/SHA resolution and caps tracking."""
        owner, repo, requested_branch = parse_repo_url_with_branch(repo_url)
        repo_id = f"{owner}/{repo}"
        shared_client = self._client or httpx.AsyncClient(timeout=30.0)
        close_client = self._client is None

        try:
            if progress_callback:
                progress_callback(10, "Resolving repository branch and commit SHA...")

            branch = requested_branch or await self.get_default_branch(
                owner, repo, client=shared_client
            )
            self.default_branches[repo_id] = branch

            commit_sha: str | None = None
            if resolve_commit_sha:
                commit_sha = await self.get_commit_sha(owner, repo, branch, client=shared_client)

            if progress_callback:
                progress_callback(20, f"Fetching file tree for '{repo_id}' ({branch})...")

            raw_tree, git_tree_truncated, tree_sha = await self.get_file_tree_with_meta(
                owner, repo, branch, client=shared_client
            )
            effective_sha = commit_sha or tree_sha

            eligible: list[dict[str, str | int]] = []
            skipped_ignored = 0
            skipped_oversized = 0
            for item in raw_tree:
                path = str(item.get("path", ""))
                size = int(item.get("size", 0))
                sha = str(item.get("sha", ""))
                if not path or not sha:
                    skipped_ignored += 1
                    continue
                if not is_text_file(path):
                    skipped_ignored += 1
                    continue
                if size > self.max_file_bytes:
                    skipped_oversized += 1
                    continue
                eligible.append(item)

            eligible_count = len(eligible)
            sorted_eligible = sorted(eligible, key=_tree_priority_key)
            candidates = sorted_eligible[: self.max_files]

            if not candidates:
                truncated, reason = self._build_truncation_reason(
                    git_tree_truncated=git_tree_truncated,
                    eligible_count=eligible_count,
                    oversized_count=skipped_oversized,
                    hit_bytes_cap=False,
                    kept_files=0,
                )
                return GitHubFetchBundle(
                    repo_id=repo_id,
                    branch=branch,
                    commit_sha=effective_sha,
                    files=[],
                    total_bytes=0,
                    truncated=truncated,
                    truncation_reason=reason,
                    total_discovered=len(raw_tree),
                    skipped_count=skipped_ignored + skipped_oversized,
                )

            semaphore = asyncio.Semaphore(10)
            use_raw_fallback = False

            async def _fetch_one(path: str, size: int, sha: str) -> RepoFile | None:
                nonlocal use_raw_fallback
                async with semaphore:
                    if use_raw_fallback:
                        content = await self._get_raw_content_fallback(
                            owner, repo, effective_sha or branch, path, shared_client
                        )
                    else:
                        try:
                            content = await self._get_blob_content_with_client(
                                owner, repo, sha, client=shared_client
                            )
                        except GitHubRateLimitError:
                            if self.has_token or self._client is not None:
                                raise
                            use_raw_fallback = True
                            content = await self._get_raw_content_fallback(
                                owner, repo, effective_sha or branch, path, shared_client
                            )

                    if not content.strip():
                        return None
                    byte_len = len(content.encode("utf-8"))
                    if byte_len > self.max_file_bytes:
                        return None
                    return RepoFile(
                        path=path,
                        content=content,
                        size_bytes=size if size > 0 else byte_len,
                        sha=sha,
                    )

            fetched_files: list[RepoFile] = []
            batch_size = 20
            total_candidates = len(candidates)
            for offset in range(0, total_candidates, batch_size):
                batch = candidates[offset : offset + batch_size]
                batch_results = await asyncio.gather(
                    *[
                        _fetch_one(
                            str(item["path"]),
                            int(item.get("size", 0)),
                            str(item["sha"]),
                        )
                        for item in batch
                    ]
                )
                for rf in batch_results:
                    if rf is not None:
                        fetched_files.append(rf)

                if progress_callback:
                    done_count = min(offset + len(batch), total_candidates)
                    pct = 20 + int((done_count / total_candidates) * 30)
                    progress_callback(
                        pct,
                        f"Downloaded {done_count} of {total_candidates} source files...",
                    )

            # Enforce total repository bytes cap
            kept_files: list[RepoFile] = []
            total_bytes = 0
            hit_bytes_cap = False
            for rf in fetched_files:
                file_bytes = len(rf.content.encode("utf-8"))
                if kept_files and total_bytes + file_bytes > self.max_repo_bytes:
                    hit_bytes_cap = True
                    break
                kept_files.append(rf)
                total_bytes += file_bytes

            truncated, reason = self._build_truncation_reason(
                git_tree_truncated=git_tree_truncated,
                eligible_count=eligible_count,
                oversized_count=skipped_oversized,
                hit_bytes_cap=hit_bytes_cap,
                kept_files=len(kept_files),
            )
            skipped_count = (
                skipped_ignored + skipped_oversized + (len(fetched_files) - len(kept_files))
            )
            return GitHubFetchBundle(
                repo_id=repo_id,
                branch=branch,
                commit_sha=effective_sha,
                files=kept_files,
                total_bytes=total_bytes,
                truncated=truncated,
                truncation_reason=reason,
                total_discovered=len(raw_tree),
                skipped_count=skipped_count,
            )
        finally:
            if close_client:
                await shared_client.aclose()

    async def fetch_repository(self, repo_url: str) -> list[RepoFile]:
        """Fetch prioritized text files concurrently within repository constraints."""
        bundle = await self.fetch_repository_bundle(repo_url, resolve_commit_sha=False)
        return bundle.files

    def _handle_response_status(
        self,
        response: httpx.Response,
        owner: str,
        repo: str,
        ref: str | None = None,
    ) -> None:
        """Convert HTTP status codes to clear, domain-specific exceptions."""
        target = f"{owner}/{repo}" + (f" (branch/ref '{ref}')" if ref else "")
        if response.status_code == 404:
            token_hint = (
                " Verify the URL or configure GITHUB_TOKEN if this is a private repository."
                if not self.has_token
                else " Verify the repository and branch exist and GITHUB_TOKEN has access."
            )
            raise GitHubRepoNotFoundError(
                f"Repository '{target}' was not found or is private.{token_hint}"
            )
        if response.status_code == 401:
            raise GitHubAPIError(
                "GitHub authentication failed (401). Please verify GITHUB_TOKEN is valid."
            )
        if response.status_code in (403, 429):
            msg = response.text.lower()
            remaining = response.headers.get("x-ratelimit-remaining", "")
            if "rate limit" in msg or remaining == "0" or response.status_code == 429:
                raise GitHubRateLimitError(
                    "GitHub API rate limit exceeded. Wait for the rate limit window to reset "
                    "or configure a valid GITHUB_TOKEN in backend/.env for 5,000 requests/hour."
                )
            raise GitHubAPIError(
                f"GitHub access forbidden (403) for '{target}'. "
                "This repository may be private or require an authenticated GITHUB_TOKEN."
            )
        if response.is_error:
            raise GitHubAPIError(f"GitHub API error {response.status_code}: {response.text}")
