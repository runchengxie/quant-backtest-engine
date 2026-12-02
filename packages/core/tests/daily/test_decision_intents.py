"""Typed daily decisions exercise the live synthetic financial owner."""

from dataclasses import FrozenInstanceError, replace

import pandas as pd
import pytest
from test_decision_policy import DAYS, request

from quant_backtest_core.daily import decision_policy as decisions
from quant_backtest_core.daily.runner import run_daily


def run(actions, req=None, seen=None):
    calls = [] if seen is None else seen

    def policy(o):
        calls.append(o)
        return actions[len(calls) - 1]

    return run_daily(
        req or request(),
        decision_policy=policy,
        decision_universe=("A", "B"),
        decision_profile=decisions.DAILY_DECISION_INTENTS_PROFILE,
    )


def test_skip_preserves_holding_but_empty_rebalance_liquidates():
    # A skip accidentally translated to {} would liquidate A on the final day.
    assert hasattr(decisions, "NoRebalance"), "explicit intent contract is missing"
    buy = decisions.Rebalance({"A": 0.5})
    skipped = run([buy, decisions.NoRebalance("unchanged"), decisions.NoRebalance("unchanged")])
    liquidated = run([buy, decisions.Rebalance({}), decisions.Rebalance({})])
    assert skipped.daily.iloc[-1].invested_value == 500
    assert liquidated.daily.iloc[-1].invested_value == 0
    assert len(skipped.orders) == 1


def test_prior_owner_snapshot_is_immutable_and_does_not_claim_intraday_close():
    assert hasattr(decisions, "Rebalance"), "explicit intent contract is missing"
    seen = []
    r = request()
    prices = r.pricing.copy()
    prices.loc[prices.trade_date.eq(DAYS[2]), "close"] = 20
    run(
        [
            decisions.Rebalance({"A": 0.5}),
            decisions.NoRebalance("hold"),
            decisions.NoRebalance("hold"),
        ],
        replace(r, pricing=prices),
        seen,
    )
    assert seen[0].valuation is None
    snapshot = seen[1].valuation
    assert snapshot.completed_session == DAYS[1]
    assert snapshot.nav == 1000
    assert snapshot.marks["A"].price == 10
    assert snapshot.marks["A"].position_value == 500
    assert snapshot.marks["A"].source_session == DAYS[1]
    assert snapshot.marks["A"].source_ns is None
    assert snapshot.valuation_ns is None
    assert snapshot.close_confirmed is False
    assert snapshot.price_field == "close"
    assert snapshot.quantity_basis == "raw_share"
    assert seen[2].valuation.nav == 1500
    with pytest.raises(TypeError):
        snapshot.marks["X"] = snapshot.marks["A"]
    with pytest.raises(FrozenInstanceError):
        snapshot.marks["A"].price = 999


def test_missing_current_mark_does_not_confirm_cached_nav():
    assert hasattr(decisions, "Rebalance"), "explicit intent contract is missing"
    r = request()
    prices = r.pricing.copy()
    prices.loc[prices.trade_date.eq(DAYS[2]) & prices.symbol.eq("A"), "close"] = float("nan")
    seen = []
    run(
        [
            decisions.Rebalance({"A": 0.5}),
            decisions.NoRebalance("hold"),
            decisions.NoRebalance("hold"),
        ],
        replace(r, pricing=prices),
        seen,
    )
    valuation = seen[2].valuation
    assert valuation.nav is None
    assert valuation.status == "incomplete"
    assert valuation.marks["A"].status == "unknown"
    assert valuation.marks["A"].price is None
    assert "missing_current_price" in valuation.reasons


def test_profile_is_explicit_and_invalid_overlap_rejected():
    assert hasattr(decisions, "Rebalance"), "explicit intent contract is missing"
    with pytest.raises(ValueError, match="mapping"):
        run_daily(
            request(),
            decision_policy=lambda o: decisions.NoRebalance("hold"),
            decision_universe=("A", "B"),
        )
    with pytest.raises(ValueError, match="overlap"):
        run([decisions.Rebalance({"A": 0}, {"A"})])
    with pytest.raises(ValueError, match="intent"):
        run([{}])


def test_pending_only_buy_keeps_original_deadline_across_skip():
    assert hasattr(decisions, "Rebalance"), "explicit intent contract is missing"
    r = request()
    r = replace(r, config=replace(r.config, buy_max_days=2, zero_fill_abort_days_buy=None))
    result = run(
        [
            decisions.Rebalance({"B": 0.5}),
            decisions.NoRebalance("hold"),
            decisions.NoRebalance("hold"),
        ],
        r,
    )
    order = result.orders.iloc[0]
    assert len(result.orders) == 1
    assert order.status == "cancelled_buy_deadline"
    assert order.rebalance_date == DAYS[0].replace("-", "")
    assert order.fill_days == 0


def test_mixed_budget_counts_protected_pending_buy_not_just_shares():
    assert hasattr(decisions, "Rebalance"), "explicit intent contract is missing"
    r = request()
    r = replace(r, config=replace(r.config, buy_max_days=3, zero_fill_abort_days_buy=None))
    with pytest.raises(ValueError, match="protected.*budget"):
        run([decisions.Rebalance({"B": 0.8}), decisions.Rebalance({"A": 0.5}, {"B"})], r)


def test_mixed_protection_retains_order_and_never_resubmits():
    assert hasattr(decisions, "Rebalance"), "explicit intent contract is missing"
    r = request()
    r = replace(r, config=replace(r.config, buy_max_days=3, zero_fill_abort_days_buy=None))
    result = run(
        [
            decisions.Rebalance({"B": 0.4}),
            decisions.Rebalance({"A": 0.5}, {"B"}),
            decisions.NoRebalance("hold"),
        ],
        r,
    )
    b = result.orders.loc[result.orders.symbol.eq("B")]
    assert len(b) == 1
    assert b.iloc[0].rebalance_date == DAYS[0].replace("-", "")
    assert b.iloc[0].requested_notional == 400
    assert result.daily.iloc[-1].invested_value == 500


def test_required_completed_valuation_blocks_before_callback_and_bootstraps_explicitly():
    calls = []

    def policy(o):
        calls.append(o)
        return decisions.NoRebalance("hold")

    options = dict(
        decision_policy=policy,
        decision_universe=("A", "B"),
        decision_profile=decisions.DAILY_DECISION_INTENTS_PROFILE,
        require_completed_valuation=True,
    )
    with pytest.raises(ValueError, match="required completed-session"):
        run_daily(request(), **options)
    assert calls == []
    run_daily(request(), **options, allow_initial_cash_bootstrap=True)
    assert len(calls) == 3
    assert calls[0].valuation is None


@pytest.mark.parametrize("option", ["require_completed_valuation", "allow_initial_cash_bootstrap"])
def test_valuation_requirement_flags_are_strict_bools(option):
    with pytest.raises(ValueError, match="bool"):
        run_daily(
            request(),
            decision_policy=lambda o: decisions.NoRebalance("hold"),
            decision_universe=("A", "B"),
            decision_profile=decisions.DAILY_DECISION_INTENTS_PROFILE,
            **{option: 1},
        )


def test_missing_completed_valuation_blocks_callback_even_with_finite_owner_nav():
    r = request()
    prices = r.pricing.copy()
    prices.loc[prices.trade_date.eq(DAYS[2]) & prices.symbol.eq("A"), "close"] = float("nan")
    seen = []

    def policy(o):
        seen.append(o)
        return decisions.Rebalance({"A": 0.5}) if len(seen) == 1 else decisions.NoRebalance("hold")

    with pytest.raises(ValueError, match="required completed-session"):
        run_daily(
            replace(r, pricing=prices),
            decision_policy=policy,
            decision_universe=("A", "B"),
            decision_profile=decisions.DAILY_DECISION_INTENTS_PROFILE,
            require_completed_valuation=True,
            allow_initial_cash_bootstrap=True,
        )
    assert len(seen) == 2


def test_protected_orders_keep_identity_remaining_deadlines_and_fee_state_atomically():
    # Cancelling/recreating equal orders would change object identity or original state.
    from quant_backtest_core.daily.execution_sim import prepare_execution_tables
    from quant_backtest_core.daily.execution_sim.adjusted_nav import (
        _build_adjusted_nav_plan,
        _initial_adjusted_nav_ledger,
        _start_adjusted_nav_target_orders,
    )
    from quant_backtest_core.daily.execution_sim.models import _NavOrder

    r = request()
    quotes = r.pricing.copy()
    tables = prepare_execution_tables(quotes, r.config, price_col="close")
    positions = r.positions.copy()
    positions["rebalance_date"] = pd.to_datetime(positions.rebalance_date)
    positions["entry_date"] = pd.to_datetime(positions.entry_date)
    plan, status = _build_adjusted_nav_plan(positions, tables=tables, cost_rate=0)
    assert status is None
    ledger = _initial_adjusted_nav_ledger(r.config)
    day = tables.trade_dates[1]
    order = _NavOrder(
        tables.trade_dates[0],
        tables.trade_dates[0],
        "buy",
        "B",
        400,
        250,
        0,
        3,
        zero_fill_days=1,
        filled_notional=150,
        fill_days=1,
    )
    ledger.open_orders = [order]
    ledger.fee_group_notionals = {"original-group": 150}
    before = vars(order).copy()
    _start_adjusted_nav_target_orders(
        ledger,
        plan=plan,
        trade_date=day,
        trade_idx=1,
        nav_before_orders=1000,
        config=r.config,
        intent=decisions.Rebalance({"A": 0.5}, {"B"}),
    )
    assert ledger.open_orders[0] is order
    assert vars(order) == before
    assert ledger.fee_group_notionals == {"original-group": 150}
    assert ledger.target_cash_notional == 250
    previous = tuple(ledger.open_orders)
    with pytest.raises(ValueError, match="protected.*budget"):
        _start_adjusted_nav_target_orders(
            ledger,
            plan=plan,
            trade_date=day,
            trade_idx=1,
            nav_before_orders=1000,
            config=r.config,
            intent=decisions.Rebalance({"A": 0.9}, {"B"}),
        )
    assert tuple(ledger.open_orders) == previous
    assert ledger.order_rows == []
    assert vars(order) == before


def test_no_order_still_runs_corporate_action_and_keeps_prior_snapshot():
    from quant_backtest_core._minute.corporate_actions import CorporateAction

    r = request()
    quotes = r.pricing.copy()
    quotes["amount"] = 200.0  # Partial original buy; ex-date must cancel remaining order.
    event = CorporateAction(
        "cash-event",
        "A",
        DAYS[0].replace("-", ""),
        DAYS[1].replace("-", ""),
        DAYS[2].replace("-", ""),
        cash_per_share=1.0,
        cash_pay_date=DAYS[3].replace("-", ""),
    )
    r = replace(
        r, pricing=quotes, corporate_actions=(event,), config=replace(r.config, buy_max_days=3)
    )
    seen = []
    result = run(
        [
            decisions.Rebalance({"A": 0.5}),
            decisions.Rebalance({}, {"A"}),
            decisions.NoRebalance("hold"),
        ],
        r,
        seen,
    )
    assert seen[1].valuation.nav == 1000
    assert seen[1].valuation.cash_receivable == 0
    assert seen[2].valuation.cash_receivable == 20
    assert result.actions.stage.tolist() == ["record", "ex", "cash_payment"]
    assert result.orders.iloc[0].status == "cancelled_corporate_action"
    assert len(result.orders) == 1
    assert result.daily.iloc[-1].cash == 820


def test_v2_full_rebalance_preserves_static_financial_tables():
    r = request()
    expected = run_daily(replace(r, positions=r.positions.assign(weight=0.5)))
    actual = run([decisions.Rebalance({"A": 0.5})] * 3, r)
    for name in (
        "daily",
        "orders",
        "fills",
        "valuation_marks",
        "symbol_attribution",
        "daily_attribution",
    ):
        pd.testing.assert_frame_equal(getattr(actual, name), getattr(expected, name))


def test_v2_percent_rebalance_rejects_unknown_entry_nav_even_without_protection():
    r = request()
    quotes = r.pricing.copy()
    quotes.loc[quotes.trade_date.eq(DAYS[2]) & quotes.symbol.eq("A"), "close"] = float("nan")
    with pytest.raises(ValueError, match="complete owner valuation"):
        run(
            [
                decisions.Rebalance({"A": 0.5}),
                decisions.Rebalance({"B": 0.5}),
                decisions.NoRebalance("hold"),
            ],
            replace(r, pricing=quotes),
        )


def test_protected_pending_buy_is_in_target_cash_diagnostic():
    r = request()
    quotes = r.pricing.copy()
    quotes.loc[quotes.trade_date.eq(DAYS[2]) & quotes.symbol.eq("B"), "buy"] = True
    r = replace(r, pricing=quotes, config=replace(r.config, buy_max_days=3))
    result = run(
        [
            decisions.Rebalance({"B": 0.8}),
            decisions.Rebalance({}, {"B"}),
            decisions.NoRebalance("hold"),
        ],
        r,
    )
    assert result.daily.iloc[1].cash == 200
    assert result.daily.iloc[1].target_cash_weight == pytest.approx(0.2)


def test_unknown_protected_empty_rebalance_preserves_unprotected_order_on_failure():
    from quant_backtest_core.daily.execution_sim import prepare_execution_tables
    from quant_backtest_core.daily.execution_sim.adjusted_nav import (
        _build_adjusted_nav_plan,
        _initial_adjusted_nav_ledger,
        _start_adjusted_nav_target_orders,
    )
    from quant_backtest_core.daily.execution_sim.models import _NavOrder

    r = request()
    quotes = r.pricing.copy()
    quotes.loc[quotes.trade_date.eq(DAYS[2]) & quotes.symbol.eq("A"), "close"] = float("nan")
    tables = prepare_execution_tables(quotes, r.config, price_col="close")
    positions = r.positions.copy()
    positions["rebalance_date"] = pd.to_datetime(positions.rebalance_date)
    positions["entry_date"] = pd.to_datetime(positions.entry_date)
    plan, _ = _build_adjusted_nav_plan(positions, tables=tables, cost_rate=0)
    ledger = _initial_adjusted_nav_ledger(r.config)
    ledger.shares = {"A": 50}
    ledger.last_prices = {"A": 10}
    day = tables.trade_dates[1]
    order = _NavOrder(day, day, "buy", "B", 100, 80, 0, 3)
    ledger.open_orders = [order]
    ledger.fee_group_notionals = {"original": 20}
    before = vars(order).copy()
    with pytest.raises(ValueError, match="complete owner valuation"):
        _start_adjusted_nav_target_orders(
            ledger,
            plan=plan,
            trade_date=day,
            trade_idx=1,
            nav_before_orders=1000,
            config=r.config,
            intent=decisions.Rebalance({}, {"A"}),
        )
    assert ledger.open_orders[0] is order
    assert vars(order) == before
    assert ledger.order_rows == []
    assert ledger.target_cash_notional == 0
    assert ledger.fee_group_notionals == {"original": 20}


def test_policy_valuation_stays_distinct_and_adj_open_is_not_close():
    r = request()
    quotes = r.pricing.rename(columns={"close": "adj_open"}).copy()
    quotes["suspended"] = quotes.trade_date.eq(DAYS[2]) & quotes.symbol.eq("A")
    quotes.loc[quotes.suspended, "adj_open"] = float("nan")
    layout = replace(
        r.layout,
        price_col="adj_open",
        mark_price_col="adj_open",
        quantity_unit="adjusted_share",
        price_unit="CNY/adjusted_share",
    )
    config = replace(
        r.config,
        valuation_policy="suspended_last_quote",
        valuation_suspension_col="suspended",
        valuation_max_stale_sessions=1,
    )
    seen = []
    run(
        [
            decisions.Rebalance({"A": 0.5}),
            decisions.NoRebalance("hold"),
            decisions.NoRebalance("hold"),
        ],
        replace(r, pricing=quotes, layout=layout, config=config, price_basis="adjusted"),
        seen,
    )
    valuation = seen[2].valuation
    assert valuation.nav == 1000
    assert valuation.status == "policy_valued"
    assert valuation.price_field == "adj_open"
    assert valuation.quantity_basis == "adjusted_share"
    assert valuation.close_confirmed is False
    assert valuation.marks["A"].status == "policy_valued"
    assert valuation.marks["A"].source_session == DAYS[1]
    assert valuation.marks["A"].quote_age_sessions == 1
    assert valuation.marks["A"].source_ns is None


def test_result_audits_explicit_skip_separately_from_empty_rebalance():
    result = run(
        [
            decisions.Rebalance({"A": 0.5}),
            decisions.NoRebalance("no_change"),
            decisions.Rebalance({}),
        ]
    )
    history = result.summary["decision_policy"]["decisions"]
    assert [record["action"] for record in history] == ["rebalance", "no_rebalance", "rebalance"]
    assert history[1]["reason_code"] == "no_change"
    assert history[1]["rebalance_date"] == DAYS[1]


def test_public_planning_rejection_retains_immutable_native_entry_actions():
    from quant_backtest_core._minute.corporate_actions import CorporateAction

    r = request()
    quotes = r.pricing.copy()
    quotes["amount"] = 200.0
    event = CorporateAction(
        "cash-event",
        "A",
        DAYS[0].replace("-", ""),
        DAYS[1].replace("-", ""),
        DAYS[2].replace("-", ""),
        cash_per_share=1.0,
        cash_pay_date=DAYS[3].replace("-", ""),
    )
    r = replace(
        r, pricing=quotes, corporate_actions=(event,), config=replace(r.config, buy_max_days=3)
    )
    with pytest.raises(ValueError) as failure:
        run([decisions.Rebalance({"A": 0.6, "B": 0.4}), decisions.Rebalance({"A": 0.9}, {"B"})], r)
    error = failure.value
    assert hasattr(error, "context"), "planning failure lost native entry trace"
    context = error.context
    assert context.reason_code == "protected_budget_exceeded"
    assert context.stage == "entry_planning"
    assert context.entry_date == DAYS[2]
    assert context.account_complete is False
    assert context.cash == 800
    assert dict(context.shares) == {"A": 20}
    assert [row["stage"] for row in context.corporate_actions] == ["ex"]
    assert [row["status"] for row in context.native_order_cancellations] == [
        "cancelled_corporate_action"
    ]
    assert context.native_order_cancellations[0]["symbol"] == "A"
    with pytest.raises(FrozenInstanceError):
        context.account_complete = True
    with pytest.raises(TypeError):
        context.shares["A"] = 999
    with pytest.raises(TypeError):
        context.corporate_actions[0]["stage"] = "invented"
