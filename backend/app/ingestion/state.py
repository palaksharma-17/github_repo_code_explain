"""Repository indexing status tracking and state machine."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum


class IndexStatus(StrEnum):
    """Lifecycle status of a repository index."""

    PENDING = "pending"
    INDEXING = "indexing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class RepoIndexRecord:
    """State record for a repository's indexing lifecycle."""

    repo_id: str
    status: IndexStatus = IndexStatus.PENDING
    files_indexed: int = 0
    chunks_indexed: int = 0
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

    def get(self, repo_id: str) -> RepoIndexRecord | None:
        """Retrieve the indexing record for a repository."""
        return self._records.get(repo_id)

    def start_indexing(self, repo_id: str) -> RepoIndexRecord:
        """Mark a repository as starting the indexing process."""
        record = RepoIndexRecord(
            repo_id=repo_id,
            status=IndexStatus.INDEXING,
            started_at=datetime.now(UTC),
        )
        self._records[repo_id] = record
        return record

    def mark_completed(
        self,
        repo_id: str,
        files_indexed: int,
        chunks_indexed: int,
    ) -> RepoIndexRecord:
        """Mark a repository index as successfully completed."""
        record = self._records.get(repo_id)
        if not record:
            record = RepoIndexRecord(repo_id=repo_id)
            self._records[repo_id] = record

        record.status = IndexStatus.COMPLETED
        record.files_indexed = files_indexed
        record.chunks_indexed = chunks_indexed
        record.error_message = None
        record.completed_at = datetime.now(UTC)
        return record

    def mark_failed(self, repo_id: str, error_message: str) -> RepoIndexRecord:
        """Mark a repository indexing job as failed with error details."""
        record = self._records.get(repo_id)
        if not record:
            record = RepoIndexRecord(repo_id=repo_id)
            self._records[repo_id] = record

        record.status = IndexStatus.FAILED
        record.error_message = error_message
        record.completed_at = datetime.now(UTC)
        return record

    def remove(self, repo_id: str) -> None:
        """Remove a repository from the state tracker."""
        self._records.pop(repo_id, None)

    def is_ready(self, repo_id: str) -> bool:
        """Check if a repository index is completely ready for queries."""
        rec = self._records.get(repo_id)
        return rec is not None and rec.status == IndexStatus.COMPLETED
