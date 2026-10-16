"""Tests for source code chunker, line tracking, and language detection."""

import pytest

from app.chunking.code_chunker import CodeChunker, detect_language
from app.core.domain import RepoFile


class TestCodeChunkerInit:
    """Validation of CodeChunker initialization arguments."""

    def test_invalid_chunk_size_raises(self) -> None:
        with pytest.raises(ValueError, match="chunk_size_lines must be positive"):
            CodeChunker(chunk_size_lines=0, chunk_overlap_lines=0)

    def test_negative_overlap_raises(self) -> None:
        with pytest.raises(ValueError, match="chunk_overlap_lines cannot be negative"):
            CodeChunker(chunk_size_lines=50, chunk_overlap_lines=-5)

    def test_overlap_greater_or_equal_to_chunk_size_raises(self) -> None:
        with pytest.raises(ValueError, match="must be strictly less"):
            CodeChunker(chunk_size_lines=50, chunk_overlap_lines=50)


class TestLanguageDetection:
    """File extension to language mapping tests."""

    @pytest.mark.parametrize(
        ("path", "expected_lang"),
        [
            ("app/main.py", "python"),
            ("src/index.ts", "typescript"),
            ("components/App.tsx", "typescript"),
            ("web/script.js", "javascript"),
            ("main.go", "go"),
            ("src/lib.rs", "rust"),
            ("MyClass.java", "java"),
            ("config.yaml", "yaml"),
            ("schema.sql", "sql"),
            ("deploy.sh", "shell"),
            ("unknown_file.xyz", "text"),
            ("Dockerfile", "text"),
        ],
    )
    def test_detect_language(self, path: str, expected_lang: str) -> None:
        assert detect_language(path) == expected_lang


class TestChunkingLogic:
    """Line-accurate chunking and boundary tests."""

    def test_empty_content_returns_empty_list(self) -> None:
        chunker = CodeChunker(chunk_size_lines=20, chunk_overlap_lines=5)
        chunks = chunker.chunk_file("owner/repo", "empty.py", "")
        assert chunks == []

    def test_whitespace_only_returns_empty_list(self) -> None:
        chunker = CodeChunker(chunk_size_lines=20, chunk_overlap_lines=5)
        chunks = chunker.chunk_file("owner/repo", "blank.py", "   \n\n   \n")
        assert chunks == []

    def test_small_file_single_chunk(self) -> None:
        content = "line 1\nline 2\nline 3\nline 4\nline 5"
        chunker = CodeChunker(chunk_size_lines=10, chunk_overlap_lines=2)
        chunks = chunker.chunk_file("owner/repo", "small.py", content)

        assert len(chunks) == 1
        c = chunks[0]
        assert c.start_line == 1
        assert c.end_line == 5
        assert c.content == content
        assert c.citation_label == "small.py#L1-L5"
        assert c.metadata["total_chunks"] == 1

    def test_multi_chunk_exact_lines_and_overlap(self) -> None:
        # Create a file with 100 lines: "line 1", "line 2", ... "line 100"
        lines = [f"line {i}" for i in range(1, 101)]
        content = "\n".join(lines)

        chunker = CodeChunker(chunk_size_lines=30, chunk_overlap_lines=10)
        chunks = chunker.chunk_file("owner/repo", "large.py", content)

        # Step size = 30 - 10 = 20
        # Chunk 0: lines 1-30
        # Chunk 1: lines 21-50
        # Chunk 2: lines 41-70
        # Chunk 3: lines 61-90
        # Chunk 4: lines 81-100
        assert len(chunks) == 5

        assert chunks[0].start_line == 1
        assert chunks[0].end_line == 30
        assert chunks[0].citation_label == "large.py#L1-L30"

        assert chunks[1].start_line == 21
        assert chunks[1].end_line == 50
        assert chunks[1].citation_label == "large.py#L21-L50"

        assert chunks[2].start_line == 41
        assert chunks[2].end_line == 70

        assert chunks[3].start_line == 61
        assert chunks[3].end_line == 90

        assert chunks[4].start_line == 81
        assert chunks[4].end_line == 100
        assert chunks[4].citation_label == "large.py#L81-L100"

        # Verify chunk 0 lines match
        expected_chunk_0 = "\n".join(lines[0:30])
        assert chunks[0].content == expected_chunk_0

        # Verify chunk 4 lines match
        expected_chunk_4 = "\n".join(lines[80:100])
        assert chunks[4].content == expected_chunk_4

    def test_chunk_repository_aggregates_multiple_files(self) -> None:
        files = [
            RepoFile("a.py", "x = 1\ny = 2", 10, "sha1"),
            RepoFile("b.py", "z = 3", 5, "sha2"),
        ]
        chunker = CodeChunker(chunk_size_lines=50, chunk_overlap_lines=10)
        chunks = chunker.chunk_repository("owner/repo", files)

        assert len(chunks) == 2
        assert chunks[0].file_path == "a.py"
        assert chunks[0].start_line == 1
        assert chunks[0].end_line == 2
        assert chunks[1].file_path == "b.py"
        assert chunks[1].start_line == 1
        assert chunks[1].end_line == 1
