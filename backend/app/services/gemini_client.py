from __future__ import annotations

import json
import time
from typing import TypeVar

from pydantic import BaseModel

from app.config import settings

T = TypeVar("T", bound=BaseModel)


class GeminiNotConfiguredError(RuntimeError):
    pass


class GeminiService:
    """Thin wrapper over official google-genai SDK with structured JSON output."""

    def __init__(self, api_key: str | None = None):
        self._api_key = (api_key if api_key is not None else settings.GEMINI_API_KEY).strip()

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)

    def _client(self):
        if not self._api_key:
            raise GeminiNotConfiguredError(
                "GEMINI_API_KEY is not set. Add it to .env.local in the project root and restart the backend."
            )
        from google import genai

        return genai.Client(api_key=self._api_key)

    def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        model: str | None = None,
        system_instruction: str = "",
        temperature: float = 0.2,
    ) -> T:
        from google.genai import types

        client = self._client()
        chosen_model = model or settings.GEMINI_MODEL_FAST
        config = types.GenerateContentConfig(
            system_instruction=system_instruction or None,
            temperature=temperature,
            response_mime_type="application/json",
            response_schema=schema,
        )

        last_err: Exception | None = None
        for attempt in range(3):
            try:
                resp = client.models.generate_content(
                    model=chosen_model,
                    contents=prompt,
                    config=config,
                )
                text = (resp.text or "").strip()
                if not text:
                    raise RuntimeError("Empty response from Gemini")
                return schema.model_validate(json.loads(text))
            except Exception as exc:
                last_err = exc
                err_str = str(exc).lower()
                if "429" in err_str or "quota" in err_str or "temporarily" in err_str or "503" in err_str:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise
        raise RuntimeError(f"Gemini request failed after retries: {last_err}")

    def ping(self, model: str | None = None) -> dict:
        if not self.is_configured:
            return {"ok": False, "error": "GEMINI_API_KEY missing in .env.local"}
        try:
            client = self._client()
            chosen = model or settings.GEMINI_MODEL_FAST
            resp = client.models.generate_content(model=chosen, contents="Reply with OK.")
            return {"ok": True, "model": chosen, "reply": (resp.text or "").strip()[:80]}
        except Exception as exc:
            return {"ok": False, "model": model or settings.GEMINI_MODEL_FAST, "error": str(exc)}
