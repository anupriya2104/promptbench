"""PromptBench dashboard.

    streamlit run app/dashboard.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from promptbench.cli import load_dotenv  # noqa: E402
from promptbench.config import load_config  # noqa: E402
from promptbench.report import (  # noqa: E402
    VARIANT_COLS,
    compare_runs,
    load_meta,
    metric_names,
    records_to_df,
    summarize,
    write_reports,
)
from promptbench.runner import ExperimentRunner, load_records, make_run_dir, save_records  # noqa: E402

load_dotenv(str(ROOT / ".env"))
st.set_page_config(page_title="PromptBench", layout="wide")


@st.cache_data(show_spinner=False)
def load_run_df(path: str, mtime: float) -> pd.DataFrame:  # mtime busts the cache on change
    return records_to_df(load_records(path))


def list_runs(runs_dir: Path) -> list[Path]:
    if not runs_dir.exists():
        return []
    runs = [p for p in runs_dir.iterdir() if (p / "results.jsonl").exists()]
    return sorted(runs, key=lambda p: p.stat().st_mtime, reverse=True)


def get_df(run: Path) -> pd.DataFrame:
    res = run / "results.jsonl"
    return load_run_df(str(res), res.stat().st_mtime)


def short_variant(row) -> str:
    return f"{row['prompt']} | {row['model_label']} | T={row['temperature']:g} | p={row['top_p']:g}"


# ---------------------------------------------------------------------- sidebar
st.sidebar.title("PromptBench")
runs_dir = Path(st.sidebar.text_input("Runs folder", str(ROOT / "runs")))

with st.sidebar.expander("Run a new experiment", expanded=not list_runs(runs_dir)):
    configs = sorted((ROOT / "experiments").glob("*.yaml"))
    cfg_path = st.selectbox("Config", configs, format_func=lambda p: p.name)
    limit = st.number_input("Limit test cases (0 = all)", min_value=0, value=0)
    if st.button("Run", type="primary", width="stretch"):
        cfg = load_config(cfg_path)
        cfg.output_dir = str(runs_dir)
        bar = st.progress(0.0, text="starting")
        runner = ExperimentRunner(cfg, progress=lambda d, t: bar.progress(d / t, text=f"{d}/{t} calls"))
        records = runner.run(cases=runner.load_cases(limit=limit or None))
        run_dir = make_run_dir(cfg)
        save_records(records, cfg, run_dir)
        write_reports(records, run_dir, {"name": cfg.name, "description": cfg.description})
        st.success(f"Saved {run_dir.name}")
        st.rerun()

runs = list_runs(runs_dir)
if not runs:
    st.title("PromptBench")
    st.info("No runs yet. Start one from the sidebar, or run `promptbench run experiments/sentiment_json.yaml`.")
    st.stop()

run = st.sidebar.selectbox("Run", runs, format_func=lambda p: p.name)
df = get_df(run)
meta = load_meta(run)
summary = summarize(df)
summary["variant"] = summary.apply(short_variant, axis=1)
metrics = metric_names(df)

# ----------------------------------------------------------------------- header
st.title(meta.get("name", run.name))
if meta.get("description"):
    st.caption(meta["description"])
if (df["provider"] == "mock").all():
    st.warning("Simulated run (mock provider): numbers demonstrate the pipeline, not real model quality.")

best = summary.iloc[0]
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Best composite", f"{best['composite']:.3f}")
c2.metric("Variants", len(summary))
c3.metric("LLM calls", len(df))
c4.metric("Error rate", f"{df['is_error'].mean():.1%}")
c5.metric("Total cost", f"${df['cost_usd'].sum():.4f}")
st.caption(f"Best: **{best['variant']}**")

tab_board, tab_side, tab_runs, tab_fail = st.tabs(
    ["Leaderboard", "Side-by-side", "Compare runs", "Failures"]
)

# ------------------------------------------------------------------ leaderboard
with tab_board:
    f1, f2, f3 = st.columns(3)
    prompts = f1.multiselect("Prompts", sorted(df["prompt"].unique()), default=sorted(df["prompt"].unique()))
    models = f2.multiselect("Models", sorted(df["model_label"].unique()), default=sorted(df["model_label"].unique()))
    metric = f3.selectbox("Rank by", ["composite", *metrics, "latency_p50_ms", "cost_per_1k_calls_usd"])
    view = summary[summary["prompt"].isin(prompts) & summary["model_label"].isin(models)]
    ascending = metric in ("latency_p50_ms", "cost_per_1k_calls_usd")
    view = view.sort_values(metric, ascending=ascending)

    st.dataframe(
        view[["rank", *VARIANT_COLS, "composite", *metrics, "latency_p50_ms", "latency_p95_ms",
              "avg_output_tokens", "cost_per_1k_calls_usd", "error_rate"]],
        hide_index=True, width="stretch",
        column_config={m: st.column_config.ProgressColumn(m, min_value=0, max_value=1, format="%.3f")
                       for m in ["composite", *metrics]},
    )
    left, right = st.columns(2)
    left.plotly_chart(px.bar(view.sort_values(metric, ascending=not ascending), x=metric, y="variant",
                             color="model_label", orientation="h", height=max(350, 24 * len(view)),
                             title=f"{metric} by variant"), width="stretch")
    right.plotly_chart(px.scatter(view, x="latency_p50_ms", y="composite", color="model_label",
                                  symbol="prompt", hover_name="variant",
                                  title="Quality vs latency"), width="stretch")
    ok = df[~df["is_error"] & df["prompt"].isin(prompts) & df["model_label"].isin(models)]
    if ok["temperature"].nunique() > 1:
        temp = ok.groupby(["model_label", "prompt", "temperature"], as_index=False)["composite"].mean()
        st.plotly_chart(px.line(temp, x="temperature", y="composite", color="prompt",
                                line_dash="model_label", markers=True,
                                title="Composite vs temperature"), width="stretch")
    if metrics:
        long = view.melt(id_vars="variant", value_vars=metrics, var_name="metric", value_name="score")
        st.plotly_chart(px.density_heatmap(long, x="metric", y="variant", z="score", histfunc="avg",
                                           color_continuous_scale="RdYlGn", range_color=(0, 1),
                                           height=max(350, 24 * len(view)), title="Metric heatmap"),
                        width="stretch")

# ----------------------------------------------------------------- side by side
with tab_side:
    variants = summary["variant"].tolist()
    a_col, b_col = st.columns(2)
    va = a_col.selectbox("Variant A", variants, index=0)
    vb = b_col.selectbox("Variant B", variants, index=min(1, len(variants) - 1))
    df_v = df.assign(variant_short=df.apply(short_variant, axis=1))
    first = df_v[df_v["repeat"] == 0]
    score_cols = ["composite"] + [f"score.{m}" for m in metrics]
    a = first[first["variant_short"] == va].set_index("case_id")[["output", *score_cols]]
    b = first[first["variant_short"] == vb].set_index("case_id")[["output", *score_cols]]
    side = a.join(b, lsuffix=" (A)", rsuffix=" (B)", how="outer")
    side["delta"] = side["composite (B)"] - side["composite (A)"]

    s1, s2, s3 = st.columns(3)
    s1.metric("A composite", f"{a['composite'].mean():.3f}")
    s2.metric("B composite", f"{b['composite'].mean():.3f}", f"{b['composite'].mean() - a['composite'].mean():+.3f}")
    s3.metric("Cases where they differ", int((side["delta"].abs() > 1e-9).sum()))
    if st.checkbox("Only show cases where the scores differ", value=True):
        side = side[side["delta"].abs() > 1e-9]
    st.dataframe(side.sort_values("delta"), width="stretch")

    case = st.selectbox("Inspect a case", sorted(df["case_id"].unique()))
    rows = df_v[(df_v["case_id"] == case) & df_v["variant_short"].isin([va, vb])]
    st.code(rows["input"].iloc[0] if not rows.empty else "", language=None)
    ca, cb = st.columns(2)
    for col, v in ((ca, va), (cb, vb)):
        col.markdown(f"**{v}**")
        for r in rows[rows["variant_short"] == v].itertuples():
            col.code(r.output or f"ERROR: {r.error}", language=None)
            col.caption(f"repeat {r.repeat} | composite {r.composite} | {r.latency_ms:.0f} ms")

# ----------------------------------------------------------------- compare runs
with tab_runs:
    others = [r for r in runs if r != run]
    if not others:
        st.info("Run another experiment to compare two runs.")
    else:
        other = st.selectbox("Compare against (A)", others, format_func=lambda p: p.name)
        table = compare_runs(get_df(other), df)
        st.caption(f"A = {other.name}  |  B = {run.name} (selected run). Delta = B - A.")
        st.dataframe(table, hide_index=True, width="stretch")

# --------------------------------------------------------------------- failures
with tab_fail:
    threshold = st.slider("Show responses with composite below", 0.0, 1.0, 0.6, 0.05)
    bad = df[(~df["is_error"]) & (df["composite"] < threshold)].sort_values("composite")
    st.write(f"{len(bad)} responses")
    detail_cols = [c for c in df.columns if c.startswith("detail.")]
    for _, r in bad.head(50).iterrows():
        with st.expander(f"{r['composite']:.2f} | {r['case_id']} | {r['variant']}"):
            st.code(r["input"], language=None)
            st.code(r["output"], language=None)
            st.json({c[len("detail."):]: {"score": r.get("score." + c[len("detail."):]), "why": r[c]}
                     for c in detail_cols if pd.notna(r[c])})
    errors = df[df["is_error"]]
    if not errors.empty:
        st.subheader("API errors")
        st.dataframe(errors[["variant", "case_id", "error"]], hide_index=True, width="stretch")
