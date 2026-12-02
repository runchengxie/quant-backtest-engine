"""Local Python daily policy boundary; never a serialized strategy selector."""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

import numpy as np
import pandas as pd

from .contracts import DailyReplayRequest
from .dated_fees import DatedTradeFeeModel
from .decision_intents import (
    DailyCompletedValuation,
    NoRebalance,
    PartialCapitalRebalance,
    Rebalance,
)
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
    valuation: DailyCompletedValuation | None = None
    corporate_actions_present: bool | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "shares", MappingProxyType(dict(self.shares)))
        object.__setattr__(self, "pending_orders", tuple(self.pending_orders))


DAILY_DECISION_PROFILE = "local-asia-shanghai-regular-prior-close.v1"
DAILY_DECISION_INTENTS_PROFILE = "local-asia-shanghai-regular-prior-close.v2"
DAILY_PARTIAL_CAPITAL_PROFILE = "local-asia-shanghai-regular-prior-close.partial-capital.v1"


DailyDecisionPolicy = Callable[
    [DailyDecisionObservation],
    Mapping[str, float] | NoRebalance | Rebalance | PartialCapitalRebalance,
]
_DailyOwnerPolicy = Callable[
    [_AdjustedNavLedger, pd.Timestamp],
    dict[str, float] | NoRebalance | Rebalance | PartialCapitalRebalance,
]


def _bind_daily_policy(
    request: DailyReplayRequest,
    policy: DailyDecisionPolicy,
    universe: tuple[str, ...],
    *,
    profile: str = DAILY_DECISION_PROFILE,
    require_completed_valuation: bool = False,
    allow_initial_cash_bootstrap: bool = False,
    decision_records: list[dict[str, Any]] | None = None,
) -> _DailyOwnerPolicy:
    """Admit prior-session close decisions before any owner execution begins."""
    if profile not in (
        DAILY_DECISION_PROFILE,
        DAILY_DECISION_INTENTS_PROFILE,
        DAILY_PARTIAL_CAPITAL_PROFILE,
    ):
        raise ValueError("unsupported daily decision profile")
    partial_profile = profile == DAILY_PARTIAL_CAPITAL_PROFILE
    v2 = profile != DAILY_DECISION_PROFILE
    if (require_completed_valuation or allow_initial_cash_bootstrap) and not v2:
        raise ValueError("valuation requirements require explicit v2 profile")
    if allow_initial_cash_bootstrap and not require_completed_valuation:
        raise ValueError("initial valuation bootstrap requires valuation requirement")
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

    def decide(
        ledger: _AdjustedNavLedger, entry: pd.Timestamp
    ) -> dict[str, float] | NoRebalance | Rebalance | PartialCapitalRebalance:
        rebalance, decision_ns = schedule[entry]
        completed = (
            pd.Timestamp(ledger.daily_rows[-1]["trade_date"]).date().isoformat()
            if ledger.daily_rows
            else None
        )
        if completed is not None and completed != rebalance:
            raise ValueError("daily policy state must end at the declared decision session")
        valuation = ledger.completed_valuation
        if (
            require_completed_valuation
            and not (
                completed is None
                and allow_initial_cash_bootstrap
                and not ledger.shares
                and not ledger.open_orders
                and (
                    ledger.corporate_actions is None
                    or (not ledger.corporate_actions.stock_by_symbol() and not ledger.daily_rows)
                )
                and math.isfinite(ledger.cash)
                and ledger.cash > 0
                and ledger.cash == request.config.portfolio_value
            )
            and (
                valuation is None
                or valuation.nav is None
                or valuation.completed_session != rebalance
            )
        ):
            raise ValueError("required completed-session valuation unavailable")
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
            valuation=valuation if v2 else None,
            corporate_actions_present=(ledger.corporate_actions is not None)
            if partial_profile
            else None,
        )
        proposed = policy(observation)
        protected: frozenset[str] = frozenset()
        partial_intent: PartialCapitalRebalance | None = None
        decision_capital: float | None = None
        if v2:
            if isinstance(proposed, NoRebalance):
                if (
                    not isinstance(proposed.reason_code, str)
                    or not proposed.reason_code
                    or proposed.reason_code.strip() != proposed.reason_code
                ):
                    raise ValueError("no-rebalance requires a normalized reason code")
                if decision_records is not None:
                    decision_records.append(
                        {
                            "rebalance_date": rebalance,
                            "entry_date": entry.date().isoformat(),
                            "action": "no_rebalance",
                            "reason_code": proposed.reason_code,
                        }
                    )
                return proposed
            if isinstance(proposed, PartialCapitalRebalance):
                if not partial_profile:
                    raise ValueError("partial capital intent requires its explicit profile")
                partial_intent = proposed
            if not isinstance(proposed, (Rebalance, PartialCapitalRebalance)):
                raise ValueError("daily v2 policy must return an explicit intent")
            protected = proposed.no_order_symbols
            if any(
                not isinstance(s, str) or not s or s.strip() != s or s not in allowed
                for s in protected
            ):
                raise ValueError("no-order symbol outside universe or invalid")
            if protected.intersection(proposed.weights):
                raise ValueError("weights and no-order symbols overlap")
            if partial_intent is not None:
                from .partial_capital import (
                    partial_capital_state_from_observation,
                    project_partial_capital,
                )

                state = partial_capital_state_from_observation(
                    observation, price_field=request.layout.price_col
                )
                projection = project_partial_capital(
                    state,
                    excluded_capital_symbols=partial_intent.excluded_capital_symbols,
                    no_order_symbols=protected,
                )
                decision_capital = projection.capital
            proposed = proposed.weights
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
        if v2 and decision_records is not None:
            decision_records.append(
                {
                    "rebalance_date": rebalance,
                    "entry_date": entry.date().isoformat(),
                    "action": "partial_capital_rebalance"
                    if partial_intent is not None
                    else "rebalance",
                    **(
                        {
                            "excluded_capital_symbols": sorted(
                                partial_intent.excluded_capital_symbols
                            ),
                            "decision_capital": decision_capital,
                            "capital_basis": "current_nonexcluded_capital",
                        }
                        if partial_intent is not None
                        else {}
                    ),
                    "no_order_symbols": sorted(protected),
                }
            )
        if partial_intent is not None:
            return PartialCapitalRebalance(
                weights, partial_intent.excluded_capital_symbols, protected
            )
        return Rebalance(weights, protected) if v2 else weights

    return decide
