"""Read completed positions from the single owner; cache is never certification."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .capacity import _price_at
from .models import _AdjustedNavLedger, _ExecutionTables

POSITION_SNAPSHOT_COLUMNS = [
    "trade_date",
    "symbol",
    "shares",
    "sellable_shares",
    "stock_receivable_shares",
    "cash_receivable",
    "current_mark",
    "strict_mark",
    "strict_held_value",
    "strict_stock_receivable_value",
    "numeric_mark",
    "numeric_held_value",
    "numeric_stock_receivable_value",
    "mark_status",
    "numeric_quote_date",
    "numeric_quote_age_sessions",
    "endpoint_complete",
    "valuation_policy",
    "price_field",
    "quantity_basis",
    "price_basis",
    "currency",
]


def append_position_snapshots(
    rows: list[dict[str, Any]],
    *,
    ledger: _AdjustedNavLedger,
    tables: _ExecutionTables,
    day: pd.Timestamp,
    coverage: dict[str, Any],
    quote_sessions: dict[str, pd.Timestamp],
    metadata: tuple[str, str | None, str | None, str | None],
) -> None:
    """Export live quantities and numeric marks after this owner's completed day."""
    actions = ledger.corporate_actions
    stock = actions.stock_by_symbol() if actions is not None else {}
    cash: dict[str, float] = {}
    if actions is not None:
        for entitlement in actions.rights:
            if entitlement.cash > 0:
                symbol = entitlement.event.symbol
                cash[symbol] = cash.get(symbol, 0.0) + entitlement.cash
    policy_symbols = set(coverage["policy_valued_symbols"])
    session_index = {value: index for index, value in enumerate(tables.trade_dates)}
    for symbol in sorted(set(ledger.shares) | set(stock) | set(cash)):
        quantity = float(ledger.shares.get(symbol, 0.0))
        right = float(stock.get(symbol, 0.0))
        if quantity <= 0 and right <= 0 and cash.get(symbol, 0.0) <= 0:
            continue
        current = _price_at(symbol, day, tables.price_table)
        has_current = bool(np.isfinite(current))
        if has_current and quantity > 0:
            quote_sessions[symbol] = day
        numeric = float(current) if has_current else float(ledger.last_prices.get(symbol, np.nan))
        status = (
            "current" if has_current else "policy_valued" if symbol in policy_symbols else "unknown"
        )
        strict = numeric if status != "unknown" else None
        source = day if has_current else quote_sessions.get(symbol)
        field, unit, basis, currency = metadata
        rows.append(
            dict(
                trade_date=day.strftime("%Y%m%d"),
                symbol=symbol,
                shares=quantity,
                # t1_available is an intraday execution allowance, not a completed balance.
                sellable_shares=None,
                stock_receivable_shares=right,
                cash_receivable=cash.get(symbol, 0.0),
                current_mark=float(current) if has_current else None,
                strict_mark=strict,
                strict_held_value=None if strict is None else quantity * strict,
                strict_stock_receivable_value=None if strict is None else right * strict,
                numeric_mark=numeric,
                numeric_held_value=quantity * numeric if quantity else 0.0,
                numeric_stock_receivable_value=right * numeric if right else 0.0,
                mark_status=status,
                numeric_quote_date=source.date().isoformat() if source is not None else None,
                numeric_quote_age_sessions=session_index[day] - session_index[source]
                if source is not None
                else None,
                endpoint_complete=coverage["endpoint_complete"],
                valuation_policy=coverage["valuation_policy"],
                price_field=field,
                quantity_basis=unit,
                price_basis=basis,
                currency=currency,
            )
        )
