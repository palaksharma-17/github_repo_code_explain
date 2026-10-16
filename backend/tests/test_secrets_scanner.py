"""Tests for secrets scanning and credential redaction."""

from app.ingestion.secrets_scanner import redact_secrets


def test_redact_aws_key() -> None:
    content = "aws_key = 'AKIA1234567890ABCDEF'\nregion = 'us-east-1'"
    sanitized, count = redact_secrets(content)
    assert count == 1
    assert "AKIA1234567890ABCDEF" not in sanitized
    assert "[REDACTED_AWS_KEY]" in sanitized


def test_redact_github_pat() -> None:
    content = "token = 'ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890'\n"
    sanitized, count = redact_secrets(content)
    assert count == 1
    assert "ghp_" not in sanitized
    assert "[REDACTED_GITHUB_PAT]" in sanitized


def test_redact_anthropic_api_key() -> None:
    content = "client = Anthropic(api_key='sk-ant-api03-abcdefghijklmnopqrstuvwxyz123456789')\n"
    sanitized, count = redact_secrets(content)
    assert count == 1
    assert "sk-ant-" not in sanitized
    assert "[REDACTED_ANTHROPIC_KEY]" in sanitized


def test_redact_private_key() -> None:
    content = (
        "-----BEGIN RSA PRIVATE KEY-----\n"
        "MIIEowIBAAKCAQEA0Y1+5abcdef...\n"
        "-----END RSA PRIVATE KEY-----\n"
    )
    sanitized, count = redact_secrets(content)
    assert count == 1
    assert "MIIEowIBAAKCAQEA0Y1+5abcdef" not in sanitized
    assert "[REDACTED_PRIVATE_KEY]" in sanitized


def test_clean_code_remains_unchanged() -> None:
    clean = "def add(a: int, b: int) -> int:\n    return a + b\n"
    sanitized, count = redact_secrets(clean)
    assert count == 0
    assert sanitized == clean
