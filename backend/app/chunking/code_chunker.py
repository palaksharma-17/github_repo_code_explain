"""Line-based source code chunker that preserves 1-indexed line numbers and language."""

import os

from app.core.domain import CodeChunk, RepoFile

# File extension to syntax language mapping
EXTENSION_LANGUAGE_MAP: dict[str, str] = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".cc": "cpp",
    ".cs": "csharp",
    ".rb": "ruby",
    ".php": "php",
    ".html": "html",
    ".css": "css",
    ".scss": "css",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".md": "markdown",
    ".sql": "sql",
    ".sh": "shell",
    ".bash": "shell",
    ".zsh": "shell",
}


def detect_language(file_path: str) -> str:
    """Detect programming language from file extension."""
    _, ext = os.path.splitext(file_path.lower())
    return EXTENSION_LANGUAGE_MAP.get(ext, "text")


class CodeChunker:
    """Splits source code files into overlapping chunks with precise line numbering."""

    def __init__(
        self,
        chunk_size_lines: int = 60,
        chunk_overlap_lines: int = 10,
    ) -> None:
        if chunk_size_lines <= 0:
            raise ValueError(f"chunk_size_lines must be positive, got {chunk_size_lines}")
        if chunk_overlap_lines < 0:
            raise ValueError(f"chunk_overlap_lines cannot be negative, got {chunk_overlap_lines}")
        if chunk_overlap_lines >= chunk_size_lines:
            raise ValueError(
                f"chunk_overlap_lines ({chunk_overlap_lines}) must be strictly less "
                f"than chunk_size_lines ({chunk_size_lines})"
            )

        self.chunk_size_lines = chunk_size_lines
        self.chunk_overlap_lines = chunk_overlap_lines
        self.step_size = chunk_size_lines - chunk_overlap_lines

    def chunk_file(
        self,
        repo_id: str,
        file_path: str,
        content: str,
    ) -> list[CodeChunk]:
        """Split a source file's content into line-numbered CodeChunks.

        Args:
            repo_id: Repository identifier (e.g. 'owner/repo').
            file_path: Relative path of the file in the repository.
            content: Raw text content of the file.

        Returns:
            List of CodeChunk objects with 1-indexed line numbers.
        """
        if not content.strip():
            return []

        lines = content.splitlines()
        total_lines = len(lines)
        if total_lines == 0:
            return []

        language = detect_language(file_path)
        chunks: list[CodeChunk] = []
        chunk_idx = 0

        # If file is smaller than or equal to one chunk size, return single chunk
        if total_lines <= self.chunk_size_lines:
            chunk_content = "\n".join(lines)
            if chunk_content.strip():
                chunks.append(
                    CodeChunk(
                        repo_id=repo_id,
                        file_path=file_path,
                        start_line=1,
                        end_line=total_lines,
                        content=chunk_content,
                        language=language,
                        metadata={
                            "chunk_index": 0,
                            "total_chunks": 1,
                            "total_lines": total_lines,
                        },
                    )
                )
            return chunks

        # Sliding window across lines
        start_idx = 0
        while start_idx < total_lines:
            end_idx = min(start_idx + self.chunk_size_lines, total_lines)
            chunk_lines = lines[start_idx:end_idx]
            chunk_content = "\n".join(chunk_lines)

            # Only append if chunk contains non-whitespace code
            if chunk_content.strip():
                # 1-indexed line numbers
                start_line = start_idx + 1
                end_line = end_idx

                chunks.append(
                    CodeChunk(
                        repo_id=repo_id,
                        file_path=file_path,
                        start_line=start_line,
                        end_line=end_line,
                        content=chunk_content,
                        language=language,
                        metadata={
                            "chunk_index": chunk_idx,
                            "total_lines": total_lines,
                        },
                    )
                )
                chunk_idx += 1

            if end_idx >= total_lines:
                break

            start_idx += self.step_size

        # Update total_chunks in metadata
        total_chunks = len(chunks)
        for c in chunks:
            c.metadata["total_chunks"] = total_chunks

        return chunks

    def chunk_repo_file(self, repo_id: str, repo_file: RepoFile) -> list[CodeChunk]:
        """Convenience method to chunk a RepoFile domain object."""
        return self.chunk_file(
            repo_id=repo_id,
            file_path=repo_file.path,
            content=repo_file.content,
        )

    def chunk_repository(
        self,
        repo_id: str,
        files: list[RepoFile],
    ) -> list[CodeChunk]:
        """Chunk all text files in a repository."""
        all_chunks: list[CodeChunk] = []
        for file in files:
            all_chunks.extend(self.chunk_repo_file(repo_id, file))
        return all_chunks
