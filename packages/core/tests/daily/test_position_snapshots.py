"""Completed native owner holdings, without reconstructing fills or certifying cache."""

import pandas as pd
import pytest

from quant_backtest_core.daily.execution_sim import (
    ExecutionSimConfig,
    simulate_execution_adjusted_nav,
)

DAYS = ["20260105", "20260106", "20260107", "20260108"]


def replay(*, retain=False, future=12.0):
    positions = pd.DataFrame(
        [
            dict(rebalance_date=DAYS[0], entry_date=DAYS[0], symbol=s, weight=0.5)
            for s in ("AAA", "BBB")
        ]
    )
    pricing = pd.DataFrame(
        [
            dict(
                trade_date=d,
                symbol=s,
                mark=(10.0 if s == "BBB" or i < 2 else float("nan") if i == 2 else future),
                amount=10000.0,
            )
            for i, d in enumerate(DAYS)
            for s in ("AAA", "BBB")
        ]
    )
    return simulate_execution_adjusted_nav(
        positions,
        pricing,
        ExecutionSimConfig(
            enabled=True,
            portfolio_value=1000,
            participation_rate=1,
            liquidity_cols=("amount",),
            enforce_t1=True,
        ),
        price_col="mark",
        price_basis="adjusted",
        retain_daily_positions=retain,
        _valuation_metadata=("mark", "adjusted_share", "adjusted", "CNY"),
    )


def test_completed_owner_snapshots_distinguish_current_unknown_cache_and_recovery():
    result = replay(retain=True)
    a = result.position_snapshots.query("symbol == 'AAA'").reset_index(drop=True)
    assert a.shares.tolist() == [50.0] * 4
    assert a.mark_status.tolist() == ["current", "current", "unknown", "current"]
    assert a.numeric_mark.tolist() == [10.0, 10.0, 10.0, 12.0]
    assert a.numeric_held_value.tolist() == [500.0, 500.0, 500.0, 600.0]
    assert pd.isna(a.current_mark.iloc[2]) and pd.isna(a.strict_held_value.iloc[2])
    assert a.endpoint_complete.tolist() == [True, True, False, True]
    assert a.numeric_quote_date.tolist() == ["2026-01-05", "2026-01-06", "2026-01-06", "2026-01-08"]
    assert a.numeric_quote_age_sessions.tolist() == [0, 0, 1, 0]
    assert a.sellable_shares.isna().all()  # no inferred completed T+1 balance
    assert set(a.quantity_basis) == {"adjusted_share"}
    assert set(a.currency) == {"CNY"}
    totals = result.position_snapshots.groupby("trade_date").numeric_held_value.sum()
    assert totals.tolist() == result.daily.invested_value.tolist()


def test_snapshot_opt_in_preserves_default_financial_outputs_and_future_causality():
    default, observed = replay(), replay(retain=True)
    assert default.position_snapshots is None
    assert default.summary == observed.summary
    for field in (
        "daily",
        "orders",
        "fills",
        "valuation_marks",
        "symbol_attribution",
        "daily_attribution",
    ):
        pd.testing.assert_frame_equal(getattr(default, field), getattr(observed, field))
    assert observed.holdings is None and observed.actions is None
    later = replay(retain=True, future=999.0)
    pd.testing.assert_frame_equal(
        observed.position_snapshots.query("trade_date < '20260108'"),
        later.position_snapshots.query("trade_date < '20260108'"),
    )


def test_snapshot_flag_is_strict_boolean():
    with pytest.raises(ValueError, match="retain_daily_positions"):
        replay(retain=1)


def test_empty_run_retains_snapshot_schema_without_sentinel():
    result = simulate_execution_adjusted_nav(
        pd.DataFrame(),
        pd.DataFrame(),
        ExecutionSimConfig(enabled=True),
        price_col="mark",
        retain_daily_positions=True,
    )
    assert result.position_snapshots is not None
    assert result.position_snapshots.empty
    assert {"shares", "mark_status", "numeric_mark", "currency"} <= set(result.position_snapshots)


def test_runner_forwards_metadata_and_existing_suspension_policy_only():
    from test_suspension_valuation import replay as suspension_request

    from quant_backtest_core.daily.runner import run_daily

    result = run_daily(suspension_request(), retain_daily_positions=True)
    row = result.position_snapshots.iloc[1]
    assert row.mark_status == "policy_valued"
    assert row.strict_held_value == 1000
    assert row.endpoint_complete
    assert row.numeric_quote_age_sessions == 1
    assert row.quantity_basis == "adjusted_share" and row.currency == "CNY"


@pytest.mark.parametrize("mode", ["ideal", "capacity", "sequenced"])
def test_snapshot_runner_rejects_unimplemented_paths(mode):
    from test_held_position_marks import request

    from quant_backtest_core.daily.runner import run_daily

    with pytest.raises(ValueError, match="retain_daily_positions requires adjusted"):
        run_daily(request(mode), retain_daily_positions=True)


def test_raw_corporate_action_holdings_remain_unchanged():
    from test_execution_corporate_actions import action, run

    old = run([action()])
    new = run([action()], retain_daily_positions=True)
    for field in ("daily", "orders", "fills", "actions", "holdings", "valuation_marks"):
        pd.testing.assert_frame_equal(getattr(old, field), getattr(new, field))
    assert old.summary == new.summary
    assert new.position_snapshots.stock_receivable_shares.sum() == 0
    assert new.position_snapshots.cash_receivable.tolist() == [0.0, 100.0, 100.0, 0.0, 0.0]


def test_sold_position_retains_actual_owner_cache_source_for_cash_rights():
    from test_execution_corporate_actions import SESSIONS, action, positions, prices, run

    result = run(
        [action()],
        targets=positions((SESSIONS[0], "AAA", 1), (SESSIONS[1], "__CASH__", 0)),
        quotes=prices((10, 9, float("nan"), 9, 9)),
        retain_daily_positions=True,
    )
    row = result.position_snapshots.query("trade_date == '20260909'").iloc[0]
    assert row.shares == 0 and row.cash_receivable == 100
    assert row.numeric_mark == 9
    assert row.numeric_quote_date == "2026-09-08"
    assert row.numeric_quote_age_sessions == 1


def test_cash_right_only_current_quote_does_not_relabel_unmodified_owner_cache():
    from test_execution_corporate_actions import SESSIONS, action, positions, prices, run

    result = run(
        [action(cash_pay_date=SESSIONS[4])],
        targets=positions((SESSIONS[0], "AAA", 1), (SESSIONS[1], "__CASH__", 0)),
        quotes=prices((10, 9, 11, float("nan"), 9)),
        retain_daily_positions=True,
    )
    row = result.position_snapshots.query("trade_date == '20260910'").iloc[0]
    assert row.shares == 0 and row.cash_receivable == 100
    assert row.numeric_mark == 9
    assert row.numeric_quote_date == "2026-09-08"
    assert row.numeric_quote_age_sessions == 2
