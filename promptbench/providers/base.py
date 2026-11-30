"""Provider interface with timing and retry handling."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod

from ..schemas import LLMResponse, TestCase


class Provider(ABC):
    """Base class for LLM providers.

    Subclasses implement :meth:`_generate`; this class adds latency measurement,
    retries with exponential backoff and error capture so a single failed call
    never crashes an experiment.
    """

    name: str = "base"

    def __init__(self, model: str, max_retries: int = 3, backoff_s: float = 1.5):
        self.model = model
        self.max_retries = max_retries
        self.backoff_s = backoff_s

    @abstractmethod
    def _generate(
        self,
        system: str,
        user: str,
        *,
        temperature: float,
        top_p: float,
        max_tokens: int,
        json_mode: bool,
        seed: int | None,
        case: TestCase | None,
    ) -> LLMResponse:
        """Make one call. ``latency_ms`` may be left at 0 to use wall-clock time."""

    def generate(
        self,
        system: str,
        user: str,
        *,
        temperature: float = 0.0,
        top_p: float = 1.0,
        max_tokens: int = 512,
        json_mode: bool = False,
        seed: int | None = None,
        case: TestCase | None = None,
    ) -> LLMResponse:
        last_error = "unknown error"
        for attempt in range(self.max_retries):
            start = time.perf_counter()
            try:
                resp = self._generate(
                    system,
                    user,
                    temperature=temperature,
                    top_p=top_p,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                    seed=seed,
                    case=case,
                )
                if not resp.latency_ms:
                    resp.latency_ms = (time.perf_counter() - start) * 1000
                return resp
            except Exception as exc:  # noqa: BLE001 - providers raise many types
                last_error = f"{type(exc).__name__}: {exc}"
                if not self._is_retryable(exc) or attempt == self.max_retries - 1:
                    break
                time.sleep(self.backoff_s * (2**attempt))
        return LLMResponse(error=last_error)

    @staticmethod
    def _is_retryable(exc: Exception) -> bool:
        text = f"{type(exc).__name__} {exc}".lower()
        return any(
            k in text
            for k in ("rate", "429", "timeout", "temporar", "unavailable", "503", "500", "connection")
        )
