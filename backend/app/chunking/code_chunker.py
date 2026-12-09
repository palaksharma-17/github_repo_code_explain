"""AST/heading-aware source code chunker with overlapping line-window fallback."""

import os

from app.chunking.ast_chunker import (
    LogicalSpan,
    extract_code_logical_spans,
    extract_doc_or_config_spans,
)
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
    """Splits code by logical AST units, docs/configs by headings/sections, or line windows."""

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

    def _window_split_range(
        self,
        lines: list[str],
        start_line: int,
        end_line: int,
        chunk_type: str,
        label: str | None = None,
    ) -> list[LogicalSpan]:
        """Subdivide a line range [start_line, end_line] using overlapping windows."""
        span_len = end_line - start_line + 1
        if span_len <= self.chunk_size_lines:
            return [LogicalSpan(start_line, end_line, chunk_type, label)]

        sub_spans: list[LogicalSpan] = []
        cursor = start_line
        while cursor <= end_line:
            sub_end = min(cursor + self.chunk_size_lines - 1, end_line)
            if "\n".join(lines[cursor - 1 : sub_end]).strip():
                sub_spans.append(LogicalSpan(cursor, sub_end, chunk_type, label))
            if sub_end >= end_line:
                break
            cursor += self.step_size
        return sub_spans

    def chunk_file(
        self,
        repo_id: str,
        file_path: str,
        content: str,
        commit_sha: str | None = None,
    ) -> list[CodeChunk]:
        """Split a source, doc, or config file into metadata-rich CodeChunks."""
        if not content.strip():
            return []

        lines = content.splitlines()
        total_lines = len(lines)
        if total_lines == 0:
            return []

        language = detect_language(file_path)

        # 1. Try doc/README/config heading or section chunking
        raw_spans = extract_doc_or_config_spans(file_path, content)
        # 2. Try tree-sitter logical unit chunking for source code
        if raw_spans is None:
            raw_spans = extract_code_logical_spans(
                file_path=file_path,
                content=content,
                max_lines=self.chunk_size_lines,
            )

        # 3. Subdivide oversized sections/functions or fall back to overlapping line windows
        final_spans: list[LogicalSpan] = []
        if raw_spans:
            for span in raw_spans:
                final_spans.extend(
                    self._window_split_range(
                        lines=lines,
                        start_line=span.start_line,
                        end_line=span.end_line,
                        chunk_type=span.chunk_type,
                        label=span.label,
                    )
                )
        else:
            final_spans = self._window_split_range(
                lines=lines,
                start_line=1,
                end_line=total_lines,
                chunk_type="code_window",
            )

        chunks: list[CodeChunk] = []
        for idx, span in enumerate(final_spans):
            chunk_content = "\n".join(lines[span.start_line - 1 : span.end_line])
            if not chunk_content.strip():
                continue
            meta: dict[str, object] = {
                "chunk_index": idx,
                "total_lines": total_lines,
                "chunk_type": span.chunk_type,
            }
            if span.label:
                meta["symbol"] = span.label
            chunks.append(
                CodeChunk(
                    repo_id=repo_id,
                    file_path=file_path,
                    start_line=span.start_line,
                    end_line=span.end_line,
                    content=chunk_content,
                    language=language,
                    metadata=meta,
                    commit_sha=commit_sha,
                    chunk_type=span.chunk_type,
                )
            )

        total_chunks = len(chunks)
        for c in chunks:
            c.metadata["total_chunks"] = total_chunks

        return chunks

    def chunk_repo_file(
        self,
        repo_id: str,
        repo_file: RepoFile,
        commit_sha: str | None = None,
    ) -> list[CodeChunk]:
        """Convenience method to chunk a RepoFile domain object."""
        return self.chunk_file(
            repo_id=repo_id,
            file_path=repo_file.path,
            content=repo_file.content,
            commit_sha=commit_sha,
        )

    def chunk_repository(
        self,
        repo_id: str,
        files: list[RepoFile],
        commit_sha: str | None = None,
    ) -> list[CodeChunk]:
        """Chunk all text files in a repository."""
        all_chunks: list[CodeChunk] = []
        for file in files:
            all_chunks.extend(self.chunk_repo_file(repo_id, file, commit_sha=commit_sha))
        return all_chunks
