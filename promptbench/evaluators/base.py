"""Evaluator interface."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from ..schemas import TestCase


@dataclass
class EvalResult:
    """score is in [0, 1]; None means 'not applicable to this case'."""

    score: float | None
    detail: str = ""


@dataclass
class EvalContext:
    system_prompt: str = ""
    response_schema: dict[str, Any] | None = None
    json_mode: bool = False
    seed: int = 0
    provider_factory: Callable[[str, str], Any] | None = None
    extras: dict[str, Any] = field(default_factory=dict)


class Evaluator:
    """Scores a single model output against a test case."""

    name: str = "evaluator"
    #: group-level evaluators score a set of repeated outputs together (e.g. consistency)
    group_level: bool = False

    def evaluate(self, output: str, case: TestCase, ctx: EvalContext, **params: Any) -> EvalResult:
        raise NotImplementedError

    def evaluate_group(
        self, outputs: list[str], case: TestCase, ctx: EvalContext, **params: Any
    ) -> EvalResult:
        raise NotImplementedError
