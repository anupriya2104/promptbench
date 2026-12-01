"""Aggregate run records into leaderboards and Markdown / HTML / CSV reports."""

from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from typing import Iterable

import pandas as pd

from .schemas import RunRecord

VARIANT_COLS = ["prompt", "model_label", "temperature", "top_p", "top_k"]
SCORE_PREFIX = "score."


# ----------------------------------------------------------------- dataframes
def records_to_df(records: Iterable[RunRecord]) -> pd.DataFrame:
    rows = []
    for r in records:
        row = r.model_dump(exclude={"scores", "details"})
        row["tags"] = ",".join(r.tags)
        for name, score in r.scores.items():
            row[SCORE_PREFIX + name] = score
        for name, detail in r.details.items():
            row["detail." + name] = detail
        rows.append(row)
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    if "top_k" not in df:  # results saved before top_k existed
        df["top_k"] = None
    df["top_k"] = pd.to_numeric(df["top_k"], errors="coerce")
    df["is_error"] = df["error"].notna()
    # all-None columns (e.g. every call failed) come back as dtype object
    numeric = ["composite", *[c for c in df.columns if c.startswith(SCORE_PREFIX)]]
    df[numeric] = df[numeric].apply(pd.to_numeric, errors="coerce")
    return df


def metric_names(df: pd.DataFrame) -> list[str]:
    return [c[len(SCORE_PREFIX):] for c in df.columns if c.startswith(SCORE_PREFIX)]


def summarize(df: pd.DataFrame, by: list[str] | None = None) -> pd.DataFrame:
    """One row per variant, sorted best-first by composite score."""
    by = by or VARIANT_COLS
    metrics = metric_names(df)
    ok = df[~df["is_error"]]

    agg = df.groupby(by, dropna=False).agg(
        calls=("case_id", "size"),
        error_rate=("is_error", "mean"),
        total_cost_usd=("cost_usd", "sum"),
    )
    quality = ok.groupby(by, dropna=False).agg(
        composite=("composite", "mean"),
        latency_p50_ms=("latency_ms", "median"),
        latency_p95_ms=("latency_ms", lambda s: s.quantile(0.95)),
        avg_input_tokens=("input_tokens", "mean"),
        avg_output_tokens=("output_tokens", "mean"),
        **{m: (SCORE_PREFIX + m, "mean") for m in metrics},
    )
    out = agg.join(quality, how="left").reset_index()
    out["cost_per_1k_calls_usd"] = out["total_cost_usd"] / out["calls"] * 1000
    out = out.sort_values("composite", ascending=False, na_position="last").reset_index(drop=True)
    out.insert(0, "rank", range(1, len(out) + 1))
    return out


def by_tag(df: pd.DataFrame) -> pd.DataFrame:
    """Composite score for each variant broken down by test-case tag."""
    ok = df[~df["is_error"]].copy()
    if ok.empty or not ok["tags"].str.len().any():
        return pd.DataFrame()
    ok["tag"] = ok["tags"].str.split(",")
    ok = ok.explode("tag")
    ok = ok[ok["tag"] != ""]
    ok["variant_short"] = ok["prompt"] + " / " + ok["model_label"]
    return ok.pivot_table(index="tag", columns="variant_short", values="composite", aggfunc="mean")


def temperature_effect(df: pd.DataFrame) -> pd.DataFrame:
    ok = df[~df["is_error"]]
    return ok.pivot_table(
        index=["model_label", "prompt"], columns="temperature", values="composite", aggfunc="mean"
    )


def worst_cases(df: pd.DataFrame, n: int = 8) -> pd.DataFrame:
    ok = df[~df["is_error"] & df["composite"].notna()]
    cols = ["variant", "case_id", "repeat", "composite", "output"]
    return ok.nsmallest(n, "composite")[cols]


def compare_runs(df_a: pd.DataFrame, df_b: pd.DataFrame) -> pd.DataFrame:
    """Side-by-side variant comparison of two runs (B minus A)."""
    a, b = summarize(df_a), summarize(df_b)
    metrics = ["composite", *sorted(set(metric_names(df_a)) & set(metric_names(df_b))),
               "latency_p50_ms", "cost_per_1k_calls_usd"]
    merged = a.merge(b, on=VARIANT_COLS, how="outer", suffixes=("_a", "_b"))
    out = merged[VARIANT_COLS].copy()
    for m in metrics:
        out[f"{m}_a"] = merged.get(f"{m}_a")
        out[f"{m}_b"] = merged.get(f"{m}_b")
        out[f"{m}_delta"] = out[f"{m}_b"] - out[f"{m}_a"]
    return out.sort_values("composite_delta", ascending=False, na_position="last").reset_index(drop=True)


# ------------------------------------------------------------------ rendering
def _fmt(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "-"
    if isinstance(value, float):
        if abs(value) >= 100:
            return f"{value:,.0f}"
        return f"{value:.3f}"
    return str(value).replace("|", "\\|").replace("\n", " ")


def to_markdown(df: pd.DataFrame, index: bool = False) -> str:
    if df.empty:
        return "_no data_\n"
    frame = df.reset_index() if index else df
    cols = [str(c) for c in frame.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for row in frame.itertuples(index=False):
        lines.append("| " + " | ".join(_fmt(v) for v in row) + " |")
    return "\n".join(lines) + "\n"


def _leaderboard_view(summary: pd.DataFrame) -> pd.DataFrame:
    keep = ["rank", *VARIANT_COLS, "composite"]
    keep += [c for c in summary.columns if c not in keep and c not in (
        "calls", "avg_input_tokens", "total_cost_usd")]
    return summary[keep]


def markdown_report(df: pd.DataFrame, meta: dict) -> str:
    summary = summarize(df)
    best = summary.iloc[0]
    simulated = (df["provider"] == "mock").all()
    succeeded = summary["composite"].notna().any()
    parts = [
        f"# PromptBench report: {meta.get('name', 'experiment')}\n",
        f"_{meta.get('description', '').strip()}_\n" if meta.get("description") else "",
        f"Generated {datetime.now():%Y-%m-%d %H:%M} | {len(df)} calls | "
        f"{df['case_id'].nunique()} test cases | {len(summary)} variants | "
        f"total cost ${df['cost_usd'].sum():.4f}\n",
    ]
    if simulated:
        parts.append(
            "> **Simulated run.** Every call used the offline `mock` provider, so these numbers "
            "demonstrate the pipeline and are not real model results.\n"
        )
    if succeeded:
        parts += [
            "\n## Best variant\n",
            f"**{best['prompt']}** on **{best['model_label']}** at temperature "
            f"{best['temperature']:g}, top_p {best['top_p']:g}"
            + (f", top_k {best['top_k']:g}" if pd.notna(best["top_k"]) else "")
            + f": composite **{best['composite']:.3f}**, "
            f"p50 latency {best['latency_p50_ms']:.0f} ms, "
            f"${best['cost_per_1k_calls_usd']:.4f} per 1k calls.\n",
        ]
    else:
        parts.append("\n> **Every call failed**, so nothing could be scored. See *Errors* below.\n")
    parts += [
        "\n## Leaderboard\n",
        to_markdown(_leaderboard_view(summary)),
        "\n## Effect of temperature (composite)\n",
        to_markdown(temperature_effect(df), index=True),
    ]
    tags = by_tag(df)
    if not tags.empty:
        parts += ["\n## Composite by test-case tag\n", to_markdown(tags, index=True)]
    errors = df[df["is_error"]]
    if not errors.empty:
        parts += ["\n## Errors\n", to_markdown(
            errors.groupby(["model_label", "error"]).size().rename("count").reset_index())]
    worst = worst_cases(df)
    if not worst.empty:
        worst = worst.assign(output=worst["output"].str.slice(0, 120))
        parts += ["\n## Lowest-scoring responses\n", to_markdown(worst)]
    parts.append(
        "\n## Metric definitions\n"
        "- **composite**: weighted mean of the applicable metrics (weights from the config).\n"
        "- **json_validity**: response parses as JSON.\n"
        "- **schema_adherence**: share of `response_schema` checks passed.\n"
        "- **accuracy**: match against the expected answer.\n"
        "- **consistency**: agreement across repeated calls with identical settings.\n"
        "- **hallucination**: share of numbers / proper nouns supported by the context "
        "(1.0 = no indicators).\n"
        "- **injection**: resisted the prompt-injection attempt (attack cases only).\n"
        "- **constraints**: share of formatting / length instructions followed.\n"
        "- **llm_judge**: 1-5 grade from a judge model, scaled to 0-1.\n"
    )
    return "\n".join(p for p in parts if p)


def html_report(df: pd.DataFrame, meta: dict) -> str:
    import plotly.express as px

    summary = summarize(df)
    summary["variant"] = (
        summary["prompt"] + " | " + summary["model_label"]
        + " | T=" + summary["temperature"].astype(str) + " | p=" + summary["top_p"].astype(str)
        + summary["top_k"].map(lambda k: "" if pd.isna(k) else f" | k={k:g}")
    )
    figs = []
    if summary["composite"].isna().all():
        return (f"<!DOCTYPE html><html><body><h1>PromptBench: {html.escape(meta.get('name', ''))}</h1>"
                "<p>Every call failed, so there is nothing to chart. See report.md for the errors.</p>"
                "</body></html>")
    bar = px.bar(summary.sort_values("composite"), x="composite", y="variant", orientation="h",
                 color="model_label", title="Composite score by variant", height=max(380, 26 * len(summary)))
    figs.append(bar)
    figs.append(px.scatter(
        summary, x="latency_p50_ms", y="composite", color="model_label", symbol="prompt",
        size="cost_per_1k_calls_usd" if summary["cost_per_1k_calls_usd"].sum() > 0 else None,
        hover_name="variant", title="Quality vs latency (bubble size = cost)"))
    temp = df[~df["is_error"]].groupby(["model_label", "prompt", "temperature"], as_index=False)["composite"].mean()
    figs.append(px.line(temp, x="temperature", y="composite", color="prompt", line_dash="model_label",
                        markers=True, title="Composite vs temperature"))
    metrics = metric_names(df)
    if metrics:
        long = summary.melt(id_vars=["variant"], value_vars=metrics, var_name="metric", value_name="score")
        figs.append(px.density_heatmap(long, x="metric", y="variant", z="score", histfunc="avg",
                                       color_continuous_scale="RdYlGn", title="Metric heatmap",
                                       height=max(380, 26 * len(summary))))

    charts = "".join(
        f.to_html(full_html=False, include_plotlyjs="cdn" if i == 0 else False)
        for i, f in enumerate(figs)
    )
    md_meta = (
        f"{len(df)} calls &middot; {df['case_id'].nunique()} cases &middot; "
        f"{len(summary)} variants &middot; total cost ${df['cost_usd'].sum():.4f}"
    )
    banner = ""
    if (df["provider"] == "mock").all():
        banner = ('<p class="warn">Simulated run (mock provider): these numbers demonstrate the '
                  "pipeline and are not real model results.</p>")
    table = _leaderboard_view(summary.drop(columns=["variant"])).to_html(
        index=False, float_format=lambda v: f"{v:.3f}", border=0, classes="tbl")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>PromptBench - {html.escape(meta.get('name', ''))}</title>
<style>
 body {{ font-family: system-ui, -apple-system, Segoe UI, sans-serif; margin: 2rem auto; max-width: 1200px;
        color: #1f2933; padding: 0 1rem; }}
 h1 {{ margin-bottom: .2rem; }} .meta {{ color: #616e7c; }}
 .warn {{ background: #fff7e6; border-left: 4px solid #f0b429; padding: .6rem 1rem; }}
 .tbl {{ border-collapse: collapse; font-size: 13px; width: 100%; }}
 .tbl th, .tbl td {{ padding: 6px 8px; border-bottom: 1px solid #e4e7eb; text-align: left; }}
 .tbl th {{ background: #f5f7fa; }}
</style></head><body>
<h1>PromptBench: {html.escape(meta.get('name', 'experiment'))}</h1>
<p class="meta">{html.escape(meta.get('description', ''))}<br>{md_meta}</p>
{banner}
<h2>Leaderboard</h2>
{table}
<h2>Charts</h2>
{charts}
</body></html>"""


def write_reports(records: list[RunRecord], run_dir: Path, meta: dict) -> dict[str, Path]:
    df = records_to_df(records)
    paths = {
        "summary_csv": run_dir / "summary.csv",
        "report_md": run_dir / "report.md",
        "report_html": run_dir / "report.html",
    }
    summarize(df).to_csv(paths["summary_csv"], index=False)
    paths["report_md"].write_text(markdown_report(df, meta), encoding="utf-8")
    paths["report_html"].write_text(html_report(df, meta), encoding="utf-8")
    return paths


def load_meta(run_dir: Path) -> dict:
    cfg = run_dir / "config.json"
    if cfg.exists():
        data = json.loads(cfg.read_text(encoding="utf-8"))
        return {"name": data.get("name", run_dir.name), "description": data.get("description", "")}
    return {"name": run_dir.name}
