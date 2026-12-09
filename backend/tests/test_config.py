"""Tests for app.core.config.Settings."""

import os
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from app.api.dependencies import get_embedding_model_singleton
from app.core.config import Settings
from app.embeddings.feature_embedder import LocalFeatureEmbedder

# ── Minimal required env vars for a valid Settings ────────────────
REQUIRED_ENV = {
    "GITHUB_TOKEN": "ghp_test_token_abc123",
    "ANTHROPIC_API_KEY": "sk-ant-test-key-xyz789",
}


class TestSettingsRequired:
    """Settings must reject missing required credentials."""

    def test_missing_github_token_raises(self) -> None:
        env = {k: v for k, v in REQUIRED_ENV.items() if k != "GITHUB_TOKEN"}
        with patch.dict(os.environ, env, clear=True):
            with pytest.raises(ValidationError) as exc_info:
                Settings(_env_file=None)  # type: ignore[call-arg]
            assert "github_token" in str(exc_info.value).lower()

    def test_missing_anthropic_api_key_raises(self) -> None:
        env = {k: v for k, v in REQUIRED_ENV.items() if k != "ANTHROPIC_API_KEY"}
        with patch.dict(os.environ, env, clear=True):
            with pytest.raises(ValidationError) as exc_info:
                Settings(_env_file=None)  # type: ignore[call-arg]
            assert "anthropic_api_key" in str(exc_info.value).lower()


class TestSettingsDefaults:
    """Optional fields must have correct defaults."""

    def test_defaults_are_applied(self) -> None:
        with patch.dict(os.environ, REQUIRED_ENV, clear=True):
            s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.GITHUB_TOKEN == "ghp_test_token_abc123"
        assert s.ANTHROPIC_API_KEY == "sk-ant-test-key-xyz789"
        assert s.CLAUDE_MODEL == "claude-sonnet-5-5"
        assert s.EMBEDDING_MODEL == "all-MiniLM-L6-v2"
        assert s.CHROMA_PATH == "./chroma_data"
        assert s.RETRIEVAL_TOP_K == 6
        assert s.CONTEXT_TOKEN_BUDGET == 4000
        assert s.MAX_REPO_FILES == 500
        assert s.MAX_FILE_BYTES == 200_000
        assert s.MAX_REPO_BYTES == 10_000_000
        assert s.ALLOWED_ORIGINS == ["*"]


class TestSettingsOverrides:
    """Environment variables must override defaults."""

    def test_all_overrides(self) -> None:
        env = {
            **REQUIRED_ENV,
            "CLAUDE_MODEL": "claude-opus-4-20250514",
            "EMBEDDING_MODEL": "custom-embed-model",
            "CHROMA_PATH": "/data/chroma",
            "RETRIEVAL_TOP_K": "8",
            "CONTEXT_TOKEN_BUDGET": "6000",
            "MAX_REPO_FILES": "100",
            "MAX_FILE_BYTES": "50000",
            "ALLOWED_ORIGINS": '["http://localhost:3000"]',
        }
        with patch.dict(os.environ, env, clear=True):
            s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.CLAUDE_MODEL == "claude-opus-4-20250514"
        assert s.EMBEDDING_MODEL == "custom-embed-model"
        assert s.CHROMA_PATH == "/data/chroma"
        assert s.RETRIEVAL_TOP_K == 8
        assert s.CONTEXT_TOKEN_BUDGET == 6000
        assert s.MAX_REPO_FILES == 100
        assert s.MAX_FILE_BYTES == 50000
        assert s.ALLOWED_ORIGINS == ["http://localhost:3000"]

    def test_comma_separated_allowed_origins(self) -> None:
        env = {
            **REQUIRED_ENV,
            "ALLOWED_ORIGINS": "https://app.vercel.app, https://custom.example.com/",
        }
        with patch.dict(os.environ, env, clear=True):
            s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.ALLOWED_ORIGINS == [
            "https://app.vercel.app",
            "https://custom.example.com/",
        ]

    def test_low_memory_local_feature_embedder_selection(self) -> None:
        embedder = get_embedding_model_singleton("local-feature")
        assert isinstance(embedder, LocalFeatureEmbedder)
        assert embedder.dimension == 256


class TestSettingsValidation:
    """Numeric constraints must be enforced."""

    def test_max_repo_files_must_be_positive(self) -> None:
        env = {**REQUIRED_ENV, "MAX_REPO_FILES": "0"}
        with patch.dict(os.environ, env, clear=True):
            with pytest.raises(ValidationError) as exc_info:
                Settings(_env_file=None)  # type: ignore[call-arg]
            assert "max_repo_files" in str(exc_info.value).lower()

    def test_max_file_bytes_must_be_positive(self) -> None:
        env = {**REQUIRED_ENV, "MAX_FILE_BYTES": "0"}
        with patch.dict(os.environ, env, clear=True):
            with pytest.raises(ValidationError) as exc_info:
                Settings(_env_file=None)  # type: ignore[call-arg]
            assert "max_file_bytes" in str(exc_info.value).lower()
