"""Synthetic observations of raw-share sells, never a replacement financial owner."""

from dataclasses import asdict, replace

import numpy as np
import pandas as pd
import pytest
from test_daily_independence import request

from quant_backtest_core.daily.execution_sim import (
    ExecutionSimConfig,
    build_execution_sim_config,
    describe_execution_sim_config,
    simulate_capacity_execution,
    simulate_execution_adjusted_nav,
)
from quant_backtest_core.daily.execution_sim.models import _ExecutionTables, _MarketRules, _NavOrder
from quant_backtest_core.daily.execution_sim.orders_nav import _execute_nav_sell_orders_for_day
from quant_backtest_core.daily.execution_sim.sell_attempts import SellAttemptRecorder
from quant_backtest_core.daily.runner import run_daily


def execute(
    *,
    held=300,
    requested=300,
    capacity=10000,
    available=None,
    price=10.0,
    sell=True,
    lot=100,
    listing=None,
    limit_down=False,
    recorder=None,
    fee_model=None,
):
    day = pd.Timestamp("2020-01-02")
    prices = pd.DataFrame({"AAA": [price]}, index=[day])
    gate = pd.DataFrame({"AAA": [sell]}, index=[day])
    status = None if listing is None else pd.DataFrame({"AAA": [listing]}, index=[day])
    limits = pd.DataFrame({"AAA": [limit_down]}, index=[day])
    tables = _ExecutionTables(
        [day],
        {day: 0},
        prices,
        None,
        gate,
        {"amount": pd.DataFrame({"AAA": [capacity * 10]}, index=[day])},
        limit_down_table=limits,
        listing_status_table=status,
    )
    config = ExecutionSimConfig(
        enabled=True,
        participation_rate=1,
        liquidity_cols=("amount",),
        sell_round_lot=lot,
        enforce_t1=available is not None,
        enforce_listing_status=listing is not None,
        enforce_price_limits=limit_down,
    )
    rules = _MarketRules.from_config(
        config, limit_up_table=limits, limit_down_table=limits, listing_status_table=status
    )
    order = _NavOrder(
        day,
        day,
        "sell",
        "AAA",
        requested * 10,
        requested * 10,
        0,
        2,
        requested_quantity=requested,
        remaining_quantity=requested,
    )
    shares, cash, fills = {"AAA": held}, {"cash": 0.0}, []
    _execute_nav_sell_orders_for_day(
        open_orders=[order],
        shares=shares,
        cash_ref=cash,
        trade_date=day,
        trade_idx=0,
        tables=tables,
        config=config,
        cost_rate=0,
        trade_fee_model=fee_model,
        slippage_model=None,
        fill_rows=fills,
        fee_group_notionals={},
        market_rules=rules,
        t1_available=None if available is None else {"AAA": available},
        sell_attempts=recorder,
    )
    return shares, cash, asdict(order), fills


@pytest.mark.parametrize(
    ("kwargs", "reason", "filled"),
    [
        ({}, "filled", 300),
        ({"capacity": 150}, "filled", 100),
        ({"requested": 50}, "zero_after_lot_quantization", 0),
        ({"available": 0}, "zero_pre_lot_quantity", 0),
        ({"sell": False}, "zero_capacity", 0),
        ({"capacity": 0}, "zero_capacity", 0),
        ({"price": np.nan}, "missing_execution_price", 0),
        ({"listing": "suspended"}, "listing_not_tradable", 0),
        ({"limit_down": True}, "limit_down_gate", 0),
        ({"held": 50, "requested": 50}, "filled", 50),
        ({"available": 99.9999999}, "zero_after_lot_quantization", 0),
    ],
)
def test_branch_observations_do_not_change_financial_state(kwargs, reason, filled):
    off = execute(**kwargs)
    recorder = SellAttemptRecorder()
    on = execute(**kwargs, recorder=recorder)
    assert on == off
    row = recorder.frame().iloc[0]
    assert row.reason_code == reason
    assert row.actual_fill_quantity == filled
    assert row.reservation_status == "unsupported" and pd.isna(row.reserved_shares)
    if reason in {"missing_execution_price", "listing_not_tradable", "limit_down_gate"}:
        assert pd.isna(row.pre_lot_quantity) and pd.isna(row.capacity_quantity)
    if reason == "missing_execution_price":
        assert pd.isna(row.observed_execution_price)
    assert row.outcome == ("filled" if filled else "not_filled")


def test_keys_are_run_local_and_attempts_are_ordered():
    first, second = SellAttemptRecorder(), SellAttemptRecorder()
    execute(capacity=0, recorder=first)
    execute(capacity=0, recorder=first)
    execute(capacity=0, recorder=second)
    a, b = first.frame(), second.frame()
    assert a.order_key.nunique() == 1
    assert a.attempt_key.nunique() == 2
    assert a.attempt_ordinal.tolist() == [1, 2]
    assert a.attempt_key.iloc[0] == b.attempt_key.iloc[0]  # requires outer run identity


def test_public_result_disabled_empty_and_full_account_exact_parity():
    off_request = request()
    off = run_daily(off_request)
    on = run_daily(
        replace(off_request, config=replace(off_request.config, record_sell_attempts=True))
    )
    assert off.sell_attempts is None
    assert on.sell_attempts.reason_code.tolist() == ["zero_capacity"]
    for name in (
        "daily",
        "orders",
        "fills",
        "actions",
        "holdings",
        "valuation_marks",
        "position_snapshots",
        "symbol_attribution",
        "daily_attribution",
    ):
        a, b = getattr(off, name), getattr(on, name)
        if a is None:
            assert b is None
        else:
            pd.testing.assert_frame_equal(a, b, check_exact=True)
    a, b = dict(off.summary), dict(on.summary)
    b.pop("sell_attempt_diagnostics")
    b["config"] = dict(b["config"])
    b["config"].pop("record_sell_attempts")
    assert a == b
    only_buy = replace(
        off_request,
        positions=off_request.positions.iloc[:1],
        decision_clocks={"2020-01-02": off_request.decision_clocks["2020-01-02"]},
    )
    empty = run_daily(replace(only_buy, config=replace(only_buy.config, record_sell_attempts=True)))
    assert empty.sell_attempts.empty
    assert empty.sell_attempts.dtypes.to_dict() == SellAttemptRecorder().frame().dtypes.to_dict()


@pytest.mark.parametrize(
    "mode,basis",
    [("ideal", "raw"), ("capacity", "raw"), ("sequenced", "raw"), ("adjusted", "adjusted")],
)
def test_unsupported_request_rejected_before_dispatch(mode, basis):
    r = request(mode)
    with pytest.raises(ValueError, match="record_sell_attempts"):
        run_daily(
            replace(
                r,
                price_basis=basis,
                layout=replace(
                    r.layout, quantity_unit=f"{basis}_share", price_unit=f"CNY/{basis}_share"
                ),
                config=replace(r.config, record_sell_attempts=True),
            )
        )


@pytest.mark.parametrize("basis", [None, "adjusted"])
def test_direct_simulator_requires_explicit_raw_basis(basis):
    with pytest.raises(ValueError, match="record_sell_attempts"):
        simulate_execution_adjusted_nav(
            None,
            None,
            ExecutionSimConfig(enabled=True, record_sell_attempts=True),
            price_col="open",
            price_basis=basis,
        )


def test_direct_capacity_rejects_diagnostics():
    with pytest.raises(ValueError, match="record_sell_attempts"):
        simulate_capacity_execution(
            None,
            None,
            ExecutionSimConfig(enabled=True, record_sell_attempts=True),
            price_col="open",
        )


@pytest.mark.parametrize("value", [1, 0, "true", None])
def test_flag_is_strict_bool(value):
    for construct in (
        lambda: ExecutionSimConfig(record_sell_attempts=value),
        lambda: build_execution_sim_config({"enabled": True, "record_sell_attempts": value}),
    ):
        with pytest.raises(ValueError, match="record_sell_attempts"):
            construct()


def test_flag_roundtrip_and_disabled_empty_result():
    c = ExecutionSimConfig(enabled=True, record_sell_attempts=True)
    assert build_execution_sim_config(describe_execution_sim_config(c)) == c
    assert "record_sell_attempts" not in describe_execution_sim_config(
        ExecutionSimConfig(enabled=True)
    )
    result = simulate_execution_adjusted_nav(None, None, c, price_col="open", price_basis="raw")
    assert result.sell_attempts.empty


def test_completed_order_is_not_a_zero_fill_attempt():
    recorder = SellAttemptRecorder()
    execute(requested=0, recorder=recorder)
    assert recorder.frame().empty


def test_fee_noncommit_and_tiny_notional_are_observed_without_repricing():
    from test_dated_execution_fees import _model, _period

    fee = _model(replace(_period(), minimum_commission=5000.0))
    for kwargs, reason in [
        ({"fee_model": fee}, "fee_cash_not_committed"),
        ({"price": 1e-12}, "below_notional_threshold"),
    ]:
        recorder = SellAttemptRecorder()
        assert execute(**kwargs) == execute(**kwargs, recorder=recorder)
        row = recorder.frame().iloc[0]
        assert row.reason_code == reason
        assert row.actual_fill_quantity == 0 and row.filled_notional == 0
        assert row.post_lot_quantity == 300


def test_native_exception_is_not_swallowed_or_reported_as_complete_trace():
    recorder = SellAttemptRecorder()
    with pytest.raises(ValueError, match="integral.*holding"):
        execute(held=250.5, requested=250.5, recorder=recorder)
    assert recorder.frame().empty


@pytest.mark.parametrize("kind", ["full", "partial", "missing_price"])
def test_native_account_multiple_symbols_keys_and_bitwise_financial_parity(kind):
    r = request()
    extra = r.positions.iloc[[0]].copy()
    extra["symbol"] = "C"
    positions = pd.concat([r.positions, extra], ignore_index=True)
    positions.loc[positions.entry_date == "2020-01-03", "weight"] = 0.5
    prices = r.pricing.copy()
    copied = prices[prices.symbol == "A"].copy()
    copied["symbol"] = "C"
    prices = pd.concat([prices, copied], ignore_index=True)
    prices["sell"] = True
    if kind == "partial":
        prices.loc[
            (prices.trade_date == "2020-01-07") & prices.symbol.isin(["A", "C"]), "amount"
        ] = 1500
    if kind == "missing_price":
        prices.loc[
            (prices.trade_date == "2020-01-07") & prices.symbol.isin(["A", "C"]), "close"
        ] = np.nan
    r = replace(
        r,
        positions=positions,
        pricing=prices,
        config=replace(
            r.config, portfolio_value=6000, round_lot=100, sell_round_lot=100, enforce_t1=True
        ),
    )
    off = run_daily(r, retain_daily_positions=True)
    on = run_daily(
        replace(r, config=replace(r.config, record_sell_attempts=True)), retain_daily_positions=True
    )
    assert on.sell_attempts.order_key.nunique() == 2
    assert on.sell_attempts.attempt_key.nunique() == 2
    for field in (
        "daily",
        "orders",
        "fills",
        "actions",
        "holdings",
        "valuation_marks",
        "position_snapshots",
        "symbol_attribution",
        "daily_attribution",
    ):
        a, b = getattr(off, field), getattr(on, field)
        if a is None:
            assert b is None
            continue
        pd.testing.assert_frame_equal(a, b, check_exact=True)
        for col in a.select_dtypes(include="float64"):
            assert a[col].to_numpy().tobytes() == b[col].to_numpy().tobytes()
    second = run_daily(
        replace(r, config=replace(r.config, record_sell_attempts=True)), retain_daily_positions=True
    )
    pd.testing.assert_frame_equal(on.sell_attempts, second.sell_attempts, check_exact=True)


def test_existing_positional_constructors_keep_their_original_field_order():
    from dataclasses import fields

    from quant_backtest_core.daily.execution_sim.results import ExecutionAdjustedNavResult

    original_config_defaults = [
        f.default for f in fields(ExecutionSimConfig) if f.name != "record_sell_attempts"
    ]
    config = ExecutionSimConfig(*original_config_defaults)
    assert config.valuation_policy == "current_mark_only"
    assert config.record_sell_attempts is False
    frame, snapshots = pd.DataFrame(), pd.DataFrame({"shares": [1.0]})
    result = ExecutionAdjustedNavResult(
        {}, frame, frame, frame, None, None, None, None, None, snapshots
    )
    assert result.position_snapshots is snapshots
    assert result.sell_attempts is None


def test_award_account_parity_and_consecutive_rebalance_order_keys():
    from test_execution_corporate_actions import SESSIONS, positions, prices, run
    from test_stock_allocations import award, stock_action

    config = ExecutionSimConfig(
        enabled=True,
        portfolio_value=1010,
        participation_rate=1,
        liquidity_cols=("amount",),
        enforce_t1=True,
        sell_round_lot=100,
    )
    kwargs = dict(
        targets=positions((SESSIONS[0], "AAA", 1), (SESSIONS[4], "AAA", 0)),
        quotes=prices((10, 10 / 1.45, 10 / 1.45, 10 / 1.45, 10 / 1.45)),
        stock_allocations=(award(),),
        account_ref="synthetic-account",
    )
    off = run([stock_action()], config=config, **kwargs)
    on = run([stock_action()], config=replace(config, record_sell_attempts=True), **kwargs)
    for name in (
        "daily",
        "fills",
        "orders",
        "actions",
        "holdings",
        "valuation_marks",
        "symbol_attribution",
        "daily_attribution",
    ):
        pd.testing.assert_frame_equal(getattr(off, name), getattr(on, name), check_exact=True)
    assert on.sell_attempts.actual_fill_quantity.tolist() == [146.0]
    targets = positions(
        (SESSIONS[0], "AAA", 1),
        (SESSIONS[1], "BBB", 1),
        (SESSIONS[2], "AAA", 1),
        (SESSIONS[3], "BBB", 1),
    )
    result = run(
        [],
        targets=targets,
        quotes=prices((10, 10, 10, 10, 10)),
        config=replace(config, portfolio_value=1000, record_sell_attempts=True),
    )
    assert result.sell_attempts.order_key.nunique() == 3
    assert result.sell_attempts.attempt_key.nunique() == len(result.sell_attempts)
    assert result.sell_attempts.query("symbol == 'AAA'").order_key.nunique() == 2


def test_diagnostic_annotations_resolve_in_the_installed_daily_graph():
    from typing import get_type_hints

    from quant_backtest_core.daily.execution_sim.models import _AdjustedNavLedger

    assert get_type_hints(_AdjustedNavLedger)["sell_attempts"] is not None
    assert get_type_hints(SellAttemptRecorder.begin)["order"] is not None
