"""Prompt / parameter search with successive halving.

A full grid (prompts x models x temperature x top_p x top_k x cases x repeats) gets
expensive fast. Successive halving evaluates every variant on a small slice of
the dataset, keeps the best fraction, and only spends the full budget on the
survivors. With the defaults (stages 0.2 / 0.5 / 1.0 of the data, keep the top
third each round) a 36-variant grid needs roughly half the calls of a full run.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import pandas as pd

from .report import records_to_df, summarize
from .runner import ExperimentRunner
from .schemas import RunRecord, TestCase, Variant


@dataclass
class Stage:
    index: int
    n_cases: int
    variants_in: int
    variants_kept: int
    calls: int
    leaderboard: pd.DataFrame


@dataclass
class OptimizationResult:
    best: Variant
    stages: list[Stage]
    final_records: list[RunRecord]
    all_records: list[RunRecord] = field(default_factory=list)
    full_grid_calls: int = 0

    @property
    def calls_used(self) -> int:
        return sum(s.calls for s in self.stages)

    @property
    def savings(self) -> float:
        return 1 - self.calls_used / self.full_grid_calls if self.full_grid_calls else 0.0


def successive_halving(
    runner: ExperimentRunner,
    cases: list[TestCase] | None = None,
    fractions: tuple[float, ...] = (0.2, 0.5, 1.0),
    keep: float = 0.34,
    metric: str = "composite",
    min_variants: int = 1,
    log=print,
) -> OptimizationResult:
    if not 0 < keep < 1:
        raise ValueError("keep must be between 0 and 1")
    if sorted(fractions) != list(fractions) or fractions[-1] != 1.0:
        raise ValueError("fractions must be increasing and end with 1.0")

    cfg = runner.config
    cases = cases if cases is not None else runner.load_cases()
    shuffled = cases[:]
    random.Random(cfg.seed).shuffle(shuffled)

    survivors = cfg.variants()
    by_key = {v.key: v for v in survivors}
    full_grid_calls = len(survivors) * len(cases) * cfg.repeats
    stages: list[Stage] = []
    all_records: list[RunRecord] = []
    records: list[RunRecord] = []

    for i, frac in enumerate(fractions):
        n = max(1, math.ceil(frac * len(shuffled)))
        subset = shuffled[:n]
        log(f"stage {i + 1}/{len(fractions)}: {len(survivors)} variants x {n} cases x {cfg.repeats} repeats")
        records = runner.run(cases=subset, variants=survivors)
        all_records.extend(records)
        board = summarize(records_to_df(records))
        if metric not in board.columns:
            raise ValueError(f"metric '{metric}' not found; available: {list(board.columns)}")
        board = board.sort_values(metric, ascending=False, na_position="last").reset_index(drop=True)
        board["variant"] = [
            Variant(prompt=r.prompt, provider="", model="", model_label=r.model_label,
                    temperature=r.temperature, top_p=r.top_p,
                    top_k=None if pd.isna(r.top_k) else int(r.top_k)).key
            for r in board.itertuples()
        ]
        is_last = i == len(fractions) - 1
        n_keep = len(survivors) if is_last else max(min_variants, math.ceil(len(survivors) * keep))
        stages.append(Stage(i + 1, n, len(survivors), n_keep, len(records), board))
        if not is_last:
            survivors = [by_key[k] for k in board["variant"].head(n_keep)]

    best_key = stages[-1].leaderboard["variant"].iloc[0]
    return OptimizationResult(
        best=by_key[best_key],
        stages=stages,
        final_records=records,
        all_records=all_records,
        full_grid_calls=full_grid_calls,
    )


def optimization_markdown(result: OptimizationResult, metric: str) -> str:
    lines = [
        "# PromptBench optimisation (successive halving)\n",
        f"**Best variant:** `{result.best.key}`\n",
        f"Calls used: {result.calls_used} of {result.full_grid_calls} for a full grid "
        f"({result.savings:.0%} saved).\n",
        "| stage | cases | variants in | kept | calls | best " + metric + " |",
        "|---|---|---|---|---|---|",
    ]
    for s in result.stages:
        lines.append(
            f"| {s.index} | {s.n_cases} | {s.variants_in} | {s.variants_kept} | {s.calls} | "
            f"{s.leaderboard[metric].iloc[0]:.3f} |"
        )
    lines.append("\n## Final-stage leaderboard\n")
    final = result.stages[-1].leaderboard
    for r in final.itertuples():
        lines.append(f"{r.rank}. `{r.variant}` - {metric} {getattr(r, metric):.3f}")
    return "\n".join(lines) + "\n"
