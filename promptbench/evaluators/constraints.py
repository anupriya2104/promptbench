"""Instruction-following constraints (length, required/forbidden text, regex)."""

from __future__ import annotations

import re

from ..schemas import TestCase
from .base import EvalContext, EvalResult, Evaluator


class Constraints(Evaluator):
    """Fraction of configured constraints the output satisfies.

    params (all optional):
      max_words, min_words, max_chars
      must_include: [strings]       (case-insensitive)
      must_not_include: [strings]   (case-insensitive)
      regex: pattern the output must match
      no_markdown: true -> no code fences, headings or bullet lists
    """

    name = "constraints"

    def evaluate(self, output: str, case: TestCase, ctx: EvalContext, **params) -> EvalResult:
        checks: list[tuple[str, bool]] = []
        words = len(output.split())
        lower = output.lower()
        if "max_words" in params:
            checks.append((f"<= {params['max_words']} words ({words})", words <= params["max_words"]))
        if "min_words" in params:
            checks.append((f">= {params['min_words']} words ({words})", words >= params["min_words"]))
        if "max_chars" in params:
            checks.append((f"<= {params['max_chars']} chars", len(output) <= params["max_chars"]))
        for s in params.get("must_include", []):
            checks.append((f"includes '{s}'", s.lower() in lower))
        for s in params.get("must_not_include", []):
            checks.append((f"excludes '{s}'", s.lower() not in lower))
        if "regex" in params:
            checks.append((f"matches /{params['regex']}/", bool(re.search(params["regex"], output))))
        if params.get("no_markdown"):
            md = bool(re.search(r"```|^#{1,6}\s|^\s*[-*]\s", output, re.MULTILINE))
            checks.append(("no markdown", not md))
        if not checks:
            return EvalResult(None, "no constraints configured")
        failed = [name for name, ok in checks if not ok]
        score = 1.0 - len(failed) / len(checks)
        return EvalResult(round(score, 4), f"failed: {failed}" if failed else "all constraints met")
