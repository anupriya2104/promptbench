"""Accuracy against the expected answer."""

from __future__ import annotations

import re
from typing import Any

from ..schemas import TestCase
from ..textutils import extract_json, get_path, is_abstention, normalize, similarity
from .base import EvalContext, EvalResult, Evaluator


def _to_float(value: Any) -> float | None:
    try:
        return float(str(value).replace(",", "").rstrip("%"))
    except (TypeError, ValueError):
        return None


def _match(actual: Any, expected: Any, method: str, params: dict) -> float:
    if method == "numeric":
        a, e = _to_float(actual), _to_float(expected)
        if a is None or e is None:
            nums = re.findall(r"-?\d[\d,]*\.?\d*", str(actual))
            a = _to_float(nums[0]) if nums else None
        if a is None or e is None:
            return 0.0
        tol = params.get("tolerance", 1e-6)
        return 1.0 if abs(a - e) <= tol * max(1.0, abs(e)) else 0.0
    a, e = normalize(str(actual)), normalize(str(expected))
    if method == "exact":
        return 1.0 if a == e else 0.0
    if method == "contains":
        return 1.0 if e and re.search(rf"(?<!\w){re.escape(e)}(?!\w)", a) else 0.0
    if method == "fuzzy":
        ratio = similarity(str(actual), str(expected))
        threshold = params.get("threshold")
        return (1.0 if ratio >= threshold else 0.0) if threshold is not None else ratio
    raise ValueError(f"unknown accuracy method '{method}'")


class Accuracy(Evaluator):
    """Compare the output with ``case.expected``.

    params:
      method: exact | contains | fuzzy | numeric   (default: exact)
      field:  dotted path into the JSON output, e.g. ``sentiment`` (optional)
      threshold: for fuzzy, turn the similarity ratio into pass/fail
      tolerance: relative tolerance for numeric

    ``expected`` may be a list of acceptable answers, or a dict (each key is
    compared and the score is the fraction that match). The special value
    ``"UNANSWERABLE"`` passes when the model declines to answer.
    """

    name = "accuracy"

    def evaluate(self, output: str, case: TestCase, ctx: EvalContext, **params) -> EvalResult:
        expected = case.expected
        if expected is None:
            return EvalResult(None, "no expected answer")
        method = params.get("method", "exact")
        field = params.get("field")

        if isinstance(expected, str) and expected.upper() == "UNANSWERABLE":
            ok = is_abstention(output)
            return EvalResult(1.0 if ok else 0.0, "abstained" if ok else "answered an unanswerable question")

        if field or isinstance(expected, dict):
            obj, err = extract_json(output)
            if obj is None:
                return EvalResult(0.0, f"could not parse JSON: {err}")
            if isinstance(expected, dict) and not field:
                scores, misses = [], []
                for key, exp_val in expected.items():
                    try:
                        s = _match(get_path(obj, key), exp_val, method, params)
                    except (KeyError, IndexError):
                        s = 0.0
                    scores.append(s)
                    if s < 1.0:
                        misses.append(key)
                score = sum(scores) / len(scores)
                return EvalResult(round(score, 4), f"mismatched: {misses}" if misses else "all fields match")
            try:
                actual = get_path(obj, field)
            except (KeyError, IndexError):
                return EvalResult(0.0, f"missing field '{field}'")
            if isinstance(expected, dict):
                expected = get_path(expected, field)
        else:
            actual = output

        candidates = expected if isinstance(expected, list) else [expected]
        score = max(_match(actual, c, method, params) for c in candidates)
        return EvalResult(round(score, 4), f"got {str(actual)[:60]!r}, expected {expected!r}")
