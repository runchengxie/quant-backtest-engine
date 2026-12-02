"""Opt-in entry-planning skips preserve the one live financial owner."""

from dataclasses import replace

import pandas as pd
import pytest
from test_decision_policy import DAYS, request

from quant_backtest_core.daily.decision_policy import (
    DAILY_DECISION_INTENTS_PROFILE,
    NoRebalance,
    Rebalance,
)
from quant_backtest_core.daily.runner import run_daily


def replay(req, intents, *, policy="skip_rebalance", seen=None):
    observations = [] if seen is None else seen

    def decide(observation):
        observations.append(observation)
        return intents[len(observations) - 1]

    return run_daily(
        req,
        decision_policy=decide,
        decision_universe=("A", "B"),
        decision_profile=DAILY_DECISION_INTENTS_PROFILE,
        planning_failure_policy=policy,
    )


def missing_quote_request():
    req = request()
    quotes = req.pricing.copy()
    quotes.loc[quotes.trade_date.eq(DAYS[2]) & quotes.symbol.eq("A"), "close"] = float("nan")
    return replace(req, pricing=quotes)


def test_opt_in_skip_continues_to_quote_recovery_without_certifying_unknown_nav():
    seen = []
    result = replay(
        missing_quote_request(),
        [Rebalance({"A": 0.5}), Rebalance({"B": 0.5}), NoRebalance("hold")],
        seen=seen,
    )
    assert result.daily.trade_date.tolist() == [d.replace("-", "") for d in DAYS[1:]]
    assert result.fills.symbol.tolist() == ["A"]
    assert result.daily.iloc[-1].invested_value == 500
    assert seen[1].valuation.nav == 1000  # Complete D state, failure is at D+1.
    assert seen[2].valuation.nav is None
    assert result.valuation_marks.endpoint_complete.tolist() == [True, False, True]
    assert result.summary["execution_summary"]["valuation_complete"] is False
    assert result.summary["planning_failures"] == {
        "policy": "skip_rebalance",
        "skipped_rebalance_count": 1,
        "records": [
            {
                "actual_outcome": "skip_rebalance",
                "reason_code": "incomplete_entry_valuation",
                "entry_date": DAYS[2],
                "strategy_order_actions_changed": False,
                "native_continued": True,
            }
        ],
    }
    assert result.summary["decision_policy"]["decisions"][1]["action"] == "rebalance"


def test_default_and_explicit_raise_keep_original_failure_context():
    from quant_backtest_core.daily.decision_intents import DailyPlanningRejected

    for explicit in (False, True):
        actions = iter([Rebalance({"A": 0.5}), Rebalance({"B": 0.5})])
        with pytest.raises(DailyPlanningRejected) as failure:
            run_daily(
                missing_quote_request(),
                decision_policy=lambda _: next(actions),
                decision_universe=("A", "B"),
                decision_profile=DAILY_DECISION_INTENTS_PROFILE,
                **({"planning_failure_policy": "raise"} if explicit else {}),
            )
        assert failure.value.context.reason_code == "incomplete_entry_valuation"
        assert failure.value.context.account_complete is False


def test_skip_protected_budget_retains_native_cancellations_and_later_cash_payment():
    from quant_backtest_core._minute.corporate_actions import CorporateAction

    req = request()
    quotes = req.pricing.assign(amount=200.0)
    event = CorporateAction(
        "cash-event",
        "A",
        DAYS[0].replace("-", ""),
        DAYS[1].replace("-", ""),
        DAYS[2].replace("-", ""),
        cash_per_share=1.0,
        cash_pay_date=DAYS[3].replace("-", ""),
    )
    req = replace(
        req, pricing=quotes, corporate_actions=(event,), config=replace(req.config, buy_max_days=3)
    )
    result = replay(
        req, [Rebalance({"A": 0.6, "B": 0.4}), Rebalance({"A": 0.9}, {"B"}), NoRebalance("hold")]
    )
    assert result.actions.stage.tolist() == ["record", "ex", "cash_payment"]
    assert result.orders.loc[result.orders.symbol.eq("A"), "status"].tolist() == [
        "cancelled_corporate_action"
    ]
    assert result.orders.loc[result.orders.symbol.eq("B"), "rebalance_date"].tolist() == [
        DAYS[0].replace("-", "")
    ]
    assert result.daily.iloc[-1].cash == 820
    assert (
        result.summary["planning_failures"]["records"][0]["reason_code"]
        == "protected_budget_exceeded"
    )


def test_entry_price_does_not_change_prior_decision_observation():
    req = missing_quote_request()
    other = request()
    actions = [Rebalance({"A": 0.5}), Rebalance({"B": 0.5}), NoRebalance("hold")]
    first, second = [], []
    replay(req, actions, seen=first)
    replay(other, actions, seen=second)
    assert first[:2] == second[:2]


@pytest.mark.parametrize("value", [None, True, "continue", 1])
def test_unknown_policy_rejected_before_callback(value):
    seen = []
    with pytest.raises(ValueError, match="planning_failure_policy"):
        replay(request(), [NoRebalance("hold")] * 3, policy=value, seen=seen)
    assert seen == []


@pytest.mark.parametrize("profile", [None, "daily-local-policy-v1"])
def test_skip_requires_native_v2_policy_before_owner_processing(profile):
    seen = []
    options = (
        {}
        if profile is None
        else {
            "decision_policy": lambda o: seen.append(o),
            "decision_universe": ("A", "B"),
            "decision_profile": profile,
        }
    )
    with pytest.raises(ValueError, match="planning_failure_policy"):
        run_daily(request(), planning_failure_policy="skip_rebalance", **options)
    assert seen == []


def test_default_raise_and_opt_in_without_failures_preserve_financial_tables():
    req = request()
    actions = [Rebalance({"A": 0.5})] * 3
    default = replay(req, actions, policy="raise")
    skipped = replay(req, actions)
    static = run_daily(replace(req, positions=req.positions.assign(weight=0.5)))
    assert "planning_failures" not in default.summary
    assert "planning_failures" not in static.summary
    for name in (
        "daily",
        "orders",
        "fills",
        "valuation_marks",
        "symbol_attribution",
        "daily_attribution",
    ):
        pd.testing.assert_frame_equal(getattr(default, name), getattr(skipped, name))
        pd.testing.assert_frame_equal(getattr(default, name), getattr(static, name))


def test_skip_keeps_pending_object_deadline_and_fee_state_while_natural_fill_runs():
    from quant_backtest_core.daily.execution import DetailedTradeFeeModel
    from quant_backtest_core.daily.execution_sim import prepare_execution_tables
    from quant_backtest_core.daily.execution_sim.adjusted_nav import (
        _build_adjusted_nav_plan,
        _initial_adjusted_nav_ledger,
        _process_adjusted_nav_trade_day,
    )
    from quant_backtest_core.daily.execution_sim.models import _NavOrder

    req = missing_quote_request()
    req = replace(req, config=replace(req.config, enforce_t1=True))
    quotes = req.pricing.assign(amount=20.0)
    quotes.loc[quotes.trade_date.eq(DAYS[2]) & quotes.symbol.eq("B"), "buy"] = True
    tables = prepare_execution_tables(
        quotes, req.config, price_col="close", buy_tradable_col="buy", sell_tradable_col="sell"
    )
    positions = req.positions.copy()
    for column in ("rebalance_date", "entry_date"):
        positions[column] = pd.to_datetime(positions[column])
    plan, status = _build_adjusted_nav_plan(positions, tables=tables, cost_rate=0)
    assert status is None
    ledger = _initial_adjusted_nav_ledger(req.config)
    ledger.shares = {"A": 50.0}
    ledger.cash = 500.0
    ledger.last_prices = {"A": 10.0}
    order = _NavOrder(pd.Timestamp(DAYS[0]), pd.Timestamp(DAYS[1]), "buy", "B", 100.0, 100.0, 0, 3)
    ledger.open_orders = [order]
    ledger.fee_group_notionals = {"original": 150.0}
    fees = DetailedTradeFeeModel(
        buy_commission_bps=0,
        sell_commission_bps=0,
        sell_stamp_duty_bps=0,
        transfer_fee_bps=0,
        buy_slippage_bps=0,
        sell_slippage_bps=0,
        min_commission=5,
    )
    audit = []
    _process_adjusted_nav_trade_day(
        ledger,
        plan=plan,
        trade_idx=1,
        config=req.config,
        trade_fee_model=fees,
        decision=Rebalance({"A": 0.5}),
        planning_failure_policy="skip_rebalance",
        planning_failures=audit,
    )
    assert ledger.open_orders[0] is order
    assert (order.start_idx, order.max_days, order.remaining_notional) == (0, 3, 80.0)
    assert (order.filled_notional, order.fill_days) == (20.0, 1)
    assert ledger.cash == 475.0  # Natural B fill20 + exactly one commission5.
    assert ledger.shares == {"A": 50.0, "B": 2.0}
    assert ledger.t1_available.get("B", 0) == 0
    assert ledger.fee_group_notionals == {"original": 150.0}
    _process_adjusted_nav_trade_day(
        ledger,
        plan=plan,
        trade_idx=2,
        config=req.config,
        trade_fee_model=fees,
        decision=NoRebalance("hold"),
        planning_failure_policy="skip_rebalance",
        planning_failures=audit,
    )
    assert ledger.open_orders == []
    assert ledger.order_rows[0]["status"] == "cancelled_buy_deadline"
    assert ledger.order_rows[0]["rebalance_date"] == DAYS[0].replace("-", "")
    assert ledger.cash == 475.0
    assert len(audit) == 1


def test_unknown_owner_planning_reason_is_never_consumed(monkeypatch):
    from quant_backtest_core.daily.decision_intents import DailyPlanningRejected
    from quant_backtest_core.daily.execution_sim import adjusted_nav

    def unknown(*args, **kwargs):
        raise adjusted_nav._PlanningBlocked("unknown_future_reason", "unhandled planning reason")

    monkeypatch.setattr(adjusted_nav, "_start_adjusted_nav_target_orders", unknown)
    with pytest.raises(DailyPlanningRejected) as failure:
        replay(request(), [Rebalance({"A": 0.5})] * 3)
    assert failure.value.context.reason_code == "unknown_future_reason"
