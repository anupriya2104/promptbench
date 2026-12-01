from pathlib import Path

import pytest
from pydantic import ValidationError

from promptbench.cli import main
from promptbench.config import ExperimentConfig, load_config, load_dataset
from promptbench.optimizer import successive_halving
from promptbench.providers import get_provider
from promptbench.providers.base import Provider
from promptbench.report import compare_runs, records_to_df, summarize, write_reports
from promptbench.runner import ExperimentRunner, composite_score, load_records, render, save_records
from promptbench.schemas import LLMResponse, TestCase

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENTS = sorted((ROOT / "experiments").glob("*.yaml"))


@pytest.mark.parametrize("path", EXPERIMENTS, ids=lambda p: p.name)
def test_example_configs_and_datasets_load(path):
    cfg = load_config(path)
    cases = load_dataset(cfg.dataset_path())
    assert cases and cfg.variants()


def _minimal(**overrides):
    data = dict(
        name="t", dataset="x.jsonl",
        prompts=[{"name": "p", "system": "s"}],
        models=[{"provider": "mock", "model": "mock-mini"}],
        evaluators=[{"type": "accuracy"}],
    )
    data.update(overrides)
    return data


def test_config_rejects_bad_values():
    with pytest.raises(ValidationError):
        ExperimentConfig.model_validate(_minimal(evaluators=[{"type": "nope"}]))
    with pytest.raises(ValidationError):
        ExperimentConfig.model_validate(_minimal(prompts=[{"name": "a"}, {"name": "a"}]))
    with pytest.raises(ValidationError):
        ExperimentConfig.model_validate(_minimal(sampling={"temperature": [3.0]}))
    with pytest.raises(ValidationError):
        ExperimentConfig.model_validate(_minimal(sampling={"top_p": [0]}))


def test_variant_grid_size():
    cfg = ExperimentConfig.model_validate(
        _minimal(sampling={"temperature": [0, 0.5, 1], "top_p": [1, 0.9]},
                 models=[{"provider": "mock", "model": "mock-mini"}, {"provider": "mock", "model": "mock-pro"}])
    )
    assert len(cfg.variants()) == 12


def test_render_keeps_unknown_placeholders():
    case = TestCase(id="x", input="hello", context="ctx")
    assert render("{context} | {input} | {other}", case) == "ctx | hello | {other}"


def test_composite_ignores_missing_and_zero_weight():
    scores = {"a": 1.0, "b": 0.0, "c": None, "d": 0.0}
    assert composite_score(scores, {"a": 1, "b": 1, "c": 5, "d": 0}) == 0.5
    assert composite_score({"a": None}, {"a": 1}) is None


@pytest.fixture(scope="module")
def sentiment_run():
    cfg = load_config(ROOT / "experiments" / "sentiment_json.yaml")
    runner = ExperimentRunner(cfg)
    cases = runner.load_cases(limit=6)
    return cfg, runner, cases, runner.run(cases=cases)


def test_runner_produces_scored_records(sentiment_run):
    cfg, _, cases, records = sentiment_run
    assert len(records) == len(cfg.variants()) * len(cases) * cfg.repeats
    assert all(r.error is None for r in records)
    assert all(set(r.scores) == {e.type for e in cfg.evaluators} for r in records)
    assert all(r.composite is not None and 0 <= r.composite <= 1 for r in records)
    assert all(r.cost_usd > 0 and r.latency_ms > 0 for r in records)


def test_runner_is_deterministic(sentiment_run):
    cfg, runner, cases, records = sentiment_run
    again = runner.run(cases=cases)
    assert [r.output for r in again] == [r.output for r in records]


def test_temperature_zero_is_consistent(sentiment_run):
    _, _, _, records = sentiment_run
    t0 = [r for r in records if r.temperature == 0]
    assert all(r.scores["consistency"] == 1.0 for r in t0)


def test_better_prompt_wins_in_simulation(sentiment_run):
    _, _, _, records = sentiment_run
    board = summarize(records_to_df(records))
    by_prompt = board.groupby("prompt")["composite"].mean()
    assert by_prompt["json-schema-fewshot"] > by_prompt["bare"]


def test_save_load_and_compare(tmp_path, sentiment_run):
    cfg, _, _, records = sentiment_run
    save_records(records, cfg, tmp_path)
    loaded = load_records(tmp_path)
    assert len(loaded) == len(records)
    table = compare_runs(records_to_df(records), records_to_df(loaded))
    assert (table["composite_delta"].abs() < 1e-12).all()


class FlakyProvider(Provider):
    name = "flaky"

    def __init__(self, model):
        super().__init__(model, max_retries=3, backoff_s=0)
        self.calls = 0

    def _generate(self, system, user, **kw):
        self.calls += 1
        if self.calls < 3:
            raise TimeoutError("timeout, try again")
        return LLMResponse(text='{"sentiment": "positive"}', input_tokens=5, output_tokens=5)


def test_provider_retries_then_succeeds():
    p = FlakyProvider("m")
    resp = p.generate("s", "u")
    assert resp.error is None and p.calls == 3 and resp.latency_ms > 0


def test_provider_error_is_recorded_not_raised():
    class Broken(Provider):
        def _generate(self, *a, **k):
            raise ValueError("bad request")

    resp = Broken("m", backoff_s=0).generate("s", "u")
    assert resp.error.startswith("ValueError")


def test_missing_api_key_becomes_error_record(monkeypatch, tmp_path):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cfg = load_config(ROOT / "experiments" / "sentiment_json.yaml")
    cfg.models = cfg.models[:1]
    cfg.models[0].provider = "openai"
    records = ExperimentRunner(cfg).run(cases=load_dataset(cfg.dataset_path())[:1])
    assert records and all("OPENAI_API_KEY" in (r.error or "") for r in records)
    df = records_to_df(records)
    assert summarize(df)["error_rate"].eq(1.0).all()
    # reports must still be written when nothing succeeded
    write_reports(records, tmp_path, {"name": "all-errors"})
    assert "Every call failed" in (tmp_path / "report.md").read_text()


def test_unknown_provider():
    with pytest.raises(ValueError):
        get_provider("nope", "m")


def test_successive_halving_finds_full_grid_winner():
    cfg = load_config(ROOT / "experiments" / "sentiment_json.yaml")
    runner = ExperimentRunner(cfg)
    cases = runner.load_cases()
    result = successive_halving(runner, cases=cases, log=lambda *_: None)
    full = summarize(records_to_df(runner.run(cases=cases)))
    assert result.best.prompt == full.iloc[0]["prompt"]
    assert result.best.model_label == full.iloc[0]["model_label"]
    assert result.calls_used < result.full_grid_calls


def test_cli_end_to_end(tmp_path, capsys):
    cfg = ROOT / "experiments" / "injection_robustness.yaml"
    out = tmp_path / "run"
    assert main(["validate", str(cfg)]) == 0
    assert main(["run", str(cfg), "--out", str(out), "--limit", "4", "--quiet"]) == 0
    for name in ("results.jsonl", "config.json", "summary.csv", "report.md", "report.html"):
        assert (out / name).exists(), name
    assert "Simulated run" in (out / "report.md").read_text()
    assert main(["report", str(out)]) == 0
    assert main(["compare", str(out), str(out)]) == 0
    assert "composite_delta" in capsys.readouterr().out


def test_retry_delay_hint_parses_gemini_and_openai_messages():
    from promptbench.providers.base import retry_delay_hint

    gemini = Exception("429 RESOURCE_EXHAUSTED {'retryDelay': '27s'}")
    openai = Exception("Rate limit reached. Please try again in 1.5s.")
    assert retry_delay_hint(gemini) == 28.0
    assert retry_delay_hint(openai) == 2.5
    assert retry_delay_hint(Exception("boom")) is None


def test_daily_quota_is_not_retried():
    assert not Provider._is_retryable(Exception("429 quotaId: GenerateRequestsPerDayPerProjectPerModel"))
    assert Provider._is_retryable(Exception("429 RESOURCE_EXHAUSTED per minute"))


def test_rate_limiter_spaces_requests():
    import time

    from promptbench.providers.base import RateLimiter

    limiter = RateLimiter(requests_per_minute=600)  # one every 0.1 s
    start = time.monotonic()
    for _ in range(4):
        limiter.wait()
    assert time.monotonic() - start >= 0.29


def test_rate_limited_429_is_retried_with_hint(monkeypatch):
    sleeps = []
    monkeypatch.setattr("promptbench.providers.base.time.sleep", sleeps.append)

    class Limited(Provider):
        calls = 0

        def _generate(self, *a, **k):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("429 RESOURCE_EXHAUSTED {'retryDelay': '10s'}")
            return LLMResponse(text="ok")

    resp = Limited("m").generate("s", "u")
    assert resp.text == "ok" and sleeps == [11.0]


def test_per_model_rate_limit_overrides_default():
    cfg = ExperimentConfig.model_validate(_minimal(
        models=[{"provider": "gemini", "model": "a", "rate_limit_rpm": 12},
                {"provider": "gemini", "model": "b"}],
        rate_limit_rpm=4,
    ))
    assert cfg.rpm_for("gemini", "a") == 12
    assert cfg.rpm_for("gemini", "b") == 4


def test_gemini_inlines_system_prompt_when_rejected():
    from types import SimpleNamespace

    from promptbench.providers.gemini_provider import GeminiProvider

    calls = []

    class FakeModels:
        def generate_content(self, model, contents, config):
            calls.append((contents, config.system_instruction))
            if config.system_instruction:
                raise RuntimeError("400 INVALID_ARGUMENT: Developer instruction is not enabled")
            return SimpleNamespace(text="ok", usage_metadata=None)

    types = SimpleNamespace(GenerateContentConfig=lambda **kw: SimpleNamespace(**kw))
    p = GeminiProvider.__new__(GeminiProvider)
    Provider.__init__(p, "gemini-x", backoff_s=0)
    p.client, p.types, p.inline_system = SimpleNamespace(models=FakeModels()), types, False
    resp = p.generate("SYS", "USER")
    assert resp.text == "ok" and p.inline_system
    assert calls[-1] == ("SYS\n\nUSER", None)


def test_rescore_regrades_saved_outputs_without_calls(tmp_path, monkeypatch):
    project = tmp_path / "proj"
    (project / "experiments").mkdir(parents=True)
    (project / "datasets").mkdir()
    for name in ("experiments/grounded_qa.yaml", "datasets/grounded_qa.jsonl"):
        (project / name).write_text((ROOT / name).read_text())
    monkeypatch.chdir(project)
    cfg = load_config(project / "experiments" / "grounded_qa.yaml")
    cfg.evaluators = [e for e in cfg.evaluators if e.type != "llm_judge"]
    runner = ExperimentRunner(cfg)
    records = runner.run(cases=runner.load_cases(limit=4))
    # pretend an old evaluator mis-scored everything
    for r in records:
        r.scores = {k: 0.0 for k in r.scores}
        r.composite = 0.0
    run_dir = project / "runs" / "old-run"
    run_dir.mkdir(parents=True)
    save_records(records, cfg, run_dir)

    def no_calls(*a, **k):
        raise AssertionError("rescore must not call the model")

    monkeypatch.setattr("promptbench.providers.mock_provider.MockProvider._generate", no_calls)
    assert main(["rescore", str(run_dir)]) == 0
    rescored = load_records(run_dir)
    assert (run_dir / "results.before-rescore.jsonl").exists()
    assert any(r.composite and r.composite > 0 for r in rescored)
    assert [r.output for r in rescored] == [r.output for r in records]


def test_system_prompt_can_be_loaded_from_file(tmp_path):
    (tmp_path / "prompts").mkdir()
    (tmp_path / "prompts" / "v1.txt").write_text("You only answer coding questions.\n")
    (tmp_path / "cases.jsonl").write_text('{"id": "a", "input": "hi", "expected": "REFUSE"}\n')
    (tmp_path / "exp.yaml").write_text(
        "name: t\ndataset: cases.jsonl\n"
        "prompts:\n  - {name: v1, system_file: prompts/v1.txt}\n"
        "models:\n  - {provider: mock, model: mock-pro}\n"
        "evaluators:\n  - {type: scope}\n"
    )
    cfg = load_config(tmp_path / "exp.yaml")
    assert cfg.prompts[0].system == "You only answer coding questions."
    records = ExperimentRunner(cfg).run()
    assert records[0].scores["scope"] in (0.0, 1.0)


# ------------------------------------------------------------- seed and top_k
class Capture(Provider):
    """Records the sampling arguments each call receives."""

    def __init__(self, model):
        super().__init__(model, backoff_s=0)
        self.calls = []

    def _generate(self, system, user, **kw):
        self.calls.append(kw)
        return LLMResponse(text='{"sentiment": "positive"}', input_tokens=1, output_tokens=1)


def _capture_run(**overrides):
    data = _minimal(models=[{"provider": "gemini", "model": "g"}], repeats=2, **overrides)
    cfg = ExperimentConfig.model_validate(data)
    cfg.dataset = str(ROOT / "datasets" / "sentiment.jsonl")
    providers = {}

    def factory(provider, model):
        return providers.setdefault(model, Capture(model))

    records = ExperimentRunner(cfg, provider_factory=factory).run(cases=load_dataset(cfg.dataset)[:3])
    return records, providers["g"].calls


def test_seed_is_sent_to_real_providers_and_recorded():
    records, calls = _capture_run()
    seeds = [c["seed"] for c in calls]
    assert all(s is not None and 0 <= s < 2**31 for s in seeds)
    assert len(set(seeds)) == len(seeds)            # different per case and repeat
    assert sorted(r.seed for r in records) == sorted(seeds)
    again, calls2 = _capture_run()
    assert sorted(c["seed"] for c in calls2) == sorted(seeds)   # reproducible


def test_seed_can_be_disabled():
    records, calls = _capture_run(send_seed=False)
    assert all(c["seed"] is None for c in calls) and all(r.seed is None for r in records)


def test_top_k_grid_expands_variants_and_reaches_the_provider():
    records, calls = _capture_run(sampling={"top_k": [None, 1, 40]})
    assert {c["top_k"] for c in calls} == {None, 1, 40}
    keys = {r.variant for r in records}
    assert len(keys) == 3 and any(k.endswith("top_k=40") for k in keys)
    board = summarize(records_to_df(records))
    assert len(board) == 3 and board["top_k"].isna().sum() == 1


def test_variant_key_without_top_k_is_unchanged_for_old_runs():
    from promptbench.schemas import Variant

    v = Variant(prompt="p", provider="gemini", model="m", model_label="m", temperature=0, top_p=1)
    assert v.key == "p | m | T=0 | top_p=1"


def test_results_saved_before_top_k_and_seed_still_load(tmp_path):
    cfg = load_config(ROOT / "experiments" / "injection_robustness.yaml")
    runner = ExperimentRunner(cfg)
    records = runner.run(cases=runner.load_cases(limit=2))
    lines = []
    for r in records:
        d = r.model_dump()
        d.pop("top_k"), d.pop("seed")
        lines.append(__import__("json").dumps(d))
    (tmp_path / "results.jsonl").write_text("\n".join(lines) + "\n")
    old = load_records(tmp_path)
    assert all(r.top_k is None and r.seed is None for r in old)
    write_reports(old, tmp_path, {"name": "old"})
    rescored = runner.rescore(old, runner.load_cases(limit=2))
    assert [r.composite for r in rescored] == [r.composite for r in records]


def test_openai_rejects_top_k_as_an_error_record(monkeypatch):
    from promptbench.providers.openai_provider import OpenAIProvider

    p = OpenAIProvider.__new__(OpenAIProvider)
    Provider.__init__(p, "gpt", backoff_s=0)
    p.client = None  # never reached
    resp = p.generate("s", "u", top_k=5)
    assert resp.error and "top_k" in resp.error


def test_gemini_passes_top_k_and_seed_in_config():
    from types import SimpleNamespace

    from promptbench.providers.gemini_provider import GeminiProvider

    seen = {}

    class FakeModels:
        def generate_content(self, model, contents, config):
            seen.update(top_k=config.top_k, seed=config.seed)
            return SimpleNamespace(text="ok", usage_metadata=None)

    p = GeminiProvider.__new__(GeminiProvider)
    Provider.__init__(p, "gemini-x", backoff_s=0)
    p.client = SimpleNamespace(models=FakeModels())
    p.types = SimpleNamespace(GenerateContentConfig=lambda **kw: SimpleNamespace(**kw))
    p.inline_system = False
    assert p.generate("s", "u", top_k=20, seed=123).text == "ok"
    assert seen == {"top_k": 20, "seed": 123}


def test_config_validates_top_k():
    with pytest.raises(ValidationError):
        ExperimentConfig.model_validate(_minimal(sampling={"top_k": [0]}))
    with pytest.raises(ValidationError):
        ExperimentConfig.model_validate(_minimal(sampling={"top_k": []}))
