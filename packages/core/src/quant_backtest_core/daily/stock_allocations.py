"""Caller-sourced integer awards for daily replay only, never inferred rounding."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal, localcontext

import pandas as pd

from quant_backtest_core._minute.corporate_actions import CorporateAction, _action_date

MAX_EXACT_SHARES = 2**53 - 1


@dataclass(frozen=True)
class StockAllocation:
    event_id: str
    symbol: str
    account_ref: str
    record_shares: int
    allocated_shares: int
    available_date: str | date | pd.Timestamp
    effective_date: str | date | pd.Timestamp
    source_ref: str
    source_sha256: str

    def __post_init__(self) -> None:
        for name in ("event_id", "symbol", "account_ref", "source_ref"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value or value != value.strip():
                raise ValueError(f"allocation {name} must be normalized nonempty text")
        if not isinstance(self.source_sha256, str) or not re.fullmatch(
            "[0-9a-f]{64}", self.source_sha256
        ):
            raise ValueError("allocation source_sha256 must be a lowercase SHA-256 digest")
        for name in ("record_shares", "allocated_shares"):
            value = getattr(self, name)
            minimum = 1 if name == "record_shares" else 0
            if type(value) is not int or not minimum <= value <= MAX_EXACT_SHARES:
                raise ValueError(f"allocation {name} must be a bounded integer >= {minimum}")
        if self.record_shares + self.allocated_shares > MAX_EXACT_SHARES:
            raise ValueError("allocation total shares exceed exact integer range")
        for name in ("available_date", "effective_date"):
            value = _action_date(getattr(self, name), name)
            if pd.isna(value):
                raise ValueError(f"allocation {name} must be a valid date")
            object.__setattr__(self, name, value)
        if _action_date(self.available_date, "available_date") > _action_date(
            self.effective_date, "effective_date"
        ):
            raise ValueError("allocation available_date must be on or before effective_date")


def bind_stock_allocations(
    allocations: tuple[StockAllocation, ...],
    events: tuple[CorporateAction, ...] | None,
    account_ref: str | None,
) -> dict[str, StockAllocation]:
    if account_ref is not None and (
        not isinstance(account_ref, str) or not account_ref or account_ref != account_ref.strip()
    ):
        raise ValueError("account_ref must be normalized nonempty text")
    if allocations and account_ref is None:
        raise ValueError("stock allocations require request account_ref")
    by_event = {event.event_id: event for event in events or ()}
    result: dict[str, StockAllocation] = {}
    for allocation in allocations:
        if type(allocation) is not StockAllocation:
            raise TypeError("stock_allocations must contain exact StockAllocation records")
        if allocation.event_id in result:
            raise ValueError("duplicate stock allocation event_id")
        event = by_event.get(allocation.event_id)
        if event is None or event.symbol != allocation.symbol or event.stock_per_share <= 0:
            raise ValueError("stock allocation must match a stock action event and symbol")
        if allocation.account_ref != account_ref:
            raise ValueError("stock allocation account_ref differs from request")
        if allocation.effective_date != event.ex_date:
            raise ValueError("stock allocation effective_date must equal ex_date")
        if (
            not event.record_date
            < _action_date(allocation.available_date, "available_date")
            <= event.ex_date
        ):
            raise ValueError(
                "stock allocation available_date must follow record_date and precede ex open"
            )
        # <=16 integer digits times <=17 normalized float coefficient digits.
        # A local precision prevents caller Decimal context from changing bounds.
        with localcontext() as context:
            context.prec = 64
            theoretical = Decimal(allocation.record_shares) * Decimal(str(event.stock_per_share))
        lower = int(theoretical.to_integral_value(rounding=ROUND_FLOOR))
        upper = int(theoretical.to_integral_value(rounding=ROUND_CEILING))
        if not lower <= allocation.allocated_shares <= upper:
            raise ValueError("stock allocation must be floor or ceiling of theoretical entitlement")
        result[allocation.event_id] = allocation
    return result
