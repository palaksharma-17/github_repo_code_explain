"""Shared pytest fixtures and test environment configuration."""

import os
from collections.abc import Generator

import pytest

# Ensure required environment variables exist during testing if not already set
os.environ.setdefault("GITHUB_TOKEN", "ghp_mock_default_token_for_tests")
os.environ.setdefault("ANTHROPIC_API_KEY", "sk-ant-mock-default-key-for-tests")


@pytest.fixture(autouse=True)
def ensure_test_env() -> Generator[None, None, None]:
    """Ensure baseline environment variables are present for all test cases."""
    prev_gh = os.environ.get("GITHUB_TOKEN")
    prev_ant = os.environ.get("ANTHROPIC_API_KEY")

    if not prev_gh:
        os.environ["GITHUB_TOKEN"] = "ghp_mock_default_token_for_tests"
    if not prev_ant:
        os.environ["ANTHROPIC_API_KEY"] = "sk-ant-mock-default-key-for-tests"

    yield
