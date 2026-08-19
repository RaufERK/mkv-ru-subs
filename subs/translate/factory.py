from __future__ import annotations

from .base import TranslationError, TranslationProvider
from .openai_provider import OpenAIProvider


def create_provider(name: str, *, api_key: str, base_url: str, model: str) -> TranslationProvider:
    normalized = name.strip().lower()
    if normalized == "openai":
        return OpenAIProvider(api_key=api_key, base_url=base_url, model=model)
    raise TranslationError(
        f"Unknown TRANSLATION_PROVIDER={name!r}. This tool currently supports only 'openai'."
    )
