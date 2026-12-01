"""Synthetic native-ledger feedback; no reconstructed or mocked account state."""

from dataclasses import replace

import pandas as pd
import pytest
from quant_backtest_engine.product.types import ClockSet

from quant_backtest_core.daily.contracts import (
    DailyInputLayout,
    DailyReplayRequest,
    ExecutionCalendar,
)
from quant_backtest_core.daily.execution_sim.config import ExecutionSimConfig
from quant_backtest_core.daily.runner import run_daily

DAYS = ("2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08")


def ns(day, hour):
    return str(pd.Timestamp(f"{day} {hour}:00", tz="Asia/Shanghai").value)


def request():
    positions = pd.DataFrame(
        [
            dict(rebalance_date=d, entry_date=e, symbol="A", weight=0.0)
            for d, e in zip(DAYS, DAYS[1:])
        ]
    )
    prices = pd.DataFrame(
        [
            dict(
                trade_date=d, symbol=s, close=10.0, amount=1e9, buy=(s != "B"), sell=(d != DAYS[2])
            )
            for d in DAYS[1:]
            for s in ("A", "B")
        ]
    )
    return DailyReplayRequest(
        positions,
        prices,
        ExecutionCalendar.from_dates("Asia/Shanghai", DAYS),
        {
            d: ClockSet(
                ns(d, "15"), ns(d, "15"), ns(d, "15"), ns(e, "10"), None, None, ns(DAYS[-1], "16")
            )
            for d, e in zip(DAYS, DAYS[1:])
        },
        ExecutionSimConfig(
            enabled=True, portfolio_value=1000.0, liquidity_cols=("amount",), participation_rate=1.0
        ),
        "adjusted",
        "raw",
        (),
        layout=DailyInputLayout(
            "close",
            "close",
            None,
            "buy",
            "sell",
            "CNY",
            "raw_share",
            "CNY/raw_share",
            {"amount": "CNY"},
        ),
        decision_timing={},
    )


def test_native_failed_buy_and_failed_sell_feedback_is_immutable_and_prior_session():
    seen = []

    def policy(observation):
        seen.append(observation)
        with pytest.raises(TypeError):
            observation.shares["A"] = 9999
        assert not hasattr(observation, "pricing")
        assert not hasattr(observation, "marks")
        return ({"A": 0.5, "B": 0.5}, {}, {"A": 1.0})[len(seen) - 1]

    result = run_daily(request(), decision_policy=policy, decision_universe=("A", "B"))
    assert len(seen) == 3
    assert seen[0].completed_session is None
    assert dict(seen[0].shares) == {}
    assert seen[1].completed_session == DAYS[1]
    assert dict(seen[1].shares) == {"A": 50.0}  # B buy failed.
    assert seen[1].cash == 500.0
    assert seen[2].completed_session == DAYS[2]
    assert dict(seen[2].shares) == {"A": 50.0}  # Sell failed, real residual retained.
    assert seen[2].sellable_shares is None  # Not inferred from yesterday's T+1 limit.
    assert result.daily.iloc[-1].invested_value == 1000.0


@pytest.mark.parametrize(
    "weights", [{"A": -1}, {"A": float("nan")}, {"A": 1.1}, {"X": 0.5}, {"A": True}]
)
def test_reject_invalid_policy_targets(weights):
    with pytest.raises(ValueError):
        run_daily(
            request(), decision_policy=lambda observation: weights, decision_universe=("A", "B")
        )


def test_static_equivalent_targets_preserve_every_financial_table():
    r = request()
    static = replace(r, positions=r.positions.assign(weight=0.5))
    expected = run_daily(static)
    actual = run_daily(
        r, decision_policy=lambda observation: {"A": 0.5}, decision_universe=("A", "B")
    )
    for name in (
        "daily",
        "orders",
        "fills",
        "valuation_marks",
        "symbol_attribution",
        "daily_attribution",
    ):
        pd.testing.assert_frame_equal(getattr(actual, name), getattr(expected, name))


def test_policy_cannot_observe_future_quotes():
    first, second = [], []
    r = request()
    changed = r.pricing.copy()
    changed.loc[changed.trade_date.eq(DAYS[-1]), "close"] = 999.0

    def run(req, seen):
        def policy(observation):
            seen.append((observation.completed_session, dict(observation.shares), observation.cash))
            return {"A": 0.5}

        run_daily(req, decision_policy=policy, decision_universe=("A", "B"))

    run(r, first)
    run(replace(r, pricing=changed), second)
    assert first == second


def test_same_session_and_unsupported_modes_rejected_before_policy():
    r = request()
    for mode in ("ideal", "capacity", "sequenced"):
        with pytest.raises(ValueError, match="adjusted"):
            run_daily(
                replace(r, mode=mode), decision_policy=lambda o: {}, decision_universe=("A", "B")
            )
    clocks = dict(r.decision_clocks)
    clocks[DAYS[0]] = replace(
        clocks[DAYS[0]],
        information_ns=ns(DAYS[0], "14"),
        available_ns=ns(DAYS[0], "14"),
        decision_ns=ns(DAYS[0], "14"),
    )
    with pytest.raises(ValueError, match="close"):
        run_daily(
            replace(r, decision_clocks=clocks),
            decision_policy=lambda o: {},
            decision_universe=("A", "B"),
        )


def test_dated_fees_cover_full_policy_universe_before_callback():
    from quant_backtest_core.daily.dated_fees import (
        DatedFeeSchedule,
        DatedTradeFeeModel,
        FeeSchedulePeriod,
    )

    fee = DatedTradeFeeModel(
        DatedFeeSchedule(
            (
                FeeSchedulePeriod(
                    "2026-01-01",
                    "2026-02-01",
                    "SYNTHETIC",
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                ),
            )
        ),
        {"A": "SYNTHETIC"},
    )
    calls = []
    with pytest.raises(ValueError, match="missing market mapping"):
        run_daily(
            replace(request(), fee_model=fee),
            decision_policy=lambda o: calls.append(o) or {},
            decision_universe=("A", "B"),
        )
    assert calls == []


def test_suspended_residual_remains_actual_holding_after_exit_target():
    r = request()
    quotes = r.pricing.copy()
    quotes["tradable"] = ~quotes.trade_date.eq(DAYS[2])
    seen = []

    def policy(o):
        seen.append(o)
        return {"A": 1.0} if len(seen) == 1 else {}

    result = run_daily(
        replace(r, pricing=quotes, layout=replace(r.layout, tradable_col="tradable")),
        decision_policy=policy,
        decision_universe=("A", "B"),
    )
    assert dict(seen[2].shares) == {"A": 100.0}
    assert result.daily.iloc[-1].invested_value == 0
    assert any(o.side == "sell" and o.symbol == "A" for o in seen[2].pending_orders)


def test_policy_profile_rejects_non_shanghai_calendar_at_binding():
    from quant_backtest_core.daily.decision_policy import _bind_daily_policy

    r = request()
    r = replace(r, calendar=ExecutionCalendar.from_dates("Asia/Tokyo", DAYS))
    with pytest.raises(ValueError, match="Asia/Shanghai"):
        _bind_daily_policy(r, lambda o: {}, ("A", "B"))


def test_native_policy_can_buy_and_sell_universe_symbol_absent_from_static_schedule():
    r = request()
    assert set(r.positions.symbol) == {"A"}
    quotes = r.pricing.assign(buy=True, sell=True)
    seen = []

    def policy(observation):
        seen.append(observation)
        return {"B": 1.0} if len(seen) == 1 else {}

    result = run_daily(
        replace(r, pricing=quotes), decision_policy=policy, decision_universe=("A", "B")
    )
    assert dict(seen[1].shares) == {"B": 100.0}
    assert dict(seen[2].shares) == {}
    assert result.fills.symbol.tolist() == ["B", "B"]
    assert result.fills.side.tolist() == ["buy", "sell"]
    assert result.fills.filled_notional.tolist() == [1000.0, 1000.0]
    assert result.summary["decision_policy"]["profile"] == (
        "local-asia-shanghai-regular-prior-close.v1"
    )


@pytest.mark.parametrize("weight", [True, False])
def test_numpy_boolean_policy_weights_rejected(weight):
    import numpy as np

    with pytest.raises(ValueError, match="invalid weight"):
        run_daily(
            request(),
            decision_policy=lambda o: {"A": np.bool_(weight)},
            decision_universe=("A", "B"),
        )
