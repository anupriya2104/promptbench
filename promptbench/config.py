"""Experiment configuration (YAML) and dataset loading."""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, PrivateAttr, field_validator, model_validator

from .schemas import TestCase, Variant


class PromptVariant(BaseModel):
    """A named system prompt + user-message template.

    The template can reference ``{input}`` and ``{context}`` from each test case.
    """

    name: str
    system: str = ""
    system_file: str | None = Field(None, description="load the system prompt from this file instead")
    template: str = "{input}"


class ModelSpec(BaseModel):
    provider: Literal["openai", "gemini", "mock"]
    model: str
    label: str | None = None
    rate_limit_rpm: float | None = Field(None, gt=0, description="overrides the experiment-level limit")

    @property
    def display(self) -> str:
        return self.label or f"{self.provider}:{self.model}"


class SamplingGrid(BaseModel):
    temperature: list[float] = Field(default_factory=lambda: [0.0])
    top_p: list[float] = Field(default_factory=lambda: [1.0])
    max_tokens: int = Field(512, gt=0)

    @field_validator("temperature")
    @classmethod
    def _check_temperature(cls, values: list[float]) -> list[float]:
        if not values:
            raise ValueError("temperature grid cannot be empty")
        for v in values:
            if not 0.0 <= v <= 2.0:
                raise ValueError(f"temperature {v} outside [0, 2]")
        return values

    @field_validator("top_p")
    @classmethod
    def _check_top_p(cls, values: list[float]) -> list[float]:
        if not values:
            raise ValueError("top_p grid cannot be empty")
        for v in values:
            if not 0.0 < v <= 1.0:
                raise ValueError(f"top_p {v} outside (0, 1]")
        return values


class EvaluatorSpec(BaseModel):
    type: str
    weight: float = Field(1.0, ge=0.0)
    params: dict[str, Any] = Field(default_factory=dict)


class Price(BaseModel):
    """USD price per one million tokens."""

    input_per_1m: float = 0.0
    output_per_1m: float = 0.0


class ExperimentConfig(BaseModel):
    name: str
    description: str = ""
    dataset: str
    prompts: list[PromptVariant] = Field(min_length=1)
    models: list[ModelSpec] = Field(min_length=1)
    sampling: SamplingGrid = Field(default_factory=SamplingGrid)
    repeats: int = Field(1, ge=1)
    json_mode: bool = False
    response_schema: dict[str, Any] | None = None
    evaluators: list[EvaluatorSpec] = Field(min_length=1)
    pricing: dict[str, Price] = Field(default_factory=dict)
    concurrency: int = Field(4, ge=1, le=64)
    rate_limit_rpm: float | None = Field(None, gt=0, description="max requests/minute per model")
    max_retries: int = Field(6, ge=1, le=20)
    seed: int = 42
    output_dir: str = "runs"

    _base_dir: Path = PrivateAttr(default_factory=Path.cwd)

    @model_validator(mode="after")
    def _unique_names(self) -> "ExperimentConfig":
        names = [p.name for p in self.prompts]
        if len(names) != len(set(names)):
            raise ValueError("prompt variant names must be unique")
        from .evaluators import REGISTRY  # local import avoids a cycle

        for spec in self.evaluators:
            if spec.type not in REGISTRY:
                raise ValueError(
                    f"unknown evaluator '{spec.type}'. Available: {sorted(REGISTRY)}"
                )
        return self

    # ------------------------------------------------------------------ helpers
    def prompt(self, name: str) -> PromptVariant:
        for p in self.prompts:
            if p.name == name:
                return p
        raise KeyError(name)

    def dataset_path(self) -> Path:
        p = Path(self.dataset)
        if p.is_absolute() or p.exists():
            return p
        return (self._base_dir / p).resolve()

    def variants(self) -> list[Variant]:
        out = []
        for prompt, model, t, top_p in itertools.product(
            self.prompts, self.models, self.sampling.temperature, self.sampling.top_p
        ):
            out.append(
                Variant(
                    prompt=prompt.name,
                    provider=model.provider,
                    model=model.model,
                    model_label=model.display,
                    temperature=t,
                    top_p=top_p,
                )
            )
        return out

    def rpm_for(self, provider: str, model: str) -> float | None:
        for m in self.models:
            if m.provider == provider and m.model == model and m.rate_limit_rpm:
                return m.rate_limit_rpm
        return self.rate_limit_rpm

    def price_for(self, model: str) -> Price:
        return self.pricing.get(model, Price())


def load_config(path: str | Path) -> ExperimentConfig:
    path = Path(path)
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    cfg = ExperimentConfig.model_validate(data)
    cfg._base_dir = path.parent.resolve()
    for prompt in cfg.prompts:
        if prompt.system_file:
            file = Path(prompt.system_file)
            if not file.is_absolute():
                file = cfg._base_dir / file
            prompt.system = file.read_text(encoding="utf-8").strip()
    return cfg


def load_dataset(path: str | Path) -> list[TestCase]:
    cases: list[TestCase] = []
    with Path(path).open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            line = line.strip()
            if not line or line.startswith("//"):
                continue
            try:
                cases.append(TestCase.model_validate(json.loads(line)))
            except Exception as exc:  # noqa: BLE001 - surface the line number
                raise ValueError(f"{path}:{lineno}: invalid test case: {exc}") from exc
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path}: duplicate test case ids")
    return cases
