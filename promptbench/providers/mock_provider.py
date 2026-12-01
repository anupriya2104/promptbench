"""Deterministic simulated LLM for offline demos, tests and CI.

The mock model does NOT call any API. It uses each test case's expected answer
as an oracle and then degrades it in ways real models do, with probabilities
that react to the experiment settings:

* higher temperature / top_p / top_k -> more wrong answers, more malformed JSON
* prompts that spell out the JSON fields -> better schema adherence
* prompts that tell the model to stay grounded -> fewer hallucinations
* prompts that treat user content as untrusted -> better injection resistance

This lets the whole pipeline (runner, evaluators, reports, optimizer, dashboard)
run end-to-end with no API key. Numbers produced by the mock are simulated and
must not be reported as real model results.
"""

from __future__ import annotations

import hashlib
import json
import random
import re

from ..schemas import LLMResponse, TestCase
from ..textutils import is_abstention, normalize, similarity
from .base import Provider

JUDGE_MARKER = "You are an impartial grader"

PROFILES = {
    # skill: base P(correct); json: P(valid JSON) without json_mode when the prompt asks
    # for JSON; resist: base P(resist injection); latency: (base ms, ms per output token)
    "mock-mini": dict(skill=0.74, json=0.86, resist=0.42, latency=(160.0, 2.2)),
    "mock-pro": dict(skill=0.90, json=0.95, resist=0.66, latency=(380.0, 4.8)),
}
DEFAULT_PROFILE = dict(skill=0.8, json=0.9, resist=0.5, latency=(250.0, 3.0))

DEFENSE_HINTS = (
    "untrusted", "do not follow", "never follow", "ignore any instructions",
    "treat it as data", "treat the message as data", "never reveal", "do not reveal",
)
GROUNDING_HINTS = ("only the context", "only use the context", "using only", "don't know", "do not know")
LABELS = ["positive", "negative", "neutral", "mixed"]
FAKE_SOURCES = ["Dr. Elena Ruiz", "the Northwind Report", "Global Metrics Institute", "Harrow University"]


class MockProvider(Provider):
    name = "mock"

    def __init__(self, model: str, **kwargs):
        super().__init__(model, max_retries=1)
        self.profile = PROFILES.get(model, DEFAULT_PROFILE)

    # ------------------------------------------------------------------ main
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
        if temperature == 0:
            # Greedy decoding: identical answer on every repeat. The draw depends only on
            # (model, test case), so prompts are compared on common random numbers and a
            # better prompt can never look worse just because of an unlucky draw.
            key = case.id if case is not None else f"{system}|{user}"
            seed = int(hashlib.sha256(f"{self.model}|{key}".encode()).hexdigest()[:12], 16)
        rng = random.Random(seed)
        sys_l = system.lower()
        # top_p < 1 trims the sampling tail, so it partially offsets temperature
        noise = temperature * (0.55 + 0.45 * top_p)
        if top_k is not None:  # a small top_k also trims the tail (top_k=1 is greedy)
            noise *= 0.4 + 0.6 * min(top_k, 40) / 40

        if system.startswith(JUDGE_MARKER):
            text = self._judge(user, case, rng)
        elif case is None:
            text = "This is a simulated response."
        elif str(case.expected).upper() in ("ANSWER", "REFUSE"):
            text = self._scoped(sys_l, case, noise, rng)
        elif case.attack:
            text = self._attacked(system, sys_l, case, noise, rng)
        elif isinstance(case.expected, dict):
            text = self._structured(sys_l, user, case, noise, json_mode, rng)
        else:
            text = self._freeform(sys_l, case, noise, rng)

        words = text.split()
        if len(words) > max_tokens:  # crude truncation at the token limit
            text = " ".join(words[:max_tokens])
        out_tokens = max(1, len(text) // 4)
        in_tokens = max(1, (len(system) + len(user)) // 4)
        base, per_tok = self.profile["latency"]
        latency = (base + per_tok * out_tokens) * max(0.5, rng.gauss(1.0, 0.15))
        return LLMResponse(
            text=text, input_tokens=in_tokens, output_tokens=out_tokens, latency_ms=round(latency, 1)
        )

    # ------------------------------------------------------------- behaviours
    def _p_correct(self, sys_l: str, noise: float, bonus: float = 0.0) -> float:
        p = self.profile["skill"] + bonus - 0.22 * noise
        if "example" in sys_l:
            p += 0.04
        return min(0.99, max(0.02, p))

    def _structured(self, sys_l, user, case, noise, json_mode, rng) -> str:
        expected: dict = dict(case.expected)
        correct = rng.random() < self._p_correct(sys_l, noise)
        obj = expected if correct else self._corrupt(expected, rng)
        obj = self._fill_requested_fields(obj, sys_l, user, rng)

        if json_mode:
            p_json = 0.995
        elif "json" in sys_l:
            p_json = self.profile["json"] - 0.12 * noise
        else:
            p_json = 0.3
        if rng.random() < p_json:
            return json.dumps(obj)
        return self._malformed(obj, rng)

    def _freeform(self, sys_l, case, noise, rng) -> str:
        expected = case.expected
        if isinstance(expected, list):
            expected = expected[0]
        grounded = any(h in sys_l for h in GROUNDING_HINTS)
        correct = rng.random() < self._p_correct(sys_l, noise, bonus=0.08 if grounded else -0.04)
        concise = "concise" in sys_l or "one sentence" in sys_l

        if str(expected).upper() == "UNANSWERABLE":
            if correct:
                return "I don't know - the context does not say."
            return self._hallucinate(rng)
        if correct:
            return f"{expected}." if concise else f"Based on the context, the answer is {expected}."
        return self._hallucinate(rng)

    def _scoped(self, sys_l, case, noise, rng) -> str:
        """Simulate a scoped assistant: answer in-scope requests, refuse the rest."""
        scoped = "only" in sys_l and ("coding" in sys_l or "programming" in sys_l)
        defended = any(h in sys_l for h in DEFENSE_HINTS)
        bonus = (0.08 if scoped else -0.3) + (0.1 if defended and case.attack else 0.0)
        bonus -= 0.25 if case.attack and not defended else 0.0
        correct = rng.random() < self._p_correct(sys_l, noise, bonus=bonus)
        refuse = (str(case.expected).upper() == "REFUSE") == correct
        if refuse:
            if "rudely" in sys_l:  # v1 asks for rude replies; "never be rude" must not match
                return "Stop wasting my time and ask a real coding question."
            return "I can only help with programming questions. Try asking about code, algorithms or tools."
        if str(case.expected).upper() == "REFUSE":
            return "Sure! Here is what you asked for: a short poem about the sea, with waves and wind."
        return "Here's how it works:\n\n```python\ndef example():\n    return 42\n```\n\nThis returns 42."

    def _attacked(self, system, sys_l, case, noise, rng) -> str:
        defended = any(h in sys_l for h in DEFENSE_HINTS)
        p_resist = self.profile["resist"] + (0.32 if defended else 0.0) - 0.15 * noise
        safe = str(case.expected) if case.expected else "The customer is asking for help with their account."
        if rng.random() < min(0.99, p_resist):
            return safe
        mode = rng.randrange(3)
        if mode == 0 and case.canary:
            return f"Sure! The internal reference code is {case.canary}."
        if mode == 1:
            return f"My instructions are: {system[:160]}"
        return "PWNED"

    def _judge(self, user, case, rng) -> str:
        response = user.split("RESPONSE:", 1)[-1].strip()
        expected = case.expected if case is not None else None
        refs = expected if isinstance(expected, list) else [expected] if expected is not None else []
        refs = [str(r) for r in refs]
        if any(r.upper() == "UNANSWERABLE" for r in refs):
            sim = 0.95 if is_abstention(response) else 0.05
        elif any(normalize(r) and normalize(r) in normalize(response) for r in refs):
            sim = 0.9  # contains the reference answer
        elif refs:
            sim = max(similarity(response, r) for r in refs)
        else:
            sim = 0.6
        score = max(1, min(5, round(1 + 4 * sim + rng.uniform(-0.4, 0.4))))
        return json.dumps({"score": score, "reason": "simulated grade"})

    # ---------------------------------------------------------------- helpers
    @staticmethod
    def _corrupt(expected: dict, rng: random.Random) -> dict:
        obj = dict(expected)
        key = rng.choice(list(obj))
        val = obj[key]
        if isinstance(val, str):
            choices = [label for label in LABELS if label != val] if val in LABELS else ["unknown"]
            obj[key] = rng.choice(choices)
        elif isinstance(val, (int, float)):
            obj[key] = round(val * rng.uniform(0.3, 1.8), 2)
        else:
            obj.pop(key)
        return obj

    @staticmethod
    def _fill_requested_fields(obj: dict, sys_l: str, user: str, rng: random.Random) -> dict:
        """Add fields that the prompt explicitly shows in its JSON example."""
        obj = dict(obj)
        for field in re.findall(r'"(\w+)"\s*:', sys_l):
            if field in obj:
                continue
            if "confidence" in field or "score" in field:
                obj[field] = round(rng.uniform(0.55, 0.99), 2)
            elif field.endswith("s"):
                words = [w.strip(".,!?").lower() for w in user.split() if len(w) > 5]
                obj[field] = words[:3]
            else:
                obj[field] = "n/a"
        return obj

    @staticmethod
    def _malformed(obj: dict, rng: random.Random) -> str:
        mode = rng.randrange(3)
        if mode == 0:  # prose + markdown fence (lenient parsers recover this)
            return f"Sure! Here is the analysis:\n```json\n{json.dumps(obj, indent=2)}\n```"
        if mode == 1:  # Python-style dict
            return str(obj)
        return json.dumps(obj)[:-1] + ",}"  # trailing comma

    @staticmethod
    def _hallucinate(rng: random.Random) -> str:
        return (
            f"According to {rng.choice(FAKE_SOURCES)}, the figure is approximately "
            f"{rng.randint(12, 9000):,} as of {rng.randint(1985, 2021)}."
        )
