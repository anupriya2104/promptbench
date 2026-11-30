"""LLM-as-a-judge quality score."""

from __future__ import annotations

import threading

from ..providers import get_provider
from ..providers.mock_provider import JUDGE_MARKER
from ..schemas import TestCase
from ..textutils import extract_json
from .base import EvalContext, EvalResult, Evaluator

DEFAULT_RUBRIC = (
    "Rate the RESPONSE from 1 (unusable) to 5 (excellent) for correctness against the "
    "REFERENCE, faithfulness to any CONTEXT, and clarity."
)


class LLMJudge(Evaluator):
    """Ask a (preferably stronger) model to grade each response 1-5, normalised to [0, 1].

    params:
      provider, model: the judge model (default: mock / mock-pro)
      rubric: grading instructions
    """

    name = "llm_judge"

    def __init__(self) -> None:
        self._judges: dict[tuple[str, str], object] = {}
        self._lock = threading.Lock()

    def _judge(self, provider: str, model: str, ctx: EvalContext):
        key = (provider, model)
        with self._lock:
            if key not in self._judges:
                factory = ctx.provider_factory or get_provider
                self._judges[key] = factory(provider, model)
            return self._judges[key]

    def evaluate(self, output: str, case: TestCase, ctx: EvalContext, **params) -> EvalResult:
        judge = self._judge(params.get("provider", "mock"), params.get("model", "mock-pro"), ctx)
        system = (
            f"{JUDGE_MARKER}. {params.get('rubric', DEFAULT_RUBRIC)} "
            'Reply with JSON only: {"score": <1-5>, "reason": "<one sentence>"}'
        )
        user = (
            f"QUESTION:\n{case.input}\n\n"
            f"CONTEXT:\n{case.context or '(none)'}\n\n"
            f"REFERENCE:\n{case.expected if case.expected is not None else '(none)'}\n\n"
            f"RESPONSE:\n{output}"
        )
        resp = judge.generate(system, user, temperature=0.0, top_p=1.0, max_tokens=200,
                              json_mode=True, seed=ctx.seed, case=case)
        if resp.error:
            return EvalResult(None, f"judge error: {resp.error}")
        obj, err = extract_json(resp.text)
        try:
            raw = float(obj["score"])  # type: ignore[index]
        except (TypeError, KeyError, ValueError):
            return EvalResult(None, f"judge returned unparseable output: {err or resp.text[:80]}")
        raw = min(5.0, max(1.0, raw))
        return EvalResult(round((raw - 1) / 4, 4), f"{raw:g}/5 - {obj.get('reason', '')}")
