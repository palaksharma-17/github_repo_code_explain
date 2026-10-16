"""Scanning and redaction of secrets and credentials from indexed code content."""

import re
from re import Pattern

SECRET_PATTERNS: list[tuple[str, Pattern[str]]] = [
    # AWS Access Key ID
    ("AWS_KEY", re.compile(r"\b(AKIA[0-9A-Z]{16})\b")),
    # GitHub Tokens
    ("GITHUB_PAT", re.compile(r"\b(gh[pous]_[A-Za-z0-9_]{36,255})\b")),
    ("GITHUB_FINE_GRAINED", re.compile(r"\b(github_pat_[A-Za-z0-9_]{80,100})\b")),
    # Anthropic API Key
    ("ANTHROPIC_KEY", re.compile(r"\b(sk-ant-[A-Za-z0-9_-]{20,})\b")),
    # OpenAI API Key
    ("OPENAI_KEY", re.compile(r"\b(sk-[A-Za-z0-9]{20,})\b")),
    # RSA / EC / DSA / OpenSSH Private Keys
    (
        "PRIVATE_KEY",
        re.compile(
            r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"
            r"[\s\S]*?"
            r"-----END (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----",
            re.MULTILINE,
        ),
    ),
    # Generic high-entropy secret assignments
    (
        "GENERIC_SECRET",
        re.compile(
            r"""(?i)(?:api_key|secret_key|auth_token|client_secret)\s*[:=]\s*['"]([A-Za-z0-9_\-]{20,})['"]"""
        ),
    ),
]


def redact_secrets(content: str) -> tuple[str, int]:
    """Scan code content and redact detected credentials or API keys.

    Args:
        content: Raw source code string.

    Returns:
        Tuple of (sanitized_content, total_secrets_redacted).
    """
    sanitized = content
    redactions_count = 0

    for name, pattern in SECRET_PATTERNS:
        matches = list(pattern.finditer(sanitized))
        if matches:
            redactions_count += len(matches)
            # Replace detected token with redacted placeholder
            sanitized = pattern.sub(f"[REDACTED_{name}]", sanitized)

    return sanitized, redactions_count
