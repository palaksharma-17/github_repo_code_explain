"""Anthropic Claude API client for technical code explanations with streaming support."""

from collections.abc import AsyncGenerator
from typing import Any

import anthropic

from app.core.config import is_placeholder_secret


class LLMError(Exception):
    """Base exception for LLM generation failures."""


class ClaudeLLMService:
    """Anthropic Claude API wrapper supporting standard and streaming generation."""

    def __init__(
        self,
        api_key: str,
        model: str = "claude-3-7-sonnet-20250219",
        client: anthropic.AsyncAnthropic | None = None,
    ) -> None:
        if not api_key.strip():
            raise ValueError("Anthropic API key cannot be empty")
        if not model.strip():
            raise ValueError("Claude model name cannot be empty")

        self.model = model
        self._has_real_key = client is not None or not is_placeholder_secret(api_key)
        self._client: Any = client or anthropic.AsyncAnthropic(api_key=api_key)

    def _ensure_configured(self) -> None:
        """Fail fast with a helpful error if ANTHROPIC_API_KEY is still a template placeholder."""
        if not self._has_real_key:
            raise LLMError(
                "Anthropic API key is not configured. Set a valid ANTHROPIC_API_KEY "
                "in backend/.env and restart the backend."
            )

    def _sanitize_history(self, history: list[dict[str, str]] | None) -> list[dict[str, str]]:
        """Normalize prior chat turns into Anthropic-compatible alternating messages."""
        if not history:
            return []
        cleaned: list[dict[str, str]] = []
        for item in history[-12:]:
            role = item.get("role", "").strip().lower()
            content = item.get("content", "").strip()
            if role not in ("user", "assistant") or not content:
                continue
            # Ensure messages start with a user turn and alternate roles
            if not cleaned and role != "user":
                continue
            if cleaned and cleaned[-1]["role"] == role:
                cleaned[-1]["content"] = f"{cleaned[-1]['content']}\n\n{content}"
            else:
                cleaned.append({"role": role, "content": content})
        # Anthropic messages must alternate and end with the new user prompt, so drop trailing user
        if cleaned and cleaned[-1]["role"] == "user":
            cleaned.pop()
        return cleaned

    def _prepare_kwargs(
        self,
        prompt: str,
        system_prompt: str | None = None,
        max_tokens: int = 1500,
        temperature: float = 0.2,
        history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """Validate inputs and construct standard API parameters."""
        if not prompt.strip():
            raise ValueError("Prompt cannot be empty")

        messages = self._sanitize_history(history)
        messages.append({"role": "user", "content": prompt})

        kwargs: dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": messages,
        }
        if system_prompt:
            kwargs["system"] = system_prompt
        return kwargs

    async def generate_answer(
        self,
        prompt: str,
        system_prompt: str | None = None,
        max_tokens: int = 1500,
        temperature: float = 0.2,
        history: list[dict[str, str]] | None = None,
    ) -> str:
        """Call Claude to generate a structured technical answer."""
        kwargs = self._prepare_kwargs(
            prompt, system_prompt, max_tokens, temperature, history=history
        )
        self._ensure_configured()

        try:
            response = await self._client.messages.create(**kwargs)
            text_parts: list[str] = []
            for block in response.content:
                if hasattr(block, "text"):
                    text_parts.append(block.text)
            return "".join(text_parts).strip()
        except anthropic.APIError as err:
            raise LLMError(f"Anthropic API error: {err.message}") from err
        except Exception as err:
            raise LLMError(f"Unexpected error during Claude generation: {err}") from err

    async def stream_answer(
        self,
        prompt: str,
        system_prompt: str | None = None,
        max_tokens: int = 1500,
        temperature: float = 0.2,
        history: list[dict[str, str]] | None = None,
    ) -> AsyncGenerator[str, None]:
        """Stream generated text chunks from Claude token by token."""
        kwargs = self._prepare_kwargs(
            prompt, system_prompt, max_tokens, temperature, history=history
        )
        self._ensure_configured()

        try:
            async with self._client.messages.stream(**kwargs) as stream:
                async for text in stream.text_stream:
                    yield text
        except anthropic.APIError as err:
            raise LLMError(f"Anthropic API streaming error: {err.message}") from err
        except Exception as err:
            raise LLMError(f"Unexpected error during Claude streaming: {err}") from err
