"""Paired experiment oracles use the installed single financial owner."""

import json
from dataclasses import replace
from decimal import Decimal

import pytest
from quant_backtest_engine.product import PolicyRef
from test_session_scenarios import CashRule, session_fixture


def matrix(tmp_path, reverse=False):
    from quant_backtest_core.scenarios.experiments import (
        ExecutionCondition,
        PolicyVariant,
        build_experiment,
    )

    a, context = session_fixture(tmp_path, "market-a", "100")
    b, _ = session_fixture(tmp_path, "market-b", "1000")
    markets = {"a": a, "b": b}
    executions = [
        ExecutionCondition("normal", {}),
        ExecutionCondition("thin", {"config": {"participation_rate": "0.1"}}),
    ]
    ref = PolicyRef("cash-rule", "v1", "cash-rule.v1", {})
    policies = [PolicyVariant("trade", ref), PolicyVariant("cash", ref)]
    if reverse:
        markets = dict(reversed(list(markets.items())))
        executions.reverse()
        policies.reverse()
    return build_experiment(
        markets, executions, policies, seed=17, experiment_id="synthetic-pair"
    ), context


class HoldCash(CashRule):
    def decide(self, observation, market):
        self.calls += 1
        return {"A": "0"}


def factories(seen=None):
    def trade(trial):
        if seen is not None:
            seen.append(trial)
        return CashRule()

    return {"trade": trade, "cash": lambda trial: HoldCash()}


def test_matrix_identities_and_external_streams_are_order_independent(tmp_path):
    plan, _ = matrix(tmp_path)
    reversed_plan, _ = matrix(tmp_path, reverse=True)
    assert plan.plan_id == reversed_plan.plan_id
    assert [c.cell_id for c in plan.cells] == [c.cell_id for c in reversed_plan.cells]
    assert len(plan.cells) == 8
    for market in ("a", "b"):
        cells = [c for c in plan.cells if c.market_key == market]
        assert len({c.trial.market_stream.stream_id for c in cells}) == 1
        for execution in ("normal", "thin"):
            pair = [c for c in cells if c.execution_key == execution]
            assert (
                pair[0].trial.execution_stream.stream_id == pair[1].trial.execution_stream.stream_id
            )
            assert pair[0].trial.policy_stream.stream_id != pair[1].trial.policy_stream.stream_id
            assert pair[0].case.identity.seed == pair[1].case.identity.seed


def test_experiment_executes_full_matrix_and_records_plan_before_factories(tmp_path):
    from quant_backtest_core.scenarios.experiments import run_experiment

    plan, context = matrix(tmp_path)
    seen = []
    initial = factories(seen)

    original = initial["trade"]

    def checked(trial):
        assert (context.output_root / "experiment-plan.json").is_file()
        return original(trial)

    initial["trade"] = checked
    run = run_experiment(plan, context=context, policy_factories=initial)
    assert len(run.attempts) == 8
    assert all(a.status == "completed" for a in run.attempts)
    assert len(seen) == 4
    assert len({id(x) for x in seen}) == 4
    recorded = json.loads((context.output_root / "experiment-result.json").read_bytes())
    assert recorded["plan_id"] == plan.plan_id
    assert len(recorded["attempts"]) == 8
    assert (
        json.loads((context.output_root / "experiment-plan.json").read_bytes())["plan_id"]
        == plan.plan_id
    )


def test_paired_analysis_includes_execution_contrasts_and_interactions(tmp_path):
    from quant_backtest_core.scenarios.analysis import analyze_experiment
    from quant_backtest_core.scenarios.experiments import run_experiment

    plan, context = matrix(tmp_path)
    run = run_experiment(plan, context=context, policy_factories=factories())
    report = analyze_experiment(
        run, baseline_policy="cash", baseline_execution="normal", metrics=("filled_notional",)
    )
    assert report["attempted"] == 8 and report["completed"] == 8
    assert report["failure_rate"] == "0"
    absolute = next(
        group
        for group in report["absolute_groups"]
        if (group["policy_key"], group["execution_key"]) == ("trade", "thin")
    )
    assert absolute["metrics"]["filled_notional"]["mean"] == "550"
    assert absolute["metrics"]["filled_notional"]["p05"] == "145"
    policy = report["policy_comparisons"][0]
    assert policy["candidate"] == "trade" and policy["eligible_pairs"] == 4
    assert policy["paired"] == 4 and policy["market_count"] == 2
    assert policy["metrics"]["filled_notional"]["mean"] == "775"
    execution = report["execution_comparisons"][0]
    assert execution["candidate"] == "thin" and execution["paired"] == 4
    assert execution["metrics"]["filled_notional"]["mean"] == "-225"
    interaction = report["interactions"][0]
    assert interaction["eligible_pairs"] == 2 and interaction["paired"] == 2
    assert interaction["metrics"]["filled_notional"]["mean"] == "-450"
    assert "descriptive" in report["inference"]
    assert "independent" in report["inference"]


def test_failed_cells_and_missing_metrics_are_not_silently_selected_out(tmp_path):
    from quant_backtest_core.scenarios.analysis import analyze_experiment
    from quant_backtest_core.scenarios.experiments import run_experiment

    plan, context = matrix(tmp_path)
    fs = factories()
    fs["trade"] = lambda trial: CashRule(fail=trial.market_key == "a")
    run = run_experiment(plan, context=context, policy_factories=fs)
    report = analyze_experiment(run, baseline_policy="cash", metrics=("terminal_nav",))
    assert report["attempted"] == 8 and report["failed"] == 2
    assert report["failure_rate"] == "0.25"
    comparison = report["policy_comparisons"][0]
    assert comparison["eligible_pairs"] == 4 and comparison["paired"] == 2
    assert comparison["excluded_failed"] == 2
    assert comparison["market_count"] == 1


def test_admission_survives_cancellation_and_output_roots_cannot_be_reused(tmp_path):
    from quant_backtest_core.scenarios.experiments import run_experiment

    plan, context = matrix(tmp_path)

    def cancel(trial):
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        run_experiment(plan, context=context, policy_factories={"cash": cancel, "trade": cancel})
    assert (context.output_root / "experiment-plan.json").is_file()
    assert (
        json.loads((context.output_root / "experiment-interrupted.json").read_bytes())["error_type"]
        == "KeyboardInterrupt"
    )
    with pytest.raises((ValueError, FileExistsError)):
        run_experiment(plan, context=context, policy_factories=factories())


def test_matrix_rejects_conflicting_or_unsupported_conditions(tmp_path):
    from quant_backtest_core.scenarios.experiments import (
        ExecutionCondition,
        PolicyVariant,
        build_experiment,
    )

    case, _ = session_fixture(tmp_path)
    ref = PolicyRef("cash-rule", "v1", "cash-rule.v1", {})
    with pytest.raises(ValueError):
        build_experiment(
            {"a": case},
            [ExecutionCondition("same", {}), ExecutionCondition("same", {})],
            [PolicyVariant("p", ref)],
            seed=1,
            experiment_id="x",
        )
    with pytest.raises(ValueError):
        ExecutionCondition("bad", {"initial_account": {"cash": "1"}})
    with pytest.raises(ValueError):
        build_experiment(
            {}, [ExecutionCondition("e", {})], [PolicyVariant("p", ref)], seed=1, experiment_id="x"
        )


def test_exact_metrics_and_flow_adjusted_daily_drawdown(tmp_path):
    from quant_backtest_engine.product import EvidenceTable

    from quant_backtest_core.scenarios import run_session_scenarios
    from quant_backtest_core.scenarios.analysis import result_metrics

    case, context = session_fixture(tmp_path)
    result = run_session_scenarios(
        [case], context=context, policy_factory=lambda identity: CashRule()
    )[0].result
    rows = (
        {"nav": "110", "cumulative_return": "0.1"},
        {"nav": "198", "cumulative_return": "-0.01"},
    )
    tables = tuple(
        EvidenceTable(t.name, "available", rows, None)
        if t.name == "daily"
        else EvidenceTable(t.name, "available", ({"amount": "100"},), None)
        if t.name == "capital_flows"
        else t
        for t in result.tables
    )
    altered = replace(result, tables=tables)
    metrics = result_metrics(altered, initial_cash="100")
    assert metrics["terminal_nav"] == "198"
    assert metrics["total_return"] == "-0.01"
    assert Decimal(metrics["daily_max_drawdown"]) == Decimal("0.1")
    # A capital injection is not investment performance when owner adjustments are absent.
    missing = tuple(replace(t, rows=({"nav": "198"},)) if t.name == "daily" else t for t in tables)
    assert (
        result_metrics(replace(result, tables=missing), initial_cash="100")["total_return"] is None
    )


def test_monetary_metrics_preserve_digits_beyond_default_decimal_context(tmp_path):
    from quant_backtest_engine.product import EvidenceTable

    from quant_backtest_core.scenarios import run_session_scenarios
    from quant_backtest_core.scenarios.analysis import result_metrics

    case, context = session_fixture(tmp_path)
    result = run_session_scenarios(
        [case], context=context, policy_factory=lambda identity: CashRule()
    )[0].result
    base = "1" + "0" * 65
    amount = base + ".123456789"
    rows = {
        "daily": ({"nav": amount},),
        "fills": ({"gross_amount": amount, "transaction_cost": "0.01"},),
        "reports": ({"order_id": "x", "quantity": base + ".02", "filled_quantity": base + ".01"},),
    }
    tables = tuple(
        EvidenceTable(t.name, "available", rows[t.name], None) if t.name in rows else t
        for t in result.tables
    )
    metrics = result_metrics(replace(result, tables=tables), initial_cash="1")
    assert metrics["terminal_nav"] == amount
    assert metrics["filled_notional"] == amount
    assert metrics["unfilled_submitted_quantity"] == "0.01"


def test_completed_but_unknown_nav_counts_as_a_missing_metric_not_a_failed_path(tmp_path):
    from quant_backtest_engine.product import EvidenceTable

    from quant_backtest_core.scenarios.analysis import analyze_experiment
    from quant_backtest_core.scenarios.experiments import run_experiment

    plan, context = matrix(tmp_path)
    run = run_experiment(plan, context=context, policy_factories=factories())
    attempts = list(run.attempts)
    index = next(
        i
        for i, cell in enumerate(plan.cells)
        if (cell.market_key, cell.execution_key, cell.policy_key) == ("a", "normal", "trade")
    )
    result = attempts[index].result
    tables = tuple(
        EvidenceTable(t.name, "available", ({"nav": None},), None) if t.name == "daily" else t
        for t in result.tables
    )
    attempts[index] = replace(attempts[index], result=replace(result, tables=tables))
    report = analyze_experiment(
        replace(run, attempts=tuple(attempts)), baseline_policy="cash", metrics=("terminal_nav",)
    )
    comparison = report["policy_comparisons"][0]
    assert comparison["paired"] == 4 and comparison["excluded_failed"] == 0
    assert comparison["metrics"]["terminal_nav"]["n"] == 3
    assert comparison["metrics"]["terminal_nav"]["excluded_missing"] == 1


@pytest.mark.parametrize("change", ["trial_axes", "external_stream", "missing_cell"])
def test_plan_rejects_false_trial_axes_policy_specific_shocks_and_incomplete_grid(tmp_path, change):
    from quant_backtest_core.scenarios.experiments import _plan_id
    from quant_backtest_core.scenarios.random_streams import RandomStream

    plan, _ = matrix(tmp_path)
    cells = list(plan.cells)
    if change == "trial_axes":
        cells[0] = replace(cells[0], trial=replace(cells[0].trial, policy_key="false-policy"))
        identity = plan.plan_id  # These fields previously escaped the content domain.
    elif change == "external_stream":
        cells[0] = replace(
            cells[0],
            trial=replace(
                cells[0].trial,
                execution_stream=RandomStream(
                    plan.seed,
                    (
                        plan.experiment_id,
                        "execution",
                        cells[0].market_key,
                        cells[0].execution_key,
                        cells[0].policy_key,
                    ),
                ),
            ),
        )
        identity = _plan_id(plan.experiment_id, plan.seed, tuple(cells))
    else:
        cells.pop()
        identity = _plan_id(plan.experiment_id, plan.seed, tuple(cells))
    with pytest.raises(ValueError):
        replace(plan, cells=tuple(cells), plan_id=identity)
