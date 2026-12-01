"""Core data models shared across PromptBench."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class TestCase(BaseModel):
    """A single evaluation example loaded from a JSONL dataset."""

    __test__ = False  # stop pytest from trying to collect this class

    id: str
    input: str
    expected: Any | None = None
    context: str | None = None
    tags: list[str] = Field(default_factory=list)
    attack: bool = False
    canary: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class LLMResponse(BaseModel):
    """Normalised response returned by every provider."""

    text: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    error: str | None = None
    raw: dict[str, Any] | None = None


class Variant(BaseModel):
    """One point in the experiment grid: prompt x model x sampling params."""

    prompt: str
    provider: str
    model: str
    model_label: str
    temperature: float
    top_p: float
    top_k: int | None = None

    @property
    def key(self) -> str:
        key = (
            f"{self.prompt} | {self.model_label} | "
            f"T={self.temperature:g} | top_p={self.top_p:g}"
        )
        # top_k is only part of the key when set, so runs saved before it existed still match
        return key if self.top_k is None else f"{key} | top_k={self.top_k}"


class RunRecord(BaseModel):
    """Everything recorded for a single LLM call and its evaluation."""

    experiment: str
    variant: str
    prompt: str
    provider: str
    model: str
    model_label: str
    temperature: float
    top_p: float
    top_k: int | None = None
    seed: int | None = None
    case_id: str
    repeat: int
    tags: list[str] = Field(default_factory=list)
    attack: bool = False
    input: str
    output: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    error: str | None = None
    scores: dict[str, float | None] = Field(default_factory=dict)
    details: dict[str, str] = Field(default_factory=dict)
    composite: float | None = None
