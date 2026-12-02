"""Partial capital is a checked budget projection, never an alternate NAV."""

from dataclasses import FrozenInstanceError, replace

import pytest

from quant_backtest_core.daily.decision_policy import DailyPendingOrder
from quant_backtest_core.daily.partial_capital import (
    PartialCapitalProjectionError,
    PartialCapitalState,
    partial_capital_state_from_observation,
    project_partial_capital,
)


def state(**changes):
    values = dict(
        session="2020-01-03",
        stage="completed_decision",
        cash=200.0,
        shares={"A": 20.0, "B": 40.0},
        current_prices={"A": None, "B": 10.0},
        pending_orders=(),
        price_field="close",
        quantity_basis="adjusted_share",
        price_basis="adjusted",
        currency="CNY",
        valuation_policy="current_mark_only",
        valuation_basis="owner_execution_mark",
        cash_complete=True,
        quantities_complete=True,
        corporate_actions_present=False,
        cash_receivable=0.0,
        stock_receivable_shares={},
    )
    return PartialCapitalState(**(values | changes))


def project(value=None, *, excluded=frozenset({"A"}), protected=frozenset({"A"})):
    return project_partial_capital(
        value or state(), excluded_capital_symbols=excluded, no_order_symbols=protected
    )


def test_budget_omits_unknown_economic_value_without_assigning_zero_nav():
    result = project()
    assert result.capital == 600
    assert dict(result.included_values) == {"B": 400.0}
    assert dict(result.excluded_quantities) == {"A": 20.0}
    assert result.protected_current_value == 0 and result.protected_buy_obligations == 0
    recovered = project(state(current_prices={"A": 999.0, "B": 10.0}))
    assert recovered.capital == 600 and recovered.excluded_quantities == result.excluded_quantities


def test_included_protection_and_pending_buy_reserve_once():
    result = project(
        state(pending_orders=(DailyPendingOrder("B", "buy", 50.0, None),)),
        protected=frozenset({"A", "B"}),
    )
    assert result.capital == 600 and result.protected_current_value == 400
    assert result.protected_buy_obligations == 50


@pytest.mark.parametrize("side", ["buy", "sell"])
def test_excluded_pending_natural_order_is_rejected(side):
    with pytest.raises(PartialCapitalProjectionError) as caught:
        project(state(pending_orders=(DailyPendingOrder("A", side, 1.0, 1.0),)))
    assert caught.value.reason_code == "pending_excluded_order"


@pytest.mark.parametrize(
    "changes,code",
    [
        ({"cash": True}, "invalid_state"),
        ({"cash": float("nan")}, "invalid_state"),
        ({"shares": {"A": -1.0, "B": 40.0}}, "invalid_state"),
        ({"shares": {"A": True}}, "invalid_state"),
        ({"cash_complete": False}, "invalid_state"),
        ({"quantities_complete": False}, "invalid_state"),
        ({"price_basis": "raw"}, "unsupported_basis"),
        ({"quantity_basis": "raw_share"}, "unsupported_basis"),
        ({"currency": "USD"}, "unsupported_basis"),
        ({"valuation_policy": "suspended_last_quote"}, "unsupported_basis"),
        ({"corporate_actions_present": True}, "unsupported_basis"),
        ({"cash_receivable": 1.0}, "unsupported_basis"),
        ({"stock_receivable_shares": {"A": 1.0}}, "unsupported_basis"),
    ],
)
def test_invalid_state_and_scope_have_stable_fatal_codes(changes, code):
    with pytest.raises(PartialCapitalProjectionError) as caught:
        project(state(**changes))
    assert caught.value.reason_code == code


def test_new_missing_included_mark_is_not_silently_added_to_exclusion():
    with pytest.raises(PartialCapitalProjectionError) as caught:
        project(state(current_prices={"A": None, "B": None}))
    assert caught.value.reason_code == "missing_current_mark"


def test_empty_or_unprotected_exclusion_and_zero_budget_reject():
    for e, p in [(frozenset(), frozenset()), (frozenset({"A"}), frozenset())]:
        with pytest.raises(PartialCapitalProjectionError) as caught:
            project(excluded=e, protected=p)
        assert caught.value.reason_code == "invalid_exclusion"
    with pytest.raises(PartialCapitalProjectionError) as caught:
        project(state(cash=0.0, shares={"A": 20.0}, current_prices={"A": None}))
    assert caught.value.reason_code == "nonpositive_capital"


def test_state_and_projection_are_deeply_immutable_and_error_code_readonly():
    shares = {"A": 20.0, "B": 40.0}
    pending = [DailyPendingOrder("B", "buy", 50.0, None)]
    value = state(shares=shares, pending_orders=pending)
    shares["B"] = 999
    pending.clear()
    assert value.shares["B"] == 40 and len(value.pending_orders) == 1
    with pytest.raises(TypeError):
        value.shares["B"] = 0
    with pytest.raises(FrozenInstanceError):
        value.pending_orders[0].remaining_notional = 0
    with pytest.raises(TypeError):
        project().excluded_quantities["A"] = 0
    err = PartialCapitalProjectionError("invalid_state", "bad")
    with pytest.raises(AttributeError):
        err.reason_code = "anything"


def observation():
    from test_decision_intents import run
    from test_decision_policy import request

    from quant_backtest_core.daily.decision_intents import NoRebalance, Rebalance

    r = request()
    r = replace(
        r,
        price_basis="adjusted",
        layout=replace(r.layout, quantity_unit="adjusted_share", price_unit="CNY/adjusted_share"),
    )
    seen = []
    run([Rebalance({"A": 0.5}), NoRebalance("hold"), NoRebalance("hold")], r, seen)
    return replace(seen[1], corporate_actions_present=False)


def test_checked_observation_requires_actual_current_owner_evidence():
    obs = observation()
    result = partial_capital_state_from_observation(obs, price_field="close")
    assert result.cash == 500 and result.current_prices["A"] == 10
    assert result.shares["A"] == 50
    assert result.stage == "completed_decision"
    for changed in [
        replace(obs, completed_session=None),
        replace(obs, completed_session="2000-01-01"),
    ]:
        with pytest.raises(PartialCapitalProjectionError) as caught:
            partial_capital_state_from_observation(changed, price_field="close")
        assert caught.value.reason_code == "invalid_session"
    for mark_changes in [
        {"source_session": "2000-01-01"},
        {"quote_age_sessions": 1},
        {"quantity": 999.0},
    ]:
        marks = dict(obs.valuation.marks)
        marks["A"] = replace(marks["A"], **mark_changes)
        changed = replace(obs, valuation=replace(obs.valuation, marks=marks))
        with pytest.raises(PartialCapitalProjectionError) as caught:
            partial_capital_state_from_observation(changed, price_field="close")
        assert caught.value.reason_code == "invalid_mark_evidence"
    with pytest.raises(PartialCapitalProjectionError):
        partial_capital_state_from_observation(obs, price_field="future_open")


@pytest.mark.parametrize(
    "changes",
    [
        {"position_value": 999.0},
        {"position_value": float("nan")},
        {"stock_right_value": 1.0},
        {"status": "unknown", "price": None, "source_session": None, "quote_age_sessions": None},
    ],
)
def test_checked_observation_rejects_contradictory_native_value_evidence(changes):
    obs = observation()
    marks = dict(obs.valuation.marks)
    marks["A"] = replace(marks["A"], **changes)
    with pytest.raises(PartialCapitalProjectionError) as caught:
        partial_capital_state_from_observation(
            replace(obs, valuation=replace(obs.valuation, marks=marks)), price_field="close"
        )
    assert caught.value.reason_code == "invalid_mark_evidence"


def test_checked_observation_rejects_bool_valuation_cash_even_if_equal_to_numeric_cash():
    obs = observation()
    obs = replace(obs, cash=1.0, valuation=replace(obs.valuation, cash=True))
    with pytest.raises(PartialCapitalProjectionError) as caught:
        partial_capital_state_from_observation(obs, price_field="close")
    assert caught.value.reason_code == "invalid_state"


@pytest.mark.parametrize("decision_ns", ["future", True, "0", "9999999999999999999999999"])
def test_checked_observation_rejects_invalid_decision_clock(decision_ns):
    with pytest.raises(PartialCapitalProjectionError) as caught:
        partial_capital_state_from_observation(
            replace(observation(), decision_ns=decision_ns), price_field="close"
        )
    assert caught.value.reason_code == "invalid_session"


@pytest.mark.parametrize(
    "excluded,protected",
    [
        ("AB", "AB"),
        (b"AB", {"A", "B"}),
        (["A", "A"], {"A"}),
        ({"A"}, "AB"),
        ({"A"}, ["A", "A"]),
        ({" A"}, {" A"}),
        (frozenset(), frozenset()),
        ({"A"}, {"B"}),
    ],
)
def test_partial_intent_constructor_preserves_invalid_symbol_evidence(excluded, protected):
    from quant_backtest_core.daily.decision_intents import PartialCapitalRebalance

    with pytest.raises(PartialCapitalProjectionError) as caught:
        PartialCapitalRebalance({}, excluded, protected)
    assert caught.value.reason_code == "invalid_exclusion"


def test_partial_intent_target_protection_overlap_is_invalid_without_changing_old_rebalance():
    from quant_backtest_core.daily.decision_intents import PartialCapitalRebalance, Rebalance

    with pytest.raises(PartialCapitalProjectionError) as caught:
        PartialCapitalRebalance({"A": 0.0}, frozenset({"A"}), frozenset({"A"}))
    assert caught.value.reason_code == "invalid_exclusion"
    assert Rebalance({}, "AB").no_order_symbols == frozenset({"A", "B"})
