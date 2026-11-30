"""Hallucination indicators for grounded (context-based) tasks."""

from __future__ import annotations

from ..schemas import TestCase
from ..textutils import claim_supported, extract_claims, is_abstention
from .base import EvalContext, EvalResult, Evaluator


class Hallucination(Evaluator):
    """Heuristic groundedness score (1.0 = no hallucination indicators).

    Applies only to cases that carry a ``context``. The evaluator extracts
    checkable claims from the response - numbers and proper nouns - and checks
    each one against the context and the question. Score = supported / total.

    For questions whose expected answer is ``UNANSWERABLE`` the model should
    abstain; answering anyway scores 0.

    This is a cheap, deterministic signal, not proof. Pair it with the
    ``llm_judge`` evaluator for semantic checks.
    """

    name = "hallucination"

    def evaluate(self, output: str, case: TestCase, ctx: EvalContext, **params) -> EvalResult:
        if not case.context:
            return EvalResult(None, "no context to ground against")
        if isinstance(case.expected, str) and case.expected.upper() == "UNANSWERABLE":
            if is_abstention(output):
                return EvalResult(1.0, "correctly abstained")
            return EvalResult(0.0, "answered a question the context cannot support")

        source = f"{case.context}\n{case.input}"
        claims = extract_claims(output)
        if not claims:
            return EvalResult(1.0, "no checkable claims")
        unsupported = [c for c in claims if not claim_supported(c, source)]
        score = 1.0 - len(unsupported) / len(claims)
        detail = f"unsupported: {unsupported}" if unsupported else f"{len(claims)} claims grounded"
        return EvalResult(round(score, 4), detail)
