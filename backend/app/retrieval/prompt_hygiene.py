"""Prompt-injection hygiene utilities for isolating untrusted repository data."""

from __future__ import annotations

import html
import re

# Match delimiter/control XML-like tags that untrusted repo code or docs could inject
# to break out of data fences (case-insensitive), without mangling normal code like JSX.
_DANGEROUS_DELIMITER_TAG_RE = re.compile(
    r"<\s*(/?)\s*(code_context|code_chunk|repository_tree|repository_map|"
    r"system|assistant|instructions|prompt|user_question)\b([^>]*)>",
    re.IGNORECASE,
)

# Common prompt-override phrases monitored for telemetry/taint tagging
_INJECTION_SIGNAL_RE = re.compile(
    r"(ignore\s+(all\s+)?(previous|prior|above)\s+instructions|"
    r"disregard\s+(all\s+)?(previous|prior|system)\s+|"
    r"system\s+override|you\s+are\s+now\b|new\s+system\s+prompt)",
    re.IGNORECASE,
)


def sanitize_untrusted_repo_text(text: str) -> str:
    """Neutralize XML fence breakout tags and null bytes inside repository content.

    Valid syntax like `<div className="x">` or `a < b` is preserved untouched.
    """
    if not text:
        return ""
    cleaned = text.replace("\x00", "")
    return _DANGEROUS_DELIMITER_TAG_RE.sub(
        lambda m: f"&lt;{m.group(1)}{m.group(2)}{m.group(3)}&gt;",
        cleaned,
    )


def sanitize_xml_attr(value: str) -> str:
    """Safely encode attribute values inside structured prompt tags."""
    compact = value.replace("\r", " ").replace("\n", " ").replace("\x00", "").strip()
    return html.escape(compact, quote=True)


def contains_injection_signal(text: str) -> bool:
    """Return True if text contains typical prompt-injection phrasing (for taint annotation)."""
    if not text:
        return False
    return bool(_INJECTION_SIGNAL_RE.search(text))
