from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from .base import TranslationError, TranslationProvider


class TranslatedCue(BaseModel):
    id: int
    text: str = Field(min_length=1)


class TranslationBatch(BaseModel):
    translations: list[TranslatedCue]


class OpenAIProvider(TranslationProvider):
    def __init__(self, *, api_key: str, base_url: str, model: str) -> None:
        from openai import OpenAI

        if not api_key:
            raise TranslationError("OPENAI_API_KEY is missing")
        self.model = model
        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url.rstrip("/"),
            timeout=600.0,
            max_retries=2,
        )

    def translate_batch(
        self,
        items: list[dict[str, Any]],
        *,
        previous: list[dict[str, Any]],
        system_prompt: str,
    ) -> list[dict[str, Any]]:
        user_payload = {
            "previous_translated_context": previous,
            "translate": items,
        }
        messages = [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": (
                    "Translate only the items in 'translate'. "
                    "Return JSON with a 'translations' array of {id, text}. "
                    "Return the same id for each item. "
                    "Do not change ids, do not drop items, do not add items.\n\n"
                    + _to_json(user_payload)
                ),
            },
        ]
        try:
            completion = self.client.chat.completions.parse(
                model=self.model,
                messages=messages,
                response_format=TranslationBatch,
            )
            message = completion.choices[0].message
            parsed = message.parsed
            if parsed is None:
                refusal = getattr(message, "refusal", None)
                raise TranslationError(
                    f"OpenAI returned no structured translation: {refusal or message.content}"
                )
            return [{"id": item.id, "text": item.text} for item in parsed.translations]
        except TranslationError:
            raise
        except Exception as exc:
            fallback = self._parse_json_fallback(messages)
            if fallback is not None:
                return fallback
            raise TranslationError(f"OpenAI request failed: {exc}") from exc

    def _parse_json_fallback(self, messages: list[dict[str, str]]) -> list[dict[str, Any]] | None:
        import json
        import re

        try:
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                response_format={"type": "json_object"},
            )
            content = completion.choices[0].message.content or ""
            match = re.search(r"\{[\s\S]*\}", content)
            payload = json.loads(match.group(0) if match else content)
            parsed = TranslationBatch.model_validate(payload)
            return [{"id": item.id, "text": item.text} for item in parsed.translations]
        except Exception:
            return None


def _to_json(payload: dict[str, Any]) -> str:
    import json

    return json.dumps(payload, ensure_ascii=False, indent=2)
