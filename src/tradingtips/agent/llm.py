"""Thin wrappers over the Anthropic and OpenAI chat APIs."""

from __future__ import annotations

from typing import Protocol

from tradingtips.config import Settings


class LLMError(RuntimeError):
    """Raised when the configured LLM cannot be used."""


class LLMClient(Protocol):
    def complete(self, system: str, user: str) -> str:
        """Return the model's text reply."""


class AnthropicClient:
    def __init__(self, api_key: str, model: str, max_tokens: int = 3000) -> None:
        try:
            import anthropic
        except ImportError as exc:
            raise LLMError(
                "Install the Anthropic SDK: pip install 'tradingtips[anthropic]'"
            ) from exc
        self._client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens

    def complete(self, system: str, user: str) -> str:
        response = self._client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(block.text for block in response.content if block.type == "text").strip()


class OpenAIClient:
    def __init__(self, api_key: str, model: str) -> None:
        try:
            import openai
        except ImportError as exc:
            raise LLMError("Install the OpenAI SDK: pip install 'tradingtips[openai]'") from exc
        self._client = openai.OpenAI(api_key=api_key)
        self.model = model

    def complete(self, system: str, user: str) -> str:
        response = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        return (response.choices[0].message.content or "").strip()


def get_llm_client(settings: Settings) -> LLMClient | None:
    """Build the configured client, or ``None`` when the provider is ``none``."""
    provider = settings.llm_provider
    if provider in ("", "none", "offline"):
        return None
    if provider == "anthropic":
        if not settings.anthropic_api_key:
            raise LLMError("LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set")
        return AnthropicClient(settings.anthropic_api_key, settings.anthropic_model)
    if provider == "openai":
        if not settings.openai_api_key:
            raise LLMError("LLM_PROVIDER=openai but OPENAI_API_KEY is not set")
        return OpenAIClient(settings.openai_api_key, settings.openai_model)
    raise LLMError(f"Unknown LLM_PROVIDER {provider!r}; use anthropic, openai or none")
