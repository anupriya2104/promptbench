"""Runs the experiment grid and scores every response."""

from __future__ import annotations

import hashlib
import json
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import evaluators as ev
from .config import ExperimentConfig, load_dataset
from .providers import Provider, get_provider
from .providers.base import RateLimiter
from .schemas import RunRecord, TestCase, Variant

ProgressFn = Callable[[int, int], None]


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:  # leave unknown placeholders untouched
        return "{" + key + "}"


def render(template: str, case: TestCase) -> str:
    return template.format_map(_SafeDict(input=case.input, context=case.context or ""))


def stable_seed(*parts: object) -> int:
    digest = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return int(digest[:12], 16)


def composite_score(scores: dict[str, float | None], weights: dict[str, float]) -> float | None:
    total = weight_sum = 0.0
    for name, score in scores.items():
        w = weights.get(name, 0.0)
        if score is None or w <= 0:
            continue
        total += w * score
        weight_sum += w
    return round(total / weight_sum, 4) if weight_sum else None


class ExperimentRunner:
    def __init__(
        self,
        config: ExperimentConfig,
        provider_factory: Callable[[str, str], Provider] = get_provider,
        progress: ProgressFn | None = None,
    ):
        self.config = config
        self.provider_factory = provider_factory
        self.progress = progress
        self._providers: dict[tuple[str, str], Provider] = {}
        self._lock = threading.Lock()
        self._evaluators = [(spec, ev.build(spec.type)) for spec in config.evaluators]
        self.weights = {spec.type: spec.weight for spec in config.evaluators}

    # ------------------------------------------------------------------ public
    def load_cases(self, limit: int | None = None) -> list[TestCase]:
        cases = load_dataset(self.config.dataset_path())
        return cases[:limit] if limit else cases

    def run(
        self,
        cases: list[TestCase] | None = None,
        variants: list[Variant] | None = None,
    ) -> list[RunRecord]:
        cases = cases if cases is not None else self.load_cases()
        variants = variants if variants is not None else self.config.variants()
        # Interleave variants (and so models) so a rate-limited model never blocks the others.
        jobs = [
            (v, c, r) for c in cases for r in range(self.config.repeats) for v in variants
        ]
        records: list[RunRecord] = []
        done = 0
        with ThreadPoolExecutor(max_workers=self.config.concurrency) as pool:
            futures = [pool.submit(self._call, v, c, r) for v, c, r in jobs]
            for fut in as_completed(futures):
                records.append(fut.result())
                done += 1
                if self.progress:
                    self.progress(done, len(jobs))

        self._score_groups(records, {c.id: c for c in cases})
        for rec in records:
            rec.composite = composite_score(rec.scores, self.weights)
        records.sort(key=lambda r: (r.variant, r.case_id, r.repeat))
        return records

    # ----------------------------------------------------------------- helpers
    def _provider(self, provider: str, model: str) -> Provider:
        key = (provider, model)
        with self._lock:
            if key not in self._providers:
                instance = self.provider_factory(provider, model)
                if provider != "mock":
                    instance.max_retries = self.config.max_retries
                    rpm = self.config.rpm_for(provider, model)
                    if rpm:
                        instance.rate_limiter = RateLimiter(rpm)
                self._providers[key] = instance
            return self._providers[key]

    def _context(self, variant: Variant, seed: int) -> ev.EvalContext:
        return ev.EvalContext(
            system_prompt=self.config.prompt(variant.prompt).system,
            response_schema=self.config.response_schema,
            json_mode=self.config.json_mode,
            seed=seed,
            provider_factory=self.provider_factory,
        )

    def _call(self, variant: Variant, case: TestCase, repeat: int) -> RunRecord:
        cfg = self.config
        prompt = cfg.prompt(variant.prompt)
        user = render(prompt.template, case)
        seed = stable_seed(cfg.seed, variant.key, case.id, repeat)
        # Seed sent to the provider: per call and per repeat, within int32 for the Gemini API.
        # The mock always gets one, because it simulates sampling with it.
        if variant.provider == "mock":
            provider_seed: int | None = seed
        else:
            provider_seed = (seed % 2**31) if cfg.send_seed else None

        base = dict(
            experiment=cfg.name,
            variant=variant.key,
            prompt=variant.prompt,
            provider=variant.provider,
            model=variant.model,
            model_label=variant.model_label,
            temperature=variant.temperature,
            top_p=variant.top_p,
            top_k=variant.top_k,
            seed=provider_seed,
            case_id=case.id,
            repeat=repeat,
            tags=case.tags,
            attack=case.attack,
            input=user,
        )
        try:
            provider = self._provider(variant.provider, variant.model)
        except Exception as exc:  # noqa: BLE001 - e.g. missing API key
            return RunRecord(**base, output="", error=f"{type(exc).__name__}: {exc}")

        resp = provider.generate(
            prompt.system,
            user,
            temperature=variant.temperature,
            top_p=variant.top_p,
            top_k=variant.top_k,
            max_tokens=cfg.sampling.max_tokens,
            json_mode=cfg.json_mode,
            seed=provider_seed,
            case=case,
        )
        price = cfg.price_for(variant.model)
        cost = (resp.input_tokens * price.input_per_1m + resp.output_tokens * price.output_per_1m) / 1e6
        record = RunRecord(
            **base,
            output=resp.text,
            input_tokens=resp.input_tokens,
            output_tokens=resp.output_tokens,
            latency_ms=round(resp.latency_ms, 1),
            cost_usd=round(cost, 8),
            error=resp.error,
        )
        if resp.error:
            return record  # errors are reported separately, not scored

        self._evaluate(record, case, variant, seed)
        return record

    def _evaluate(self, record: RunRecord, case: TestCase, variant: Variant, seed: int) -> None:
        ctx = self._context(variant, seed)
        for spec, evaluator in self._evaluators:
            if evaluator.group_level:
                continue
            result = evaluator.evaluate(record.output, case, ctx, **spec.params)
            record.scores[spec.type] = result.score
            record.details[spec.type] = result.detail

    def rescore(self, records: list[RunRecord], cases: list[TestCase]) -> list[RunRecord]:
        """Re-run the evaluators on saved outputs - no new LLM calls (except llm_judge)."""
        by_id = {c.id: c for c in cases}
        out = []
        for old in records:
            rec = old.model_copy(deep=True)
            rec.scores, rec.details, rec.composite = {}, {}, None
            if not rec.error and rec.case_id in by_id:
                variant = Variant(prompt=rec.prompt, provider=rec.provider, model=rec.model,
                                  model_label=rec.model_label, temperature=rec.temperature, top_p=rec.top_p,
                                  top_k=rec.top_k)
                seed = stable_seed(self.config.seed, variant.key, rec.case_id, rec.repeat)
                self._evaluate(rec, by_id[rec.case_id], variant, seed)
            out.append(rec)
        self._score_groups(out, by_id)
        for rec in out:
            if not rec.error:
                rec.composite = composite_score(rec.scores, self.weights)
        return out

    def _score_groups(self, records: list[RunRecord], cases: dict[str, TestCase]) -> None:
        group_evals = [(s, e) for s, e in self._evaluators if e.group_level]
        if not group_evals:
            return
        groups: dict[tuple[str, str], list[RunRecord]] = defaultdict(list)
        for rec in records:
            if not rec.error:
                groups[(rec.variant, rec.case_id)].append(rec)
        for (variant_key, case_id), recs in groups.items():
            recs.sort(key=lambda r: r.repeat)
            outputs = [r.output for r in recs]
            for spec, evaluator in group_evals:
                ctx = ev.EvalContext(response_schema=self.config.response_schema)
                result = evaluator.evaluate_group(outputs, cases[case_id], ctx, **spec.params)
                for r in recs:
                    r.scores[spec.type] = result.score
                    r.details[spec.type] = result.detail


# ---------------------------------------------------------------------- storage
def make_run_dir(config: ExperimentConfig, out_dir: str | Path | None = None, suffix: str = "") -> Path:
    if out_dir:
        path = Path(out_dir)
    else:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = Path(config.output_dir) / f"{config.name}-{stamp}{suffix}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_records(records: list[RunRecord], config: ExperimentConfig, run_dir: Path) -> Path:
    results = run_dir / "results.jsonl"
    with results.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(rec.model_dump_json() + "\n")
    (run_dir / "config.json").write_text(
        json.dumps(config.model_dump(), indent=2), encoding="utf-8"
    )
    return results


def load_run_config(run_dir: str | Path, config_path: str | Path | None = None) -> ExperimentConfig:
    """Config for a saved run. Relative dataset paths resolve against <project>/experiments."""
    from .config import load_config

    if config_path:
        return load_config(config_path)
    run_dir = Path(run_dir)
    cfg = ExperimentConfig.model_validate(json.loads((run_dir / "config.json").read_text(encoding="utf-8")))
    cfg._base_dir = (run_dir.resolve().parent.parent / "experiments")
    return cfg


def load_records(run_dir: str | Path) -> list[RunRecord]:
    path = Path(run_dir)
    if path.is_dir():
        path = path / "results.jsonl"
    with path.open(encoding="utf-8") as fh:
        return [RunRecord.model_validate_json(line) for line in fh if line.strip()]
