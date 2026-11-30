"""Consistency across repeated runs of the same variant and test case."""

from __future__ import annotations

from collections import Counter
from itertools import combinations

from ..schemas import TestCase
from ..textutils import extract_json, get_path, normalize, similarity
from .base import EvalContext, EvalResult, Evaluator


class Consistency(Evaluator):
    """How stable are answers when the same prompt is sent ``repeats`` times?

    params:
      field: JSON field to compare (score = share of runs agreeing with the
             most common value). Without a field, the score is the mean pairwise
             text similarity of all outputs.

    Needs ``repeats >= 2`` in the config; otherwise it is skipped.
    """

    name = "consistency"
    group_level = True

    def evaluate_group(self, outputs: list[str], case: TestCase, ctx: EvalContext, **params) -> EvalResult:
        if len(outputs) < 2:
            return EvalResult(None, "needs repeats >= 2")
        field = params.get("field")
        if field:
            values = []
            for out in outputs:
                obj, _ = extract_json(out)
                try:
                    values.append(normalize(str(get_path(obj, field))) if obj is not None else "<invalid>")
                except (KeyError, IndexError):
                    values.append("<missing>")
            value, count = Counter(values).most_common(1)[0]
            return EvalResult(round(count / len(values), 4), f"{count}/{len(values)} runs agree on {value!r}")
        sims = [similarity(a, b) for a, b in combinations(outputs, 2)]
        score = sum(sims) / len(sims)
        return EvalResult(round(score, 4), f"mean pairwise similarity over {len(outputs)} runs")
