"""OpenAI Chat Completions provider."""

from __future__ import annotations

import os

from ..schemas import LLMResponse, TestCase
from .base import Provider


class OpenAIProvider(Provider):
    name = "openai"

    def __init__(self, model: str, **kwargs):
        super().__init__(model, **kwargs)
        if not os.getenv("OPENAI_API_KEY"):
            raise RuntimeError("OPENAI_API_KEY is not set (add it to your environment or .env)")
        try:
            from openai import OpenAI
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("Install the 'openai' package: pip install -e \".[openai]\"") from exc
        self.client = OpenAI()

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
        if top_k is not None:
            raise ValueError("the OpenAI Chat Completions API has no top_k parameter")
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": user})

        kwargs = dict(
            model=self.model,
            messages=messages,
            temperature=temperature,
            top_p=top_p,
            max_completion_tokens=max_tokens,
        )
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if seed is not None:
            kwargs["seed"] = seed

        resp = self.client.chat.completions.create(**kwargs)
        usage = resp.usage
        return LLMResponse(
            text=resp.choices[0].message.content or "",
            input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            output_tokens=getattr(usage, "completion_tokens", 0) or 0,
        )
