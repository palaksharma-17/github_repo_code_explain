"""Repository indexing status tracking and state machine."""

import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum


class IndexStatus(StrEnum):
    """Lifecycle status of a repository index."""

    QUEUED = "queued"
    FETCHING = "fetching"
    CHUNKING = "chunking"
    EMBEDDING = "embedding"
    READY = "ready"
    FAILED = "failed"


ACTIVE_INDEX_STATUSES: tuple[IndexStatus, ...] = (
    IndexStatus.QUEUED,
    IndexStatus.FETCHING,
    IndexStatus.CHUNKING,
    IndexStatus.EMBEDDING,
)


@dataclass
class RepoIndexRecord:
    """State record for a repository's indexing lifecycle and progress."""

    repo_id: str
    status: IndexStatus = IndexStatus.QUEUED
    progress: int = 0
    message: str | None = None
    commit_sha: str | None = None
    branch: str | None = None
    files_indexed: int = 0
    chunks_indexed: int = 0
    total_bytes: int = 0
    truncated: bool = False
    truncation_reason: str | None = None
    error_message: str | None = None
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime | None = None

    @property
    def duration_seconds(self) -> float:
        """Calculate elapsed or total runtime in seconds."""
        end = self.completed_at or datetime.now(UTC)
        return round((end - self.started_at).total_seconds(), 2)


class IndexStateTracker:
    """In-memory thread-safe state store for repository indexing operations."""

    def __init__(self) -> None:
        self._records: dict[str, RepoIndexRecord] = {}
        self._lock = threading.Lock()

    def get(self, repo_id: str) -> RepoIndexRecord | None:
        """Retrieve the indexing record for a repository."""
        with self._lock:
            return self._records.get(repo_id)

    def start_indexing(
        self,
        repo_id: str,
        branch: str | None = None,
        message: str = "Repository queued for indexing.",
    ) -> RepoIndexRecord:
        """Queue a repository for background ingestion."""
        with self._lock:
            record = RepoIndexRecord(
                repo_id=repo_id,
                status=IndexStatus.QUEUED,
                progress=0,
                message=message,
                branch=branch,
                started_at=datetime.now(UTC),
            )
            self._records[repo_id] = record
            return record

    def update_progress(
        self,
        repo_id: str,
        status: IndexStatus,
        progress: int,
        message: str | None = None,
        commit_sha: str | None = None,
        branch: str | None = None,
    ) -> RepoIndexRecord:
        """Update stage, progress percentage (0-100), and optional status message."""
        with self._lock:
            record = self._records.get(repo_id)
            if not record:
                record = RepoIndexRecord(repo_id=repo_id)
                self._records[repo_id] = record

            record.status = status
            record.progress = max(0, min(100, progress))
            if message is not None:
                record.message = message
            if commit_sha is not None:
                record.commit_sha = commit_sha
            if branch is not None:
                record.branch = branch
            return record

    def mark_completed(
        self,
        repo_id: str,
        files_indexed: int,
        chunks_indexed: int,
        *,
        commit_sha: str | None = None,
        branch: str | None = None,
        total_bytes: int = 0,
        truncated: bool = False,
        truncation_reason: str | None = None,
        message: str | None = None,
    ) -> RepoIndexRecord:
        """Mark a repository index as ready for explanation and Q&A."""
        with self._lock:
            record = self._records.get(repo_id)
            if not record:
                record = RepoIndexRecord(repo_id=repo_id)
                self._records[repo_id] = record

            record.status = IndexStatus.READY
            record.progress = 100
            record.files_indexed = files_indexed
            record.chunks_indexed = chunks_indexed
            if commit_sha is not None:
                record.commit_sha = commit_sha
            if branch is not None:
                record.branch = branch
            record.total_bytes = total_bytes
            record.truncated = truncated
            record.truncation_reason = truncation_reason
            record.message = message or (
                f"Ready: indexed {files_indexed} files into {chunks_indexed} chunks."
            )
            record.error_message = None
            record.completed_at = datetime.now(UTC)
            return record

    def mark_failed(self, repo_id: str, error_message: str) -> RepoIndexRecord:
        """Mark a repository indexing job as failed with error details."""
        with self._lock:
            record = self._records.get(repo_id)
            if not record:
                record = RepoIndexRecord(repo_id=repo_id)
                self._records[repo_id] = record

            record.status = IndexStatus.FAILED
            record.error_message = error_message
            record.message = error_message
            record.completed_at = datetime.now(UTC)
            return record

    def remove(self, repo_id: str) -> None:
        """Remove a repository from the state tracker."""
        with self._lock:
            self._records.pop(repo_id, None)

    def is_ready(self, repo_id: str) -> bool:
        """Check if a repository index is completely ready for queries."""
        with self._lock:
            rec = self._records.get(repo_id)
            return rec is not None and rec.status == IndexStatus.READY
