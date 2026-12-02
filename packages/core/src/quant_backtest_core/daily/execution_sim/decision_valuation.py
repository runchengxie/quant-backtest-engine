"""Freeze the live owner's NAV and actual mark inputs beside endpoint coverage."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import numpy as np
import pandas as pd

from ..decision_intents import DailyCompletedValuation, DailyMarkEvidence
from .capacity import _price_at
from .models import _AdjustedNavLedger, _ExecutionTables


def completed_valuation(
    ledger: _AdjustedNavLedger,
    tables: _ExecutionTables,
    day: pd.Timestamp,
    coverage: Mapping[str, Any],
    *,
    price_field: str,
    quantity_basis: str,
    price_basis: str,
    currency: str,
) -> DailyCompletedValuation:
    row = ledger.daily_rows[-1]
    stock = ledger.corporate_actions.stock_by_symbol() if ledger.corporate_actions else {}
    sources = dict(
        zip(coverage["policy_valued_symbols"], coverage["policy_quote_dates"], strict=True)
    )
    ages = dict(zip(coverage["policy_valued_symbols"], coverage["policy_quote_ages"], strict=True))
    marks = {}
    for symbol in sorted(set(coverage["held_symbols"]) | set(coverage["stock_receivable_symbols"])):
        current = _price_at(symbol, day, tables.price_table)
        if np.isfinite(current):
            price, status, source, age, reason = (
                float(current),
                "current",
                day.date().isoformat(),
                0,
                "current_mark",
            )
        elif symbol in sources:
            price, status, source, age, reason = (
                float(ledger.last_prices[symbol]),
                "policy_valued",
                sources[symbol],
                ages[symbol],
                "suspended_last_quote",
            )
        else:
            price, status, source, age, reason = (
                None,
                "unknown",
                None,
                None,
                "missing_current_price",
            )
        quantity = float(ledger.shares.get(symbol, 0.0))
        right = float(stock.get(symbol, 0.0))
        marks[symbol] = DailyMarkEvidence(
            quantity,
            right,
            price,
            None if price is None else quantity * price,
            None if price is None else right * price,
            status,
            source,
            None,
            age,
            reason,
        )
    reasons = list(coverage["reason"].split(";"))
    value = float(row["portfolio_value"])
    nav_valid = bool(np.isfinite(value) and value > 0)
    if not nav_valid:
        reasons.append("nonpositive_or_nonfinite_nav")
    complete = bool(coverage["endpoint_complete"] and nav_valid)
    quantities_complete = all(
        np.isfinite(q) and q >= 0 for q in (*ledger.shares.values(), *stock.values())
    )
    return DailyCompletedValuation(
        completed_session=day.date().isoformat(),
        nav=value if complete else None,
        status=("policy_valued" if sources else "current") if complete else "incomplete",
        marks=marks,
        cash=float(row["cash"]),
        cash_receivable=float(row.get("cash_receivable", 0.0)),
        stock_receivable_value=float(row.get("stock_receivable_value", 0.0)),
        cash_complete=coverage["cash_complete"],
        receivables_complete=coverage["receivables_complete"],
        quantities_complete=quantities_complete,
        valuation_policy=coverage["valuation_policy"],
        valuation_basis="owner_execution_mark",
        price_field=price_field,
        quantity_basis=quantity_basis,
        price_basis=price_basis,
        currency=currency,
        reasons=tuple(reasons),
    )
