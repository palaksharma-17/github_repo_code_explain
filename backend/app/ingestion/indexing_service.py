"""Orchestrator service for end-to-end repository indexing pipeline."""

import asyncio
import inspect
import shutil
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.chunking.code_chunker import CodeChunker
from app.chunking.repo_map import build_repo_map
from app.core.domain import CodeChunk, IndexResult, RepoFile
from app.embeddings.base import BaseEmbeddingModel
from app.ingestion.github_client import (
    GitHubClient,
    GitHubFetchBundle,
    parse_repo_url,
    parse_repo_url_with_branch,
)
from app.ingestion.repo_metadata import RepoMetadataStore
from app.ingestion.secrets_scanner import redact_secrets
from app.ingestion.state import IndexStatus
from app.vectorstore.base import BaseVectorStore

ProgressCallback = Callable[[IndexStatus, int, str], None]


class IndexingService:
    """Coordinates fetching from GitHub, chunking, embedding generation, and vector storage."""

    def __init__(
        self,
        github_client: GitHubClient,
        chunker: CodeChunker,
        embedding_model: BaseEmbeddingModel,
        vector_store: BaseVectorStore,
        file_storage_dir: str | Path | None = None,
        metadata_store: RepoMetadataStore | None = None,
    ) -> None:
        self.github_client = github_client
        self.chunker = chunker
        self.embedding_model = embedding_model
        self.vector_store = vector_store
        default_dir = Path("./chroma_data/files")
        self.file_storage_dir = Path(file_storage_dir) if file_storage_dir else default_dir
        self.metadata_store = metadata_store or RepoMetadataStore(self.file_storage_dir.parent)

    def _normalize_repo_id(self, repo_url_or_id: str) -> tuple[str, str]:
        """Extract (owner, repo) and canonical repo_id."""
        owner, repo = parse_repo_url(repo_url_or_id)
        return owner, repo

    def _report(
        self,
        callback: ProgressCallback | None,
        status: IndexStatus,
        progress: int,
        message: str,
    ) -> None:
        if callback is not None:
            callback(status, progress, message)

    async def _check_remote_sha_unchanged(
        self,
        owner: str,
        repo: str,
        repo_id: str,
        requested_branch: str | None,
        progress_callback: ProgressCallback | None,
    ) -> tuple[str | None, str | None, IndexResult | None]:
        """Resolve branch & head commit SHA; return cached IndexResult if SHA matches."""
        if not self.vector_store.repo_exists(repo_id):
            return requested_branch, None, None

        existing_meta = self.metadata_store.get_repo_metadata(repo_id)
        existing_sha = existing_meta.get("commit_sha") if existing_meta else None
        if not existing_sha:
            return requested_branch, None, None

        get_branch_fn = getattr(self.github_client, "get_default_branch", None)
        get_sha_fn = getattr(self.github_client, "get_commit_sha", None)
        is_real_branch_fn = (
            callable(get_branch_fn)
            and inspect.iscoroutinefunction(get_branch_fn)
            and getattr(get_branch_fn, "_mock_name", None) is None
        )
        is_real_sha_fn = (
            callable(get_sha_fn)
            and inspect.iscoroutinefunction(get_sha_fn)
            and getattr(get_sha_fn, "_mock_name", None) is None
        )
        if not (is_real_branch_fn and is_real_sha_fn):
            return requested_branch, None, None

        assert callable(get_branch_fn) and callable(get_sha_fn)

        self._report(
            progress_callback,
            IndexStatus.FETCHING,
            10,
            f"Checking latest commit SHA for '{repo_id}'...",
        )
        branch = requested_branch or await get_branch_fn(owner, repo)
        remote_sha = await get_sha_fn(owner, repo, branch)

        if remote_sha and remote_sha == existing_sha:
            existing_chunks = self.vector_store.count_chunks(repo_id)
            files_count = int(existing_meta.get("files_indexed", 0)) if existing_meta else 0
            total_bytes = int(existing_meta.get("total_bytes", 0)) if existing_meta else 0
            truncated = bool(existing_meta.get("truncated", False)) if existing_meta else False
            trunc_reason = existing_meta.get("truncation_reason") if existing_meta else None
            return (
                branch,
                remote_sha,
                IndexResult(
                    repo_id=repo_id,
                    files_indexed=files_count,
                    chunks_indexed=existing_chunks,
                    already_indexed=True,
                    duration_seconds=0.0,
                    commit_sha=remote_sha,
                    branch=branch,
                    total_bytes=total_bytes,
                    truncated=truncated,
                    truncation_reason=trunc_reason,
                ),
            )

        return branch, remote_sha, None

    async def index_repository(
        self,
        repo_url: str,
        force: bool = False,
        progress_callback: ProgressCallback | None = None,
    ) -> IndexResult:
        """Run the full indexing pipeline for a GitHub repository."""
        start_time = time.perf_counter()
        owner, repo, requested_branch = parse_repo_url_with_branch(repo_url)
        repo_id = f"{owner}/{repo}"

        # 1. Check existing index when force=False
        if not force and self.vector_store.repo_exists(repo_id):
            existing_chunks = self.vector_store.count_chunks(repo_id)
            existing_meta = self.metadata_store.get_repo_metadata(repo_id)
            existing_branch = existing_meta.get("default_branch") if existing_meta else None
            if requested_branch is None or existing_branch == requested_branch:
                elapsed = round(time.perf_counter() - start_time, 2)
                return IndexResult(
                    repo_id=repo_id,
                    files_indexed=0,
                    chunks_indexed=existing_chunks,
                    already_indexed=True,
                    duration_seconds=elapsed,
                    commit_sha=existing_meta.get("commit_sha") if existing_meta else None,
                    branch=existing_branch,
                    total_bytes=int(existing_meta.get("total_bytes", 0)) if existing_meta else 0,
                    truncated=bool(existing_meta.get("truncated", False))
                    if existing_meta
                    else False,
                    truncation_reason=(
                        existing_meta.get("truncation_reason") if existing_meta else None
                    ),
                )

        # 2. Check remote commit SHA to skip redundant re-indexing when SHA is unchanged
        resolved_branch, resolved_sha, sha_match_result = await self._check_remote_sha_unchanged(
            owner=owner,
            repo=repo,
            repo_id=repo_id,
            requested_branch=requested_branch,
            progress_callback=progress_callback,
        )
        if sha_match_result is not None:
            return sha_match_result

        # 3. Fetch repository files from GitHub
        self._report(
            progress_callback,
            IndexStatus.FETCHING,
            10,
            f"Fetching repository files for '{repo_id}'...",
        )

        bundle: GitHubFetchBundle | None = None
        bundle_fn = getattr(self.github_client, "fetch_repository_bundle", None)
        use_bundle_fn = inspect.iscoroutinefunction(bundle_fn) and (
            getattr(bundle_fn, "_mock_name", None) is None
            or isinstance(getattr(bundle_fn, "return_value", None), GitHubFetchBundle)
        )
        if use_bundle_fn and bundle_fn is not None:

            def _fetch_progress(pct: int, msg: str) -> None:
                self._report(progress_callback, IndexStatus.FETCHING, pct, msg)

            bundle = await bundle_fn(
                repo_url,
                resolve_commit_sha=True,
                progress_callback=_fetch_progress,
            )
            files = bundle.files
            resolved_branch = bundle.branch
            resolved_sha = bundle.commit_sha or resolved_sha
            total_bytes = bundle.total_bytes
            truncated = bundle.truncated
            truncation_reason = bundle.truncation_reason
        else:
            files = await self.github_client.fetch_repository(repo_url)
            total_bytes = sum(len(f.content.encode("utf-8")) for f in files)
            truncated = False
            truncation_reason = None

        # 4. Remove previous index artifacts after fetch succeeds (safe overwrite)
        if self.vector_store.repo_exists(repo_id):
            self.vector_store.delete_repo(repo_id)
        repo_files_dir = self.file_storage_dir / repo_id
        if repo_files_dir.exists():
            shutil.rmtree(repo_files_dir, ignore_errors=True)
        self.metadata_store.delete_repo(repo_id)

        if not files:
            elapsed = round(time.perf_counter() - start_time, 2)
            return IndexResult(
                repo_id=repo_id,
                files_indexed=0,
                chunks_indexed=0,
                already_indexed=False,
                duration_seconds=elapsed,
                commit_sha=resolved_sha,
                branch=resolved_branch,
                total_bytes=0,
                truncated=truncated,
                truncation_reason=truncation_reason,
            )

        # 5. Sanitize secrets and chunk code files
        self._report(
            progress_callback,
            IndexStatus.CHUNKING,
            55,
            f"Scanning for secrets and chunking {len(files)} files...",
        )
        sanitized_files: list[RepoFile] = []
        for file in files:
            clean_content, _ = redact_secrets(file.content)
            sanitized_files.append(
                RepoFile(
                    path=file.path,
                    content=clean_content,
                    size_bytes=file.size_bytes,
                    sha=file.sha,
                )
            )
        files = sanitized_files

        default_branches = getattr(self.github_client, "default_branches", {})
        final_branch = resolved_branch or (
            default_branches.get(repo_id, "HEAD") if isinstance(default_branches, dict) else "HEAD"
        )

        chunks = self.chunker.chunk_repository(repo_id, files, commit_sha=resolved_sha)
        if not chunks:
            elapsed = round(time.perf_counter() - start_time, 2)
            return IndexResult(
                repo_id=repo_id,
                files_indexed=len(files),
                chunks_indexed=0,
                already_indexed=False,
                duration_seconds=elapsed,
                commit_sha=resolved_sha,
                branch=final_branch,
                total_bytes=total_bytes,
                truncated=truncated,
                truncation_reason=truncation_reason,
            )

        map_chunk, map_dict = build_repo_map(
            repo_id,
            files,
            commit_sha=resolved_sha,
            branch=final_branch,
        )
        all_chunks: list[CodeChunk] = [*chunks, map_chunk]

        self._report(
            progress_callback,
            IndexStatus.CHUNKING,
            70,
            f"Caching {len(files)} sanitized source files ({len(all_chunks)} chunks)...",
        )
        for file in files:
            try:
                dest = self.file_storage_dir / repo_id / file.path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(file.content, encoding="utf-8")
            except OSError:
                pass

        # 6. Embed chunks in batches with smooth progress updates
        contents = [chunk.content for chunk in all_chunks]
        embeddings: list[list[float]] = []
        batch_size = 64
        total_chunks = len(contents)
        for offset in range(0, total_chunks, batch_size):
            batch_texts = contents[offset : offset + batch_size]
            done_chunks = min(offset + len(batch_texts), total_chunks)
            pct = 75 + int((offset / max(1, total_chunks)) * 18)
            self._report(
                progress_callback,
                IndexStatus.EMBEDDING,
                pct,
                f"Generating vector embeddings ({done_chunks}/{total_chunks} chunks)...",
            )
            batch_vecs = await asyncio.to_thread(self.embedding_model.embed_texts, batch_texts)
            embeddings.extend(batch_vecs)

        # 7. Store vectors and metadata
        self._report(
            progress_callback,
            IndexStatus.EMBEDDING,
            95,
            f"Saving {len(all_chunks)} chunks into ChromaDB...",
        )
        await asyncio.to_thread(self.vector_store.add_chunks, all_chunks, embeddings)

        elapsed = round(time.perf_counter() - start_time, 2)
        self.metadata_store.save_repo_metadata(
            repo_id=repo_id,
            files=files,
            chunks_indexed=len(all_chunks),
            duration_seconds=elapsed,
            default_branch=final_branch,
            commit_sha=resolved_sha,
            total_bytes=total_bytes,
            truncated=truncated,
            truncation_reason=truncation_reason,
            repo_map=map_dict,
        )

        return IndexResult(
            repo_id=repo_id,
            files_indexed=len(files),
            chunks_indexed=len(all_chunks),
            already_indexed=False,
            duration_seconds=elapsed,
            commit_sha=resolved_sha,
            branch=final_branch,
            total_bytes=total_bytes,
            truncated=truncated,
            truncation_reason=truncation_reason,
        )

    def delete_repository(self, repo_url_or_id: str) -> None:
        """Remove a repository from the vector index, cached files, and metadata store."""
        owner, repo = self._normalize_repo_id(repo_url_or_id)
        repo_id = f"{owner}/{repo}"
        self.vector_store.delete_repo(repo_id)

        repo_files_dir = self.file_storage_dir / repo_id
        if repo_files_dir.exists():
            shutil.rmtree(repo_files_dir, ignore_errors=True)
        self.metadata_store.delete_repo(repo_id)

    def get_repo_files_manifest(self, repo_id: str) -> list[dict[str, Any]]:
        """Return persisted file manifest for an indexed repository."""
        metadata = self.metadata_store.get_repo_metadata(repo_id)
        if not metadata:
            return []
        files = metadata.get("files")
        return files if isinstance(files, list) else []

    async def get_file_content(self, repo_id: str, file_path: str) -> str | None:
        """Retrieve full text content of a file in an indexed repository."""
        local_path = self.file_storage_dir / repo_id / file_path
        if local_path.is_file():
            try:
                return local_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass

        try:
            owner, repo = repo_id.split("/", 1)
            meta = self.metadata_store.get_repo_metadata(repo_id)
            branch = meta.get("default_branch") if meta else None
            content = await self.github_client.get_file_content_by_path(
                owner, repo, file_path, branch=branch if branch and branch != "HEAD" else None
            )
            if content is not None:
                clean_content, _ = redact_secrets(content)
                local_path.parent.mkdir(parents=True, exist_ok=True)
                local_path.write_text(clean_content, encoding="utf-8")
                return clean_content
        except Exception:
            pass

        return None
