"""Explicit sleeve budgets exercise the existing actual financial owner."""

from dataclasses import replace

import pandas as pd
import pytest
from test_decision_policy import DAYS, request

from quant_backtest_core.daily.decision_intents import (
    NoRebalance,
    PartialCapitalRebalance,
    Rebalance,
)
from quant_backtest_core.daily.decision_policy import (
    DAILY_DECISION_INTENTS_PROFILE,
    DAILY_DECISION_PROFILE,
    DAILY_PARTIAL_CAPITAL_PROFILE,
)
from quant_backtest_core.daily.partial_capital import (
    PartialCapitalProjectionError,
    partial_capital_state_from_observation,
    project_partial_capital,
)
from quant_backtest_core.daily.runner import run_daily


def req(*, missing=(2,), recover=12.0, third=False):
    r = request()
    quotes = r.pricing.assign(buy=True, sell=True).copy()
    quotes.loc[
        quotes.symbol.eq("A") & quotes.trade_date.isin([DAYS[i] for i in missing]), "close"
    ] = float("nan")
    quotes.loc[quotes.symbol.eq("A") & quotes.trade_date.eq(DAYS[3]), "close"] = recover
    if third:
        quotes = pd.concat(
            [quotes, quotes.loc[quotes.symbol.eq("B")].assign(symbol="C")], ignore_index=True
        )
    return replace(
        r,
        pricing=quotes,
        price_basis="adjusted",
        layout=replace(r.layout, quantity_unit="adjusted_share", price_unit="CNY/adjusted_share"),
    )


def run(intents, r=None, *, seen=None, profile=DAILY_PARTIAL_CAPITAL_PROFILE, failure="raise"):
    r = r or req()
    observations = [] if seen is None else seen

    def policy(obs):
        observations.append(obs)
        return intents[len(observations) - 1]

    return run_daily(
        r,
        decision_policy=policy,
        decision_universe=tuple(sorted(set(r.pricing.symbol))),
        decision_profile=profile,
        planning_failure_policy=failure,
        retain_daily_positions=True,
    )


def partial(weights=None, protected=frozenset({"A"})):
    return PartialCapitalRebalance(
        {"B": 0.5} if weights is None else weights, frozenset({"A"}), protected
    )


def test_partial_budget_trades_included_holdings_retains_exclusion_and_unknown_full_nav():
    seen = []
    result = run([Rebalance({"A": 0.4, "B": 0.4}), partial(), partial({"B": 1.0})], seen=seen)
    assert result.daily.cash.tolist() == [200.0, 300.0, 0.0]
    assert result.daily.portfolio_value.tolist() == [1000.0, 1000.0, 1080.0]
    assert result.position_snapshots.query("symbol == 'A'").shares.tolist() == [40.0] * 3
    assert result.position_snapshots.query("symbol == 'B'").shares.tolist() == [40.0, 30.0, 60.0]
    assert result.valuation_marks.endpoint_complete.tolist() == [True, False, True]
    assert result.summary["execution_summary"]["cumulative_return"] is None
    assert seen[0].corporate_actions_present is False
    state = partial_capital_state_from_observation(seen[2], price_field="close")
    assert state.current_prices.get("A") is None
    assert (
        project_partial_capital(
            state, excluded_capital_symbols=frozenset({"A"}), no_order_symbols=frozenset({"A"})
        ).capital
        == 600
    )
    audit = result.summary["partial_capital"]
    assert audit["planned_rebalance_count"] == 2 and audit["skipped_rebalance_count"] == 0
    assert [row["capital"] for row in audit["records"]] == [600.0, 600.0]
    assert [row["actual_outcome"] for row in audit["records"]] == ["planned", "planned"]
    assert audit["records"][0]["excluded_quantities"] == {"A": 40.0}
    assert audit["records"][0]["rebalance_date"] == DAYS[1]
    assert audit["records"][0]["entry_date"] == DAYS[2]
    assert audit["records"][0]["full_account_complete"] is False
    assert (
        result.summary["decision_policy"]["decisions"][1]["action"] == "partial_capital_rebalance"
    )


def test_excluded_quote_recovery_and_future_perturbation_do_not_change_sleeve_orders():
    intents = [Rebalance({"A": 0.4, "B": 0.4}), partial(), partial({"B": 1.0})]
    old = run(intents)
    later = run(intents, req(recover=999.0))
    pd.testing.assert_frame_equal(old.orders, later.orders)
    pd.testing.assert_frame_equal(old.fills, later.fills)
    pd.testing.assert_frame_equal(old.daily.iloc[:2], later.daily.iloc[:2])
    assert later.summary["partial_capital"]["records"][-1]["capital"] == 600


def test_new_profile_ordinary_intents_keep_old_financial_behavior_and_default_v2_no_audit():
    intents = [Rebalance({"A": 0.4, "B": 0.4}), NoRebalance("hold"), Rebalance({"B": 0.5})]
    r = req(missing=(), recover=10.0)
    old = run(intents, r, profile=DAILY_DECISION_INTENTS_PROFILE)
    new = run(intents, r)
    for name in ("daily", "orders", "fills", "valuation_marks", "position_snapshots"):
        pd.testing.assert_frame_equal(getattr(old, name), getattr(new, name))
    assert old.summary["execution_summary"] == new.summary["execution_summary"]
    assert "partial_capital" not in old.summary
    assert new.summary["partial_capital"]["records"] == []


@pytest.mark.parametrize("profile", [DAILY_DECISION_PROFILE, DAILY_DECISION_INTENTS_PROFILE])
def test_old_profiles_reject_new_partial_intent(profile):
    with pytest.raises(ValueError):
        run([partial()], req(missing=()), profile=profile)


def test_included_protected_value_is_reserved_once_without_subtracting_excluded_cache():
    result = run(
        [
            Rebalance({"A": 0.4, "B": 0.4}),
            partial({"C": 0.3}, frozenset({"A", "B"})),
            NoRebalance("hold"),
        ],
        req(third=True),
    )
    assert result.daily.iloc[1].cash == 20
    assert result.daily.iloc[1].target_cash_weight == pytest.approx(0.02)
    audit = result.summary["partial_capital"]["records"][0]
    assert (
        audit["capital"] == 600
        and audit["protected_current_value"] == 400
        and audit["protected_buy_obligations"] == 0
    )
    assert result.position_snapshots.query("symbol == 'A'").shares.tolist() == [40.0] * 3


def test_protected_budget_failure_is_not_accepted_and_can_use_existing_explicit_skip():
    result = run(
        [
            Rebalance({"A": 0.4, "B": 0.4}),
            partial({"C": 0.5}, frozenset({"A", "B"})),
            NoRebalance("hold"),
        ],
        req(third=True),
        failure="skip_rebalance",
    )
    row = result.summary["partial_capital"]["records"][0]
    assert row["capital"] == 600 and row["actual_outcome"] == "skip_rebalance"
    assert row["reason_code"] == "protected_budget_exceeded"
    assert result.summary["partial_capital"]["planned_rebalance_count"] == 0
    assert result.fills.symbol.tolist() == ["A", "B"]


def test_included_protected_pending_buy_reserves_once_and_natural_order_continues():
    r = req()
    quotes = r.pricing.copy()
    quotes.loc[quotes.symbol.eq("B") & quotes.trade_date.eq(DAYS[1]), "amount"] = 200.0
    quotes.loc[quotes.symbol.eq("B") & quotes.trade_date.eq(DAYS[2]), "amount"] = 100.0
    result = run(
        [Rebalance({"A": 0.4, "B": 0.4}), partial({}, frozenset({"A", "B"})), NoRebalance("hold")],
        replace(r, pricing=quotes),
    )
    row = result.summary["partial_capital"]["records"][0]
    assert (
        row["capital"] == 600
        and row["protected_current_value"] == 200
        and row["protected_buy_obligations"] == 200
    )
    assert len(result.orders) == 2
    assert result.position_snapshots.query("symbol == 'B'").shares.tolist() == [20.0, 30.0, 40.0]


def test_pending_excluded_buy_is_fatal_before_strategy_or_natural_entry_mutation():
    r = req()
    quotes = r.pricing.copy()
    quotes.loc[quotes.symbol.eq("A") & quotes.trade_date.eq(DAYS[1]), "amount"] = 200.0
    with pytest.raises(PartialCapitalProjectionError) as caught:
        run(
            [Rebalance({"A": 0.4, "B": 0.4}), partial()],
            replace(r, pricing=quotes),
            failure="skip_rebalance",
        )
    assert caught.value.reason_code == "pending_excluded_order"


def test_pending_excluded_sell_is_fatal_even_when_recovery_has_a_price():
    r = req(missing=())
    quotes = r.pricing.copy()
    quotes.loc[quotes.symbol.eq("A") & quotes.trade_date.eq(DAYS[2]), "sell"] = False
    with pytest.raises(PartialCapitalProjectionError) as caught:
        run(
            [Rebalance({"A": 0.4, "B": 0.4}), Rebalance({"B": 0.4}), partial()],
            replace(r, pricing=quotes),
            failure="skip_rebalance",
        )
    assert caught.value.reason_code == "pending_excluded_order"


def test_new_entry_gap_outside_frozen_exclusion_skips_with_real_context_without_expanding_e():
    r = req(missing=())
    quotes = r.pricing.copy()
    quotes.loc[quotes.symbol.eq("B") & quotes.trade_date.eq(DAYS[2]), "close"] = float("nan")
    result = run(
        [Rebalance({"A": 0.4, "B": 0.4}), partial(), NoRebalance("hold")],
        replace(r, pricing=quotes),
        failure="skip_rebalance",
    )
    assert result.daily.cash.tolist() == [200.0] * 3
    assert (
        result.summary["planning_failures"]["records"][0]["reason_code"]
        == "incomplete_entry_valuation"
    )
    row = result.summary["partial_capital"]["records"][0]
    assert (
        row["actual_outcome"] == "skip_rebalance" and row["reason_code"] == "missing_current_mark"
    )
    assert row["excluded_quantities"] == {"A": 40.0} and row["capital"] is None
    assert result.valuation_marks.endpoint_complete.tolist() == [True, False, True]


@pytest.mark.parametrize(
    "change",
    [
        lambda r: replace(
            r,
            price_basis="raw",
            layout=replace(r.layout, quantity_unit="raw_share", price_unit="CNY/raw_share"),
        ),
        lambda r: replace(
            r,
            pricing=r.pricing.assign(suspended=True),
            config=replace(
                r.config,
                valuation_policy="suspended_last_quote",
                valuation_suspension_col="suspended",
                valuation_max_stale_sessions=2,
            ),
        ),
        lambda r: corporate_action_request(r),
    ],
)
def test_unsupported_scope_rejects_before_owner_and_is_not_recoverable(change):
    with pytest.raises(PartialCapitalProjectionError) as caught:
        run([Rebalance({"A": 0.4})], change(req()), failure="skip_rebalance")
    assert caught.value.reason_code == "unsupported_basis"


def corporate_action_request(r):
    from quant_backtest_core.daily.execution_sim import CorporateAction

    event = CorporateAction(
        "synthetic", "A", DAYS[0], DAYS[1], DAYS[2], cash_per_share=0.1, cash_pay_date=DAYS[3]
    )
    return replace(
        r,
        price_basis="raw",
        layout=replace(r.layout, quantity_unit="raw_share", price_unit="CNY/raw_share"),
        corporate_actions=(event,),
    )


def test_partial_orders_reuse_native_fee_and_cash_accounting():
    from quant_backtest_core.daily.execution import DetailedTradeFeeModel

    fees = DetailedTradeFeeModel(
        buy_commission_bps=0,
        sell_commission_bps=0,
        sell_stamp_duty_bps=0,
        transfer_fee_bps=0,
        buy_slippage_bps=0,
        sell_slippage_bps=0,
        min_commission=5,
    )
    result = run(
        [Rebalance({"A": 0.4, "B": 0.4}), partial(), partial({"B": 1.0})],
        replace(req(recover=10.0), fee_model=fees),
    )
    assert result.daily.transaction_cost.sum() == 20
    assert result.daily.iloc[-1].portfolio_value == pytest.approx(980.0)
    assert result.daily.iloc[-1].cash == pytest.approx(0.0)
    assert result.position_snapshots.query("symbol == 'A'").shares.tolist() == [40.0] * 3
    assert result.position_snapshots.query("symbol == 'B'").shares.iloc[-1] == pytest.approx(58.0)
    assert (
        result.daily.cash + result.daily.invested_value
    ).tolist() == result.daily.portfolio_value.tolist()
    assert result.fills.cost_commission.sum() == result.daily.transaction_cost.sum()


def test_new_profile_without_callback_is_rejected_before_static_owner():
    with pytest.raises(ValueError, match="daily policy"):
        run_daily(req(), decision_profile=DAILY_PARTIAL_CAPITAL_PROFILE)


def test_lower_level_policy_cannot_return_partial_without_explicit_native_profile():
    from quant_backtest_core.daily.execution_sim import simulate_execution_adjusted_nav

    r = req(missing=())
    intents = iter([Rebalance({"A": 0.4, "B": 0.4}), partial(), NoRebalance("hold")])
    with pytest.raises(ValueError, match="partial.*profile"):
        simulate_execution_adjusted_nav(
            r.positions,
            r.pricing,
            r.config,
            price_col="close",
            price_basis="adjusted",
            _owner_policy=lambda ledger, day: next(intents),
            _valuation_metadata=("close", "adjusted_share", "adjusted", "CNY"),
        )
