"""Command-line interface: ``promptbench run|optimize|report|compare|validate``."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__
from .config import load_config
from .optimizer import optimization_markdown, successive_halving
from .report import compare_runs, load_meta, records_to_df, summarize, to_markdown, write_reports
from .runner import ExperimentRunner, load_records, load_run_config, make_run_dir, save_records


def load_dotenv(path: str = ".env") -> None:
    """Minimal .env loader (KEY=VALUE lines) so no extra dependency is needed."""
    env = Path(path)
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _progress(done: int, total: int) -> None:
    width = 30
    filled = int(width * done / total)
    sys.stderr.write(f"\r  [{'#' * filled}{'.' * (width - filled)}] {done}/{total}")
    if done == total:
        sys.stderr.write("\n")
    sys.stderr.flush()


def _print_leaderboard(records, top: int = 10) -> None:
    board = summarize(records_to_df(records))
    cols = ["rank", "prompt", "model_label", "temperature", "top_p", "top_k", "composite",
            "latency_p50_ms", "cost_per_1k_calls_usd", "error_rate"]
    print(to_markdown(board[cols].head(top)))


def _print_errors(records) -> None:
    failed = [r for r in records if r.error]
    if not failed:
        return
    print(f"WARNING: {len(failed)}/{len(records)} calls failed. First error per model:")
    seen: set[str] = set()
    for r in failed:
        if r.model_label not in seen:
            seen.add(r.model_label)
            print(f"  - {r.model_label}: {r.error[:300]}")


# -------------------------------------------------------------------- commands
def cmd_validate(args) -> int:
    cfg = load_config(args.config)
    runner = ExperimentRunner(cfg)
    cases = runner.load_cases()
    variants = cfg.variants()
    calls = len(variants) * len(cases) * cfg.repeats
    print(f"OK  {cfg.name}: {len(cfg.prompts)} prompts x {len(cfg.models)} models x "
          f"{len(cfg.sampling.temperature)} temperatures x {len(cfg.sampling.top_p)} top_p x "
          f"{len(cfg.sampling.top_k)} top_k "
          f"= {len(variants)} variants")
    print(f"    {len(cases)} cases x {cfg.repeats} repeats -> {calls} LLM calls")
    print(f"    evaluators: {', '.join(f'{e.type}(w={e.weight:g})' for e in cfg.evaluators)}")
    per_model = calls / len(cfg.models)
    minutes = [per_model / rpm for m in cfg.models if (rpm := cfg.rpm_for(m.provider, m.model))]
    for m in cfg.models:
        rpm = cfg.rpm_for(m.provider, m.model)
        if rpm:
            print(f"    {m.display}: {per_model:.0f} calls at {rpm:g} req/min")
    if minutes:
        print(f"    estimated time: at least {max(minutes):.0f} min (models run in parallel)")
    return 0


def cmd_run(args) -> int:
    cfg = load_config(args.config)
    if args.concurrency:
        cfg.concurrency = args.concurrency
    runner = ExperimentRunner(cfg, progress=None if args.quiet else _progress)
    cases = runner.load_cases(limit=args.limit)
    print(f"Running '{cfg.name}': {len(cfg.variants())} variants x {len(cases)} cases x {cfg.repeats} repeats")
    records = runner.run(cases=cases)
    run_dir = make_run_dir(cfg, args.out)
    save_records(records, cfg, run_dir)
    paths = write_reports(records, run_dir, {"name": cfg.name, "description": cfg.description})
    _print_leaderboard(records)
    _print_errors(records)
    print(f"Saved to {run_dir}/  ({', '.join(p.name for p in paths.values())})")
    return 0


def cmd_optimize(args) -> int:
    cfg = load_config(args.config)
    runner = ExperimentRunner(cfg)
    fractions = tuple(float(x) for x in args.stages.split(","))
    result = successive_halving(runner, fractions=fractions, keep=args.keep, metric=args.metric)
    run_dir = make_run_dir(cfg, args.out, suffix="-optimize")
    save_records(result.final_records, cfg, run_dir)
    write_reports(result.final_records, run_dir, {"name": f"{cfg.name} (optimised)",
                                                  "description": cfg.description})
    md = optimization_markdown(result, args.metric)
    (run_dir / "optimization.md").write_text(md, encoding="utf-8")
    print(md)
    print(f"Saved to {run_dir}/")
    return 0


def cmd_report(args) -> int:
    run_dir = Path(args.run_dir)
    records = load_records(run_dir)
    paths = write_reports(records, run_dir, load_meta(run_dir))
    _print_leaderboard(records)
    print(f"Regenerated {', '.join(str(p) for p in paths.values())}")
    return 0


def cmd_list_models(args) -> int:
    """Print the model IDs an API key can use, to paste into a config."""
    if args.provider == "gemini":
        from google import genai

        key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not key:
            print("GEMINI_API_KEY is not set (add it to .env)")
            return 1
        client = genai.Client(api_key=key)  # keep a reference: the pager fetches lazily
        ids = [m.name.removeprefix("models/") for m in client.models.list()]
    else:
        from openai import OpenAI

        client = OpenAI()
        ids = [m.id for m in client.models.list()]
    needle = (args.filter or "").lower()
    for model_id in sorted(ids):
        if needle in model_id.lower():
            print(model_id)
    return 0


def cmd_rescore(args) -> int:
    """Re-grade saved outputs with the current evaluators; the old results are kept as a backup."""
    run_dir = Path(args.run_dir)
    cfg = load_run_config(run_dir, args.config)
    runner = ExperimentRunner(cfg)
    old = load_records(run_dir)
    new = runner.rescore(old, runner.load_cases())
    backup = run_dir / "results.before-rescore.jsonl"
    if not backup.exists():
        (run_dir / "results.jsonl").replace(backup)
    save_records(new, cfg, run_dir)
    write_reports(new, run_dir, load_meta(run_dir))
    changed = sum(a.composite != b.composite for a, b in zip(old, new))
    print(f"Re-scored {len(new)} saved responses ({changed} scores changed, no new API calls).")
    _print_leaderboard(new)
    return 0


def cmd_compare(args) -> int:
    df_a = records_to_df(load_records(args.run_a))
    df_b = records_to_df(load_records(args.run_b))
    table = compare_runs(df_a, df_b)
    cols = ["prompt", "model_label", "temperature", "top_p", "top_k",
            "composite_a", "composite_b", "composite_delta",
            "latency_p50_ms_delta", "cost_per_1k_calls_usd_delta"]
    print(f"A = {args.run_a}\nB = {args.run_b}\n")
    print(to_markdown(table[cols]))
    if args.out:
        table.to_csv(args.out, index=False)
        print(f"Saved comparison to {args.out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="promptbench", description="LLM prompt evaluation & optimisation")
    p.add_argument("--version", action="version", version=f"promptbench {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    v = sub.add_parser("validate", help="check a config and show the size of the grid")
    v.add_argument("config")
    v.set_defaults(func=cmd_validate)

    r = sub.add_parser("run", help="run the full experiment grid")
    r.add_argument("config")
    r.add_argument("--out", help="output directory (default: runs/<name>-<timestamp>)")
    r.add_argument("--limit", type=int, help="only use the first N test cases")
    r.add_argument("--concurrency", type=int, help="override parallel requests")
    r.add_argument("--quiet", action="store_true")
    r.set_defaults(func=cmd_run)

    o = sub.add_parser("optimize", help="successive-halving search for the best variant")
    o.add_argument("config")
    o.add_argument("--stages", default="0.2,0.5,1.0", help="dataset fractions per stage")
    o.add_argument("--keep", type=float, default=0.34, help="fraction of variants kept per stage")
    o.add_argument("--metric", default="composite")
    o.add_argument("--out")
    o.set_defaults(func=cmd_optimize)

    rep = sub.add_parser("report", help="regenerate reports for an existing run")
    rep.add_argument("run_dir")
    rep.set_defaults(func=cmd_report)

    lm = sub.add_parser("list-models", help="list the model IDs your API key can use")
    lm.add_argument("provider", choices=["gemini", "openai"])
    lm.add_argument("filter", nargs="?", help="only show IDs containing this text, e.g. gemma")
    lm.set_defaults(func=cmd_list_models)

    rs = sub.add_parser("rescore", help="re-grade a saved run with the current evaluators (no API calls)")
    rs.add_argument("run_dir")
    rs.add_argument("--config", help="use this config instead of the run's saved config.json")
    rs.set_defaults(func=cmd_rescore)

    c = sub.add_parser("compare", help="compare two runs variant by variant")
    c.add_argument("run_a")
    c.add_argument("run_b")
    c.add_argument("--out", help="write the comparison to CSV")
    c.set_defaults(func=cmd_compare)
    return p


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
