"""Project actual entry capital without changing native balances or full NAV."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..decision_intents import PartialCapitalRebalance
from ..decision_policy import DailyPendingOrder
from ..partial_capital import (
    PartialCapitalProjection,
    PartialCapitalProjectionError,
    PartialCapitalState,
    project_partial_capital,
)
from .capacity import _price_at
from .config import ExecutionSimConfig
from .models import _AdjustedNavLedger, _ExecutionTables


def entry_capital_projection(
    ledger: _AdjustedNavLedger,
    tables: _ExecutionTables,
    day: pd.Timestamp,
    config: ExecutionSimConfig,
    intent: PartialCapitalRebalance,
    metadata: tuple[str, str, str, str] | None,
) -> PartialCapitalProjection:
    if metadata is None:
        raise PartialCapitalProjectionError(
            "unsupported_basis", "partial entry requires bound owner layout metadata"
        )
    field, quantity, basis, currency = metadata
    prices = {}
    for symbol in ledger.shares:
        price = _price_at(symbol, day, tables.price_table)
        prices[symbol] = float(price) if np.isfinite(price) else None
    actions = ledger.corporate_actions
    rights = actions.stock_by_symbol() if actions is not None else {}
    cash_right = sum(actions.values(day, tables)[:1]) if actions is not None else 0.0
    state = PartialCapitalState(
        day.date().isoformat(),
        "entry_before_strategy",
        ledger.cash,
        ledger.shares,
        prices,
        tuple(
            DailyPendingOrder(o.symbol, o.side, o.remaining_notional, o.remaining_quantity)
            for o in ledger.open_orders
        ),
        field,
        quantity,
        basis,
        currency,
        config.valuation_policy,
        "owner_execution_mark",
        bool(np.isfinite(ledger.cash)),
        True,
        actions is not None,
        cash_right,
        rights,
    )
    return project_partial_capital(
        state,
        excluded_capital_symbols=intent.excluded_capital_symbols,
        no_order_symbols=intent.no_order_symbols,
    )
