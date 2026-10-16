"""Anthropic Claude API client for technical code explanations with streaming support."""

from collections.abc import AsyncGenerator
from typing import Any

import anthropic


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
        self._client = client or anthropic.AsyncAnthropic(api_key=api_key)

    def _prepare_kwargs(
        self,
        prompt: str,
        system_prompt: str | None = None,
        max_tokens: int = 1500,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        """Validate inputs and construct standard API parameters."""
        if not prompt.strip():
            raise ValueError("Prompt cannot be empty")

        kwargs: dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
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
    ) -> str:
        """Call Claude to generate a structured technical answer."""
        kwargs = self._prepare_kwargs(prompt, system_prompt, max_tokens, temperature)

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
    ) -> AsyncGenerator[str, None]:
        """Stream generated text chunks from Claude token by token."""
        kwargs = self._prepare_kwargs(prompt, system_prompt, max_tokens, temperature)

        try:
            async with self._client.messages.stream(**kwargs) as stream:
                async for text in stream.text_stream:
                    yield text
        except anthropic.APIError as err:
            raise LLMError(f"Anthropic API streaming error: {err.message}") from err
        except Exception as err:
            raise LLMError(f"Unexpected error during Claude streaming: {err}") from err
