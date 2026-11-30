"""Provider registry."""

from __future__ import annotations

from .base import Provider
from .mock_provider import MockProvider


def get_provider(provider: str, model: str) -> Provider:
    """Create a provider instance. Real providers are imported lazily."""
    if provider == "mock":
        return MockProvider(model)
    if provider == "openai":
        from .openai_provider import OpenAIProvider

        return OpenAIProvider(model)
    if provider == "gemini":
        from .gemini_provider import GeminiProvider

        return GeminiProvider(model)
    raise ValueError(f"unknown provider '{provider}'")


__all__ = ["Provider", "MockProvider", "get_provider"]
