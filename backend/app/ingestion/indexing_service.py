"""Orchestrator service for end-to-end repository indexing pipeline."""

import shutil
import time
from pathlib import Path

from app.chunking.code_chunker import CodeChunker
from app.core.domain import IndexResult, RepoFile
from app.embeddings.base import BaseEmbeddingModel
from app.ingestion.github_client import GitHubClient, parse_repo_url
from app.ingestion.secrets_scanner import redact_secrets
from app.vectorstore.base import BaseVectorStore


class IndexingService:
    """Coordinates fetching from GitHub, chunking, embedding generation, and vector storage."""

    def __init__(
        self,
        github_client: GitHubClient,
        chunker: CodeChunker,
        embedding_model: BaseEmbeddingModel,
        vector_store: BaseVectorStore,
        file_storage_dir: str | Path | None = None,
    ) -> None:
        self.github_client = github_client
        self.chunker = chunker
        self.embedding_model = embedding_model
        self.vector_store = vector_store
        default_dir = Path("./chroma_data/files")
        self.file_storage_dir = Path(file_storage_dir) if file_storage_dir else default_dir

    def _normalize_repo_id(self, repo_url_or_id: str) -> tuple[str, str]:
        """Extract (owner, repo) and canonical repo_id."""
        owner, repo = parse_repo_url(repo_url_or_id)
        return owner, repo

    async def index_repository(
        self,
        repo_url: str,
        force: bool = False,
    ) -> IndexResult:
        """Run the full indexing pipeline for a GitHub repository.

        Args:
            repo_url: GitHub repository URL or 'owner/repo' identifier.
            force: When True, overwrites any previously indexed data for this repository.

        Returns:
            IndexResult summary containing files, chunks, and timing metrics.
        """
        start_time = time.perf_counter()
        owner, repo = self._normalize_repo_id(repo_url)
        repo_id = f"{owner}/{repo}"

        # 1. Check if repository is already indexed
        if not force and self.vector_store.repo_exists(repo_id):
            existing_chunks = self.vector_store.count_chunks(repo_id)
            elapsed = time.perf_counter() - start_time
            return IndexResult(
                repo_id=repo_id,
                files_indexed=0,
                chunks_indexed=existing_chunks,
                already_indexed=True,
                duration_seconds=round(elapsed, 2),
            )

        # 2. If force re-indexing, remove old embeddings first
        if force and self.vector_store.repo_exists(repo_id):
            self.vector_store.delete_repo(repo_id)

        # 3. Ingest text files from GitHub REST API
        files = await self.github_client.fetch_repository(repo_url)
        if not files:
            elapsed = time.perf_counter() - start_time
            return IndexResult(
                repo_id=repo_id,
                files_indexed=0,
                chunks_indexed=0,
                already_indexed=False,
                duration_seconds=round(elapsed, 2),
            )

        # 3.5 Sanitize secrets and credentials from code content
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

        # 4. Chunk files into line-numbered segments
        chunks = self.chunker.chunk_repository(repo_id, files)
        if not chunks:
            elapsed = time.perf_counter() - start_time
            return IndexResult(
                repo_id=repo_id,
                files_indexed=len(files),
                chunks_indexed=0,
                already_indexed=False,
                duration_seconds=round(elapsed, 2),
            )

        # 4.5 Cache sanitized full file contents for source inspection
        for file in files:
            try:
                dest = self.file_storage_dir / repo_id / file.path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(file.content, encoding="utf-8")
            except OSError:
                pass

        # 5. Generate vector embeddings for all code chunks
        contents = [chunk.content for chunk in chunks]
        embeddings = self.embedding_model.embed_texts(contents)

        # 6. Upsert chunks and embeddings into vector store
        self.vector_store.add_chunks(chunks, embeddings)

        elapsed = time.perf_counter() - start_time
        return IndexResult(
            repo_id=repo_id,
            files_indexed=len(files),
            chunks_indexed=len(chunks),
            already_indexed=False,
            duration_seconds=round(elapsed, 2),
        )

    def delete_repository(self, repo_url_or_id: str) -> None:
        """Remove a repository from the vector index and remove cached files."""
        owner, repo = self._normalize_repo_id(repo_url_or_id)
        repo_id = f"{owner}/{repo}"
        self.vector_store.delete_repo(repo_id)

        repo_files_dir = self.file_storage_dir / repo_id
        if repo_files_dir.exists():
            shutil.rmtree(repo_files_dir, ignore_errors=True)

    async def get_file_content(self, repo_id: str, file_path: str) -> str | None:
        """Retrieve full text content of a file in an indexed repository.

        Checks local cached file storage first, falling back to GitHub API on demand.
        """
        # 1. Check local file cache
        local_path = self.file_storage_dir / repo_id / file_path
        if local_path.is_file():
            try:
                return local_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass

        # 2. Fetch on-demand from GitHub REST API
        try:
            owner, repo = repo_id.split("/", 1)
            content = await self.github_client.get_file_content_by_path(owner, repo, file_path)
            if content is not None:
                clean_content, _ = redact_secrets(content)
                local_path.parent.mkdir(parents=True, exist_ok=True)
                local_path.write_text(clean_content, encoding="utf-8")
                return clean_content
        except Exception:
            pass

        return None
