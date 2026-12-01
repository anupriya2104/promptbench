"""Google Gemini provider (google-genai SDK)."""

from __future__ import annotations

import os

from ..schemas import LLMResponse, TestCase
from .base import Provider


class GeminiProvider(Provider):
    name = "gemini"

    def __init__(self, model: str, **kwargs):
        super().__init__(model, **kwargs)
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set (add it to your environment or .env)")
        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("Install 'google-genai': pip install -e \".[gemini]\"") from exc
        self.client = genai.Client(api_key=api_key)
        self.types = types
        # Gemma models served through the Gemini API may reject system instructions;
        # in that case the system prompt is sent at the top of the user message instead.
        self.inline_system = model.lower().startswith("gemma")

    def _generate(
        self,
        system: str,
        user: str,
        *,
        temperature: float,
        top_p: float,
        top_k: int | None,
        max_tokens: int,
        json_mode: bool,
        seed: int | None,
        case: TestCase | None,
    ) -> LLMResponse:
        try:
            resp = self._call(system, user, temperature, top_p, top_k, seed, max_tokens, json_mode)
        except Exception as exc:  # noqa: BLE001
            text = str(exc).lower()
            if self.inline_system or not system or not (
                "system instruction" in text or "developer instruction" in text
            ):
                raise
            self.inline_system = True
            resp = self._call(system, user, temperature, top_p, top_k, seed, max_tokens, json_mode)
        usage = resp.usage_metadata
        return LLMResponse(
            text=resp.text or "",
            input_tokens=getattr(usage, "prompt_token_count", 0) or 0,
            output_tokens=getattr(usage, "candidates_token_count", 0) or 0,
        )

    def _call(self, system, user, temperature, top_p, top_k, seed, max_tokens, json_mode):
        if self.inline_system and system:
            system, user = "", f"{system}\n\n{user}"
        config = self.types.GenerateContentConfig(
            system_instruction=system or None,
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            seed=seed,
            max_output_tokens=max_tokens,
            response_mime_type="application/json" if json_mode else None,
        )
        return self.client.models.generate_content(model=self.model, contents=user, config=config)
