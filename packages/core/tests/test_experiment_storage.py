"""Stored experiments can be analyzed without recreating policy objects."""

import json

import pytest
from test_experiments import factories, matrix


def test_saved_experiment_roundtrips_for_offline_analysis_and_rejects_corruption(tmp_path):
    from quant_backtest_core.scenarios.analysis import analyze_experiment
    from quant_backtest_core.scenarios.experiments import run_experiment
    from quant_backtest_core.scenarios.storage import load_experiment

    plan, context = matrix(tmp_path)
    run = run_experiment(plan, context=context, policy_factories=factories())
    loaded = load_experiment(context.output_root)
    assert loaded.plan.plan_id == run.plan.plan_id
    assert analyze_experiment(
        loaded, baseline_policy="cash", baseline_execution="normal"
    ) == analyze_experiment(run, baseline_policy="cash", baseline_execution="normal")
    path = context.output_root / "experiment-result.json"
    foreign = tmp_path / "aliased-result.json"
    path.rename(foreign)
    path.symlink_to(foreign)
    with pytest.raises(ValueError, match="symlink"):
        load_experiment(context.output_root)
    path.unlink()
    foreign.rename(path)
    result = json.loads(path.read_bytes())
    result["plan_id"] = "0" * 64
    path.write_text(json.dumps(result))
    with pytest.raises(ValueError):
        load_experiment(context.output_root)
