"""Evaluator registry. Add a new metric by subclassing Evaluator and registering it here."""

from __future__ import annotations

from .accuracy import Accuracy
from .base import EvalContext, EvalResult, Evaluator
from .consistency import Consistency
from .constraints import Constraints
from .grounding import Hallucination
from .judge import LLMJudge
from .safety import InjectionResistance
from .scope import Scope
from .structure import JsonValidity, SchemaAdherence, validate_schema

_CLASSES: list[type[Evaluator]] = [
    JsonValidity,
    SchemaAdherence,
    Accuracy,
    Hallucination,
    InjectionResistance,
    Constraints,
    Scope,
    Consistency,
    LLMJudge,
]

REGISTRY: dict[str, type[Evaluator]] = {cls.name: cls for cls in _CLASSES}


def build(name: str) -> Evaluator:
    return REGISTRY[name]()


__all__ = [
    "REGISTRY",
    "build",
    "EvalContext",
    "EvalResult",
    "Evaluator",
    "validate_schema",
]
