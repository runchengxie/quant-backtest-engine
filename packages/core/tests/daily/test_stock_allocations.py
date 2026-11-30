"""Synthetic account-specific awards; no claim of historical source admission."""

from dataclasses import replace

import pandas as pd
import pytest
from test_execution_corporate_actions import SESSIONS, action, positions, prices, run

from quant_backtest_core.daily.execution_sim import ExecutionSimConfig
from quant_backtest_core.daily.stock_allocations import StockAllocation


def award(**changes):
    return StockAllocation(
        **(
            {
                "event_id": "dividend",
                "symbol": "AAA",
                "account_ref": "synthetic-account",
                "record_shares": 101,
                "allocated_shares": 45,
                "available_date": SESSIONS[1],
                "effective_date": SESSIONS[1],
                "source_ref": "synthetic:award-1",
                "source_sha256": "a" * 64,
            }
            | changes
        )
    )


def stock_action(**changes):
    return action(
        **(
            {"cash_per_share": 0, "stock_per_share": 0.45, "stock_tradable_date": SESSIONS[3]}
            | changes
        )
    )


def replay(allocation, **changes):
    return run(
        [stock_action()],
        quotes=prices((10, 10 / 1.45, 10 / 1.45, 10 / 1.45, 10 / 1.45)),
        config=ExecutionSimConfig(
            enabled=True,
            portfolio_value=1010,
            participation_rate=1,
            liquidity_cols=("amount",),
            enforce_t1=True,
            sell_round_lot=100,
        ),
        stock_allocations=(allocation,),
        account_ref="synthetic-account",
        **changes,
    )


@pytest.mark.parametrize("quantity", [45, 46])
def test_award_is_single_integer_release_then_legal_odd_lot_exit(quantity):
    allocation = award(allocated_shares=quantity)
    result = replay(allocation, targets=positions((SESSIONS[0], "AAA", 1), (SESSIONS[4], "AAA", 0)))
    assert result.holdings.shares.tolist() == [101, 101, 101, 101 + quantity]
    assert result.holdings.stock_receivable_shares.tolist() == [0, quantity, quantity, 0]
    assert result.actions.stage.tolist() == ["record", "ex", "stock_release"]
    assert result.actions.theoretical_stock_shares.tolist() == pytest.approx([45.45] * 3)
    assert result.actions.allocated_stock_shares.iloc[1:].tolist() == [quantity] * 2
    assert pd.isna(result.actions.allocation_source_sha256.iloc[0])
    assert result.actions.allocation_source_sha256.iloc[1:].tolist() == ["a" * 64] * 2
    assert pd.isna(result.actions.allocation_account_ref.iloc[0])
    assert result.actions.allocation_account_ref.iloc[1:].tolist() == ["synthetic-account"] * 2
    sells = result.fills[result.fills.side.eq("sell")]
    assert sells.filled_notional.tolist() == pytest.approx([(101 + quantity) * 10 / 1.45])
    assert sells.trade_date.tolist() == [SESSIONS[4]]
    assert result.daily.invested_value.iloc[-1] == 0
    assert result.daily.portfolio_value.tolist() == pytest.approx(
        [1010] + [(101 + quantity) * 10 / 1.45] * 4
    )
    assert result.actions.stock_shares.tolist() == pytest.approx([45.45, quantity, quantity])


@pytest.mark.parametrize(
    "changes",
    [
        {"allocated_shares": -1},
        {"allocated_shares": 45.0},
        {"allocated_shares": True},
        {"record_shares": 0},
        {"record_shares": 2**53},
        {"source_sha256": "bad"},
        {"source_ref": " "},
        {"account_ref": ""},
        {"available_date": SESSIONS[2]},
    ],
)
def test_invalid_award_fails(changes):
    with pytest.raises((ValueError, TypeError)):
        replay(award(**changes))


@pytest.mark.parametrize(
    "changes",
    [
        {"event_id": "other"},
        {"symbol": "BBB"},
        {"account_ref": "other-account"},
        {"record_shares": 100},
        {"allocated_shares": 44},
        {"allocated_shares": 47},
        {"effective_date": SESSIONS[2]},
    ],
)
def test_mismatched_or_implausible_evidence_fails(changes):
    with pytest.raises(ValueError):
        replay(award(**changes))


def test_duplicate_and_missing_account_fail():
    with pytest.raises(ValueError, match="duplicate"):
        run([stock_action()], stock_allocations=(award(), award()), account_ref="synthetic-account")
    with pytest.raises(ValueError, match="account_ref"):
        run([stock_action()], stock_allocations=(award(),))


def test_default_ratio_is_unchanged_and_late_proof_never_rewrites_past():
    result = run([stock_action()], quotes=prices((10,) * 5))
    assert result.holdings.shares.tolist() == [100, 100, 100, 145, 145]
    with pytest.raises(ValueError, match="available"):
        replay(replace(award(), available_date=SESSIONS[2]))


def test_daily_wire_roundtrip_and_account_binding(tmp_path):
    from quant_backtest_engine.product import manifest_to_json, parse_manifest
    from test_daily_product import FIXTURES, wire

    from quant_backtest_core.backends.daily import DailyBackend
    from quant_backtest_core.backends.protocol import BackendContext

    value = wire()
    value["share_basis"] = "raw"
    value["settings"]["account_ref"] = "synthetic-account"
    value["settings"]["layout"].update(quantity_unit="raw_share", price_unit="CNY/raw_share")
    value["tapes"]["corporate_actions"] = [
        {
            "event_id": "stock",
            "symbol": "A",
            "available_date": "2020-01-01",
            "record_date": "2020-01-03",
            "ex_date": "2020-01-06",
            "cash_per_share": "0",
            "cash_pay_date": None,
            "stock_per_share": "0.45",
            "stock_tradable_date": "2020-01-07",
            "withholding_rate": "0",
        }
    ]
    value["tapes"]["stock_allocations"] = [
        {
            "event_id": "stock",
            "symbol": "A",
            "account_ref": "synthetic-account",
            "record_shares": "100",
            "allocated_shares": "45",
            "available_date": "2020-01-06",
            "effective_date": "2020-01-06",
            "source_ref": "synthetic:wire",
            "source_sha256": "b" * 64,
        }
    ]
    manifest = parse_manifest(value)
    assert manifest_to_json(manifest) == value
    context = BackendContext(FIXTURES, tmp_path)
    request = DailyBackend(context)._prepare(manifest, context)
    assert request.stock_allocations[0].allocated_shares == 45
    from quant_backtest_core.daily.runner import run_daily

    result = run_daily(request)
    assert result.actions.iloc[-1].allocation_source_ref == "synthetic:wire"
    value["tapes"]["stock_allocations"][0]["account_ref"] = "other-account"
    with pytest.raises(ValueError, match="account"):
        DailyBackend(context)._prepare(parse_manifest(value), context)


def test_exact_decimal_bounds_and_zero_subshare_award():
    from quant_backtest_core.daily.stock_allocations import bind_stock_allocations

    event = stock_action(stock_per_share=0.29)
    for quantity in (28, 30):
        with pytest.raises(ValueError, match="floor or ceiling"):
            bind_stock_allocations(
                (award(record_shares=100, allocated_shares=quantity),),
                (event,),
                "synthetic-account",
            )
    bind_stock_allocations(
        (award(record_shares=100, allocated_shares=29),), (event,), "synthetic-account"
    )
    bind_stock_allocations(
        (award(record_shares=1, allocated_shares=0),), (event,), "synthetic-account"
    )


def test_record_close_must_be_in_horizon_and_integral():
    with pytest.raises(ValueError, match="captured record_date"):
        run(
            [stock_action(record_date="20260902", available_date="20260901")],
            stock_allocations=(award(),),
            account_ref="synthetic-account",
        )
    with pytest.raises(ValueError, match="record_shares differs"):
        run(
            [stock_action()],
            quotes=prices((9,) * 5),
            stock_allocations=(award(record_shares=111, allocated_shares=50),),
            account_ref="synthetic-account",
        )
