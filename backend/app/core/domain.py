"""Core domain models for repository indexing, chunking, and retrieval."""

import hashlib
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class RepoFile:
    """Represents a text file fetched from a GitHub repository."""

    path: str
    content: str
    size_bytes: int
    sha: str

    def __post_init__(self) -> None:
        if not self.path.strip():
            raise ValueError("File path cannot be empty")
        if self.size_bytes < 0:
            raise ValueError("File size_bytes cannot be negative")


@dataclass(frozen=True)
class CodeChunk:
    """Represents a chunk of code, documentation, or repo map with metadata."""

    repo_id: str
    file_path: str
    start_line: int
    end_line: int
    content: str
    language: str = "text"
    metadata: dict[str, Any] = field(default_factory=dict)
    commit_sha: str | None = None
    chunk_type: str = "code_window"

    def __post_init__(self) -> None:
        if not self.repo_id.strip():
            raise ValueError("repo_id cannot be empty")
        if not self.file_path.strip():
            raise ValueError("file_path cannot be empty")
        if self.start_line <= 0:
            raise ValueError(f"start_line must be positive, got {self.start_line}")
        if self.end_line < self.start_line:
            raise ValueError(
                f"end_line ({self.end_line}) cannot be less than start_line ({self.start_line})"
            )
        if not self.content.strip():
            raise ValueError("content cannot be empty")
        if not self.chunk_type.strip():
            raise ValueError("chunk_type cannot be empty")

    @property
    def chunk_id(self) -> str:
        """Deterministic chunk identifier based on repository, path, and line range."""
        raw_key = f"{self.repo_id}:{self.file_path}:{self.start_line}-{self.end_line}"
        digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:16]
        return f"{self.file_path}:{self.start_line}-{self.end_line}:{digest}"

    @property
    def citation_label(self) -> str:
        """Human-readable citation format: path#L{start}-L{end}."""
        if self.start_line == self.end_line:
            return f"{self.file_path}#L{self.start_line}"
        return f"{self.file_path}#L{self.start_line}-L{self.end_line}"


@dataclass(frozen=True)
class RetrievalResult:
    """A retrieved code chunk paired with similarity score."""

    chunk: CodeChunk
    score: float

    def __post_init__(self) -> None:
        if not (0.0 <= self.score <= 2.0):  # Cosine distance or similarity range
            raise ValueError(f"score must be between 0.0 and 2.0, got {self.score}")


@dataclass(frozen=True)
class Citation:
    """Structured citation reference for an answer."""

    file_path: str
    start_line: int
    end_line: int
    snippet: str
    commit_sha: str | None = None

    @property
    def label(self) -> str:
        if self.start_line == self.end_line:
            return f"{self.file_path}#L{self.start_line}"
        return f"{self.file_path}#L{self.start_line}-L{self.end_line}"


@dataclass(frozen=True)
class AnswerResponse:
    """Final answer returned to the user with citations."""

    repo_id: str
    question: str
    answer: str
    citations: list[Citation]
    model: str


@dataclass(frozen=True)
class IndexResult:
    """Summary of a completed repository indexing operation."""

    repo_id: str
    files_indexed: int
    chunks_indexed: int
    already_indexed: bool = False
    duration_seconds: float = 0.0
    commit_sha: str | None = None
    branch: str | None = None
    total_bytes: int = 0
    truncated: bool = False
    truncation_reason: str | None = None
