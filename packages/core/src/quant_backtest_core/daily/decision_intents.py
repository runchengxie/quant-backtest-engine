"""Immutable local Python daily intent and completed-owner read models."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class NoRebalance:
    reason_code: str


@dataclass(frozen=True, slots=True)
class Rebalance:
    weights: Mapping[str, float]
    no_order_symbols: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if not isinstance(self.weights, Mapping):
            raise ValueError("rebalance weights must be a mapping")
        names = tuple(self.no_order_symbols)
        if len(set(names)) != len(names):
            raise ValueError("no-order symbols must be unique")
        object.__setattr__(self, "weights", MappingProxyType(dict(self.weights)))
        object.__setattr__(self, "no_order_symbols", frozenset(names))


@dataclass(frozen=True, slots=True)
class PartialCapitalRebalance:
    weights: Mapping[str, float]
    excluded_capital_symbols: frozenset[str]
    no_order_symbols: frozenset[str]

    def __post_init__(self) -> None:
        from .partial_capital import PartialCapitalProjectionError

        if isinstance(self.excluded_capital_symbols, (str, bytes)) or isinstance(
            self.no_order_symbols, (str, bytes)
        ):
            raise PartialCapitalProjectionError(
                "invalid_exclusion", "symbol collections must not be strings"
            )
        try:
            excluded = tuple(self.excluded_capital_symbols)
            protected = tuple(self.no_order_symbols)
        except TypeError as exc:
            raise PartialCapitalProjectionError(
                "invalid_exclusion", "invalid symbol collection"
            ) from exc
        if any(
            not isinstance(symbol, str) or not symbol or symbol.strip() != symbol
            for symbol in (*excluded, *protected)
        ):
            raise PartialCapitalProjectionError(
                "invalid_exclusion", "symbols must be normalized names"
            )
        if (
            not excluded
            or len(set(excluded)) != len(excluded)
            or len(set(protected)) != len(protected)
            or not set(excluded) <= set(protected)
        ):
            raise PartialCapitalProjectionError(
                "invalid_exclusion", "exclusions must be unique, nonempty and protected"
            )
        frozen = Rebalance(self.weights, frozenset(protected))
        if frozen.no_order_symbols.intersection(frozen.weights):
            raise PartialCapitalProjectionError(
                "invalid_exclusion", "targets and protected symbols overlap"
            )
        object.__setattr__(self, "weights", frozen.weights)
        object.__setattr__(self, "no_order_symbols", frozen.no_order_symbols)
        object.__setattr__(self, "excluded_capital_symbols", frozenset(excluded))


@dataclass(frozen=True, slots=True)
class DailyMarkEvidence:
    quantity: float
    stock_right_quantity: float
    price: float | None
    position_value: float | None
    stock_right_value: float | None
    status: str
    source_session: str | None
    source_ns: str | None
    quote_age_sessions: int | None
    reason: str


@dataclass(frozen=True, slots=True)
class DailyCompletedValuation:
    completed_session: str
    nav: float | None
    status: str
    marks: Mapping[str, DailyMarkEvidence]
    cash: float
    cash_receivable: float
    stock_receivable_value: float
    cash_complete: bool
    receivables_complete: bool
    quantities_complete: bool
    valuation_policy: str
    valuation_basis: str
    price_field: str
    quantity_basis: str
    price_basis: str
    currency: str
    reasons: tuple[str, ...]
    valuation_ns: str | None = None
    close_confirmed: bool = False
    time_semantics: str = "session_date_only"

    def __post_init__(self) -> None:
        object.__setattr__(self, "marks", MappingProxyType(dict(self.marks)))
        object.__setattr__(self, "reasons", tuple(self.reasons))


def _freeze_trace(value: object) -> object:
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze_trace(item) for key, item in value.items()})
    if isinstance(value, (tuple, list)):
        return tuple(_freeze_trace(item) for item in value)
    return value


@dataclass(frozen=True, slots=True)
class DailyPlanningFailure:
    """Observed native entry state, not a completed account or restore point."""

    reason_code: str
    entry_date: str
    cash: float
    shares: Mapping[str, float]
    corporate_actions: tuple[Mapping[str, object], ...]
    native_order_cancellations: tuple[Mapping[str, object], ...]
    stage: str = "entry_planning"
    account_complete: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "shares", MappingProxyType(dict(self.shares)))
        object.__setattr__(self, "corporate_actions", _freeze_trace(self.corporate_actions))
        object.__setattr__(
            self, "native_order_cancellations", _freeze_trace(self.native_order_cancellations)
        )


class DailyPlanningRejected(ValueError):
    """A v2 plan was blocked after native entry processing; no rollback occurred."""

    def __init__(self, message: str, context: DailyPlanningFailure) -> None:
        super().__init__(message)
        self._planning_context = context

    @property
    def context(self) -> DailyPlanningFailure:
        return self._planning_context
