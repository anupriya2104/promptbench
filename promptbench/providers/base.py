"""Provider interface with timing and retry handling."""

from __future__ import annotations

import re
import threading
import time
from abc import ABC, abstractmethod

from ..schemas import LLMResponse, TestCase


class RateLimiter:
    """Thread-safe limiter that spaces requests evenly to stay under N requests/minute."""

    def __init__(self, requests_per_minute: float):
        self.interval = 60.0 / requests_per_minute
        self._lock = threading.Lock()
        self._next = 0.0

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            start = max(now, self._next)
            self._next = start + self.interval
        if start > now:
            time.sleep(start - now)


_RETRY_DELAY_RE = re.compile(
    r"(?:retry[_ ]?delay['\"]?\s*[:=]\s*['\"]?|retry in |try again in )(\d+(?:\.\d+)?)\s*s",
    re.IGNORECASE,
)


def retry_delay_hint(exc: Exception) -> float | None:
    """Seconds the API asked us to wait (Gemini sends retryDelay, OpenAI 'try again in Xs')."""
    match = _RETRY_DELAY_RE.search(str(exc))
    return float(match.group(1)) + 1.0 if match else None


class Provider(ABC):
    """Base class for LLM providers.

    Subclasses implement :meth:`_generate`; this class adds latency measurement,
    retries with exponential backoff and error capture so a single failed call
    never crashes an experiment.
    """

    name: str = "base"

    def __init__(self, model: str, max_retries: int = 6, backoff_s: float = 2.0,
                 max_backoff_s: float = 65.0):
        self.model = model
        self.max_retries = max_retries
        self.backoff_s = backoff_s
        self.max_backoff_s = max_backoff_s
        self.rate_limiter: RateLimiter | None = None

    @abstractmethod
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
        """Make one call. ``latency_ms`` may be left at 0 to use wall-clock time."""

    def generate(
        self,
        system: str,
        user: str,
        *,
        temperature: float = 0.0,
        top_p: float = 1.0,
        top_k: int | None = None,
        max_tokens: int = 512,
        json_mode: bool = False,
        seed: int | None = None,
        case: TestCase | None = None,
    ) -> LLMResponse:
        last_error = "unknown error"
        for attempt in range(self.max_retries):
            if self.rate_limiter:
                self.rate_limiter.wait()
            start = time.perf_counter()
            try:
                resp = self._generate(
                    system,
                    user,
                    temperature=temperature,
                    top_p=top_p,
                    top_k=top_k,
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
                delay = retry_delay_hint(exc) or self.backoff_s * (2**attempt)
                time.sleep(min(delay, self.max_backoff_s))
        return LLMResponse(error=last_error)

    @staticmethod
    def _is_retryable(exc: Exception) -> bool:
        text = f"{type(exc).__name__} {exc}".lower()
        if "perday" in text or "per day" in text:
            return False  # a daily quota will not reset by waiting a minute
        return any(
            k in text
            for k in ("rate", "429", "timeout", "temporar", "unavailable", "503", "500", "connection")
        )
