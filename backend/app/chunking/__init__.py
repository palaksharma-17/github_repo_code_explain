"""Chunking package for splitting source code with line tracking."""

from app.chunking.code_chunker import CodeChunker, detect_language

__all__ = ["CodeChunker", "detect_language"]
