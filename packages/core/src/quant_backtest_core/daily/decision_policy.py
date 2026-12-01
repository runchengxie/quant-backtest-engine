"""Local Python daily policy boundary; never a serialized strategy selector."""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType

import numpy as np
import pandas as pd

from .contracts import DailyReplayRequest
from .dated_fees import DatedTradeFeeModel
from .execution_sim.models import _AdjustedNavLedger


@dataclass(frozen=True, slots=True)
class DailyPendingOrder:
    symbol: str
    side: str
    remaining_notional: float
    remaining_quantity: float | None


@dataclass(frozen=True, slots=True)
class DailyDecisionObservation:
    rebalance_date: str
    entry_date: str
    decision_ns: str
    completed_session: str | None
    cash: float
    shares: Mapping[str, float]
    pending_orders: tuple[DailyPendingOrder, ...]
    # Unknown: prior-day T+1 allowance is not today's sale capacity, and
    # receivables are not uniformly available from every native daily path.
    sellable_shares: Mapping[str, float] | None = None
    receivables: Mapping[str, float] | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "shares", MappingProxyType(dict(self.shares)))
        object.__setattr__(self, "pending_orders", tuple(self.pending_orders))


DAILY_DECISION_PROFILE = "local-asia-shanghai-regular-prior-close.v1"


DailyDecisionPolicy = Callable[[DailyDecisionObservation], Mapping[str, float]]
_DailyOwnerPolicy = Callable[[_AdjustedNavLedger, pd.Timestamp], dict[str, float]]


def _bind_daily_policy(
    request: DailyReplayRequest,
    policy: DailyDecisionPolicy,
    universe: tuple[str, ...],
) -> _DailyOwnerPolicy:
    """Admit prior-session close decisions before any owner execution begins."""
    if request.mode != "adjusted":
        raise ValueError("local daily policy requires adjusted mode")
    if request.calendar.timezone != "Asia/Shanghai":
        raise ValueError("daily policy v1 requires Asia/Shanghai regular sessions")
    if not callable(policy):
        raise ValueError("daily policy must be callable")
    if (
        not universe
        or len(set(universe)) != len(universe)
        or any(not isinstance(s, str) or not s or s.strip() != s for s in universe)
    ):
        raise ValueError("daily policy requires an explicit unique symbol universe")
    if not set(universe) <= set(request.pricing.symbol):
        raise ValueError("daily policy universe lacks pricing symbols")
    if isinstance(request.fee_model, DatedTradeFeeModel):
        markets = {request.fee_model.market_for(symbol) for symbol in universe}
        for market in markets:
            for day in sorted(set(request.pricing.trade_date)):
                request.fee_model.schedule.resolve(day, market=market)
    sessions = request.calendar.open_dates
    schedule: dict[pd.Timestamp, tuple[str, str]] = {}
    for row in request.positions[["rebalance_date", "entry_date"]].drop_duplicates().itertuples():
        entry_index = sessions.index(row.entry_date)
        if entry_index == 0 or sessions[entry_index - 1] != row.rebalance_date:
            raise ValueError("daily policy requires previous-session close decisions")
        clock = request.decision_clocks[row.rebalance_date]
        if clock.decision_ns is None or clock.entry_ns is None:
            raise ValueError("daily policy requires explicit decision and entry clocks")
        close = pd.Timestamp(f"{row.rebalance_date} 15:00", tz=request.calendar.timezone).value
        next_day = (
            pd.Timestamp(row.rebalance_date, tz=request.calendar.timezone) + pd.Timedelta(days=1)
        ).value
        if not close <= int(clock.decision_ns) < next_day or int(clock.entry_ns) <= int(
            clock.decision_ns
        ):
            raise ValueError("daily policy requires previous-session close decisions")
        schedule[pd.Timestamp(row.entry_date)] = (row.rebalance_date, clock.decision_ns)
    allowed = frozenset(universe)

    def decide(ledger: _AdjustedNavLedger, entry: pd.Timestamp) -> dict[str, float]:
        rebalance, decision_ns = schedule[entry]
        completed = (
            pd.Timestamp(ledger.daily_rows[-1]["trade_date"]).date().isoformat()
            if ledger.daily_rows
            else None
        )
        if completed is not None and completed != rebalance:
            raise ValueError("daily policy state must end at the declared decision session")
        observation = DailyDecisionObservation(
            rebalance,
            entry.date().isoformat(),
            decision_ns,
            completed,
            ledger.cash,
            {s: float(q) for s, q in ledger.shares.items() if q > 0},
            tuple(
                DailyPendingOrder(o.symbol, o.side, o.remaining_notional, o.remaining_quantity)
                for o in ledger.open_orders
            ),
        )
        proposed = policy(observation)
        if not isinstance(proposed, Mapping):
            raise ValueError("daily policy must return a weight mapping")
        weights = {}
        for symbol, weight in proposed.items():
            if symbol not in allowed or isinstance(weight, (bool, np.bool_)):
                raise ValueError("daily policy target outside universe or invalid weight")
            try:
                value = float(weight)
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError("daily policy weights must be finite nonnegative numbers") from exc
            if not math.isfinite(value) or value < 0:
                raise ValueError("daily policy weights must be finite nonnegative numbers")
            weights[symbol] = value
        if sum(weights.values()) > 1.0 + 1e-9:
            raise ValueError("daily policy target weights exceed full investment")
        return weights

    return decide
