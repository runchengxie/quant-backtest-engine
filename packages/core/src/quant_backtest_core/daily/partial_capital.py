"""Checked, immutable planning capital; never an alternative financial ledger."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from math import isfinite
from types import MappingProxyType
from typing import NoReturn

import numpy as np
import pandas as pd

from .decision_policy import DailyDecisionObservation, DailyPendingOrder

_CODES = frozenset(
    {
        "pending_excluded_order",
        "missing_current_mark",
        "nonpositive_capital",
        "invalid_state",
        "unsupported_basis",
        "invalid_exclusion",
        "invalid_session",
        "invalid_mark_evidence",
    }
)


class PartialCapitalProjectionError(ValueError):
    def __init__(self, reason_code: str, message: str) -> None:
        if reason_code not in _CODES:
            raise ValueError("unknown partial capital rejection reason")
        super().__init__(message)
        self._reason_code = reason_code

    @property
    def reason_code(self) -> str:
        return self._reason_code


def _fail(code: str, message: str) -> NoReturn:
    raise PartialCapitalProjectionError(code, message)


def _number(value: object) -> float:
    if isinstance(value, (bool, np.bool_, str, bytes)):
        _fail("invalid_state", "amounts and quantities must be numeric, finite and nonnegative")
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        _fail("invalid_state", "invalid amount or quantity")
    if not isfinite(number) or number < 0:
        _fail("invalid_state", "amounts and quantities must be finite and nonnegative")
    return number


def _name(value: object) -> bool:
    return isinstance(value, str) and bool(value) and value.strip() == value


def _quantities(values: Mapping[str, float]) -> Mapping[str, float]:
    if not isinstance(values, Mapping) or any(not _name(s) for s in values):
        _fail("invalid_state", "invalid quantity mapping")
    return MappingProxyType({s: _number(q) for s, q in values.items()})


@dataclass(frozen=True, slots=True)
class PartialCapitalState:
    session: str
    stage: str
    cash: float
    shares: Mapping[str, float]
    current_prices: Mapping[str, float | None]
    pending_orders: tuple[DailyPendingOrder, ...]
    price_field: str
    quantity_basis: str
    price_basis: str
    currency: str
    valuation_policy: str
    valuation_basis: str
    cash_complete: bool
    quantities_complete: bool
    corporate_actions_present: bool
    cash_receivable: float
    stock_receivable_shares: Mapping[str, float]

    def __post_init__(self) -> None:
        try:
            valid_session = (
                isinstance(self.session, str)
                and date.fromisoformat(self.session).isoformat() == self.session
            )
        except ValueError:
            valid_session = False
        if not valid_session or self.stage not in ("completed_decision", "entry_before_strategy"):
            _fail("invalid_session", "capital state requires an explicit session and stage")
        if self.cash_complete is not True or self.quantities_complete is not True:
            _fail("invalid_state", "capital cash and quantities must be explicitly complete")
        cash = _number(self.cash)
        receivable = _number(self.cash_receivable)
        shares = _quantities(self.shares)
        rights = _quantities(self.stock_receivable_shares)
        if (
            not _name(self.price_field)
            or self.quantity_basis != "adjusted_share"
            or self.price_basis != "adjusted"
            or self.currency != "CNY"
            or self.valuation_policy != "current_mark_only"
            or self.valuation_basis != "owner_execution_mark"
            or self.corporate_actions_present is not False
            or receivable
            or any(rights.values())
        ):
            _fail(
                "unsupported_basis",
                "partial capital requires explicit adjusted current-mark CNY state without corporate actions or rights",
            )
        if not isinstance(self.current_prices, Mapping) or any(
            not _name(s) for s in self.current_prices
        ):
            _fail("invalid_state", "invalid current-price mapping")
        prices = {s: None if p is None else _number(p) for s, p in self.current_prices.items()}
        if any(p is not None and p <= 0 for p in prices.values()):
            _fail("invalid_state", "current prices must be positive or explicitly missing")
        if not isinstance(self.pending_orders, (tuple, list)):
            _fail("invalid_state", "pending orders require explicit immutable records")
        pending = []
        for order in self.pending_orders:
            if (
                not isinstance(order, DailyPendingOrder)
                or not _name(order.symbol)
                or order.side not in ("buy", "sell")
            ):
                _fail("invalid_state", "invalid native pending order")
            pending.append(
                DailyPendingOrder(
                    order.symbol,
                    order.side,
                    _number(order.remaining_notional),
                    None if order.remaining_quantity is None else _number(order.remaining_quantity),
                )
            )
        for field, value in (
            ("cash", cash),
            ("cash_receivable", receivable),
            ("shares", shares),
            ("stock_receivable_shares", rights),
            ("current_prices", MappingProxyType(prices)),
            ("pending_orders", tuple(pending)),
        ):
            object.__setattr__(self, field, value)


@dataclass(frozen=True, slots=True)
class PartialCapitalProjection:
    capital: float
    included_values: Mapping[str, float]
    protected_current_value: float
    protected_buy_obligations: float
    excluded_quantities: Mapping[str, float]

    def __post_init__(self) -> None:
        object.__setattr__(self, "included_values", MappingProxyType(dict(self.included_values)))
        object.__setattr__(
            self, "excluded_quantities", MappingProxyType(dict(self.excluded_quantities))
        )


def project_partial_capital(
    state: PartialCapitalState,
    *,
    excluded_capital_symbols: frozenset[str],
    no_order_symbols: frozenset[str],
) -> PartialCapitalProjection:
    if not isinstance(state, PartialCapitalState):
        _fail("invalid_state", "expected checked partial capital state")
    if isinstance(excluded_capital_symbols, (str, bytes)) or isinstance(
        no_order_symbols, (str, bytes)
    ):
        _fail("invalid_exclusion", "symbol sets must not be strings")
    try:
        excluded = frozenset(excluded_capital_symbols)
        protected = frozenset(no_order_symbols)
    except TypeError:
        _fail("invalid_exclusion", "invalid excluded or protected symbol set")
    if (
        not excluded
        or not excluded <= protected
        or any(not _name(s) for s in excluded | protected)
        or any(state.shares.get(s, 0.0) <= 0 for s in excluded)
    ):
        _fail(
            "invalid_exclusion",
            "excluded symbols must be nonempty protected positive native holdings",
        )
    if any(order.symbol in excluded for order in state.pending_orders):
        _fail("pending_excluded_order", "excluded holdings have an outstanding native order")
    included = {}
    for symbol, quantity in state.shares.items():
        if quantity <= 0 or symbol in excluded:
            continue
        price = state.current_prices.get(symbol)
        if price is None:
            _fail("missing_current_mark", "nonexcluded holding has no current mark")
        assert price is not None
        included[symbol] = quantity * price
    capital = state.cash + sum(included.values())
    if not isfinite(capital):
        _fail("invalid_state", "nonfinite projected capital")
    if capital <= 0:
        _fail("nonpositive_capital", "no positive tradable capital")
    reserved = sum(
        order.remaining_notional
        for order in state.pending_orders
        if order.symbol in protected and order.side == "buy"
    )
    protected_value = sum(value for symbol, value in included.items() if symbol in protected)
    if not isfinite(reserved) or not isfinite(protected_value):
        _fail("invalid_state", "nonfinite protected capital or obligations")
    return PartialCapitalProjection(
        capital, included, protected_value, reserved, {s: state.shares[s] for s in sorted(excluded)}
    )


def partial_capital_state_from_observation(
    observation: DailyDecisionObservation, *, price_field: str
) -> PartialCapitalState:
    try:
        session = date.fromisoformat(observation.rebalance_date)
        entry = date.fromisoformat(observation.entry_date)
        clock = observation.decision_ns
        clock_value = int(clock) if isinstance(clock, str) else -1
        close = pd.Timestamp(f"{session.isoformat()} 15:00", tz="Asia/Shanghai").value
        end = (pd.Timestamp(session.isoformat(), tz="Asia/Shanghai") + pd.Timedelta(days=1)).value
        valid_clock = (
            isinstance(clock, str)
            and str(clock_value) == clock
            and close <= clock_value < end
            and entry > session
        )
    except (TypeError, ValueError, OverflowError):
        valid_clock = False
    if not valid_clock:
        _fail(
            "invalid_session",
            "capital observation requires a valid same-session post-close decision clock",
        )
    valuation = observation.valuation
    if (
        valuation is None
        or observation.completed_session != observation.rebalance_date
        or valuation.completed_session != observation.rebalance_date
    ):
        _fail("invalid_session", "partial capital requires the declared completed decision session")
    assert valuation is not None
    if not _name(price_field) or valuation.price_field != price_field:
        _fail("unsupported_basis", "price field does not match the declared owner mark")
    if (
        _number(valuation.cash) != _number(observation.cash)
        or valuation.receivables_complete is not True
    ):
        _fail("invalid_state", "cash or receivable evidence does not match the owner")
    held = {s: q for s, q in observation.shares.items() if _number(q) > 0}
    if set(valuation.marks) != set(held):
        _fail("invalid_mark_evidence", "owner quantities and mark symbols disagree")
    if _number(valuation.stock_receivable_value) != 0:
        _fail("unsupported_basis", "stock receivable value is outside partial capital scope")
    if observation.corporate_actions_present is not False:
        _fail("unsupported_basis", "corporate-action absence must be explicit native evidence")
    current: dict[str, float | None] = {}
    rights: dict[str, float] = {}
    for symbol, mark in valuation.marks.items():
        if _number(mark.quantity) != _number(held[symbol]):
            _fail("invalid_mark_evidence", "mark quantity does not equal actual native shares")
        rights[symbol] = _number(mark.stock_right_quantity)
        if mark.status == "current":
            if (
                mark.source_session != observation.rebalance_date
                or type(mark.quote_age_sessions) is not int
                or mark.quote_age_sessions != 0
                or mark.price is None
            ):
                _fail("invalid_mark_evidence", "current mark lacks same-session source evidence")
            price = _number(mark.price)
            try:
                held_value = _number(mark.position_value)
                right_value = _number(mark.stock_right_value)
            except PartialCapitalProjectionError:
                _fail("invalid_mark_evidence", "nonfinite or malformed current value evidence")
            if (
                held_value != _number(mark.quantity) * price
                or right_value != rights[symbol] * price
            ):
                _fail(
                    "invalid_mark_evidence", "current value contradicts native quantity and price"
                )
            current[symbol] = price
        elif mark.status == "unknown" and mark.price is None:
            if mark.position_value is not None or mark.stock_right_value is not None:
                _fail(
                    "invalid_mark_evidence", "unknown mark cannot carry a certified position value"
                )
            current[symbol] = None
        else:
            _fail("invalid_mark_evidence", "unsupported or relabeled mark evidence")
    return PartialCapitalState(
        observation.rebalance_date,
        "completed_decision",
        observation.cash,
        observation.shares,
        current,
        observation.pending_orders,
        valuation.price_field,
        valuation.quantity_basis,
        valuation.price_basis,
        valuation.currency,
        valuation.valuation_policy,
        valuation.valuation_basis,
        valuation.cash_complete,
        valuation.quantities_complete,
        observation.corporate_actions_present,
        valuation.cash_receivable,
        rights,
    )
