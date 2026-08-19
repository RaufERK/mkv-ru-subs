from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class TranslationError(RuntimeError):
    pass


class TranslationProvider(ABC):
    @abstractmethod
    def translate_batch(
        self,
        items: list[dict[str, Any]],
        *,
        previous: list[dict[str, Any]],
        system_prompt: str,
    ) -> list[dict[str, Any]]:
        """Translate a batch of {id, text} cues. Return the same IDs with Russian text."""
