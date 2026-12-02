"""Adjusted and ideal NAV execution simulation paths."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import replace
from typing import Any

import numpy as np
import pandas as pd

from quant_backtest_core._minute.corporate_actions import (
    CorporateAction,
    normalize_corporate_actions,
)

from ..dated_fees import DatedTradeFeeModel
from ..decision_intents import (
    DailyPlanningFailure,
    DailyPlanningRejected,
    NoRebalance,
    PartialCapitalRebalance,
    Rebalance,
)
from ..execution import DetailedTradeFeeModel, SlippageModel
from ..partial_capital import PartialCapitalProjectionError
from ..stock_allocations import StockAllocation, bind_stock_allocations
from ..types import CostBreakdown
from .attribution import (
    DAILY_ATTRIBUTION_COLUMNS,
    SYMBOL_ATTRIBUTION_COLUMNS,
    endpoint_attribution,
)
from .capacity import _position_values_by_symbol, _positions_value, _refresh_last_prices
from .config import ExecutionSimConfig, _validate_valuation_selectors
from .corporate_actions import RECEIVABLE_COLUMNS, _action_conventions, _CorporateActionLedger
from .decision_valuation import completed_valuation
from .models import (
    SupportedTradeFeeModel,
    _AdjustedNavLedger,
    _AdjustedNavPlan,
    _ExecutionTables,
    _MarketRules,
    _NavOrder,
)
from .orders import (
    _append_nav_order_row,
    _build_nav_orders_for_target,
    _build_targets_by_rebalance,
    _cash_weight_breakdown,
    _execute_nav_orders_for_day,
    _finalize_open_nav_orders,
    _nav_order_is_complete,
    _nav_order_should_abort_buy,
    _target_cash_notional,
)
from .partial_planning import entry_capital_projection
from .position_snapshots import POSITION_SNAPSHOT_COLUMNS, append_position_snapshots
from .reporting import (
    _empty_adjusted_nav_result,
    _executed_daily_columns,
    _format_date,
    _nav_fill_columns,
    _nav_order_columns,
    _summarize_adjusted_nav,
)
from .results import ExecutionAdjustedNavResult
from .sell_attempts import SellAttemptRecorder
from .table_preparation import (
    _prepare_execution_tables,
    _prepare_long_only_execution_positions,
)
from .valuation import VALUATION_MARK_COLUMNS, endpoint_marks

TradeFeeModel = SupportedTradeFeeModel


class _PlanningBlocked(ValueError):
    def __init__(self, reason_code: str, message: str) -> None:
        super().__init__(message)
        self.reason_code = reason_code


def _build_adjusted_nav_plan(
    work_positions: pd.DataFrame,
    *,
    tables: _ExecutionTables,
    cost_rate: float,
    slippage_model: SlippageModel | None = None,
) -> tuple[_AdjustedNavPlan | None, str | None]:
    targets_by_rebalance = _build_targets_by_rebalance(work_positions)
    targets_by_entry = {
        info["entry_date"]: (rebalance_date, info["weights"])
        for rebalance_date, info in targets_by_rebalance
        if info["entry_date"] in tables.date_to_idx
    }
    if not targets_by_entry:
        return None, "no_executable_entry_dates"
    entry_dates = sorted(targets_by_entry)
    next_entry_by_date = {
        entry_date: entry_dates[idx + 1] if idx + 1 < len(entry_dates) else None
        for idx, entry_date in enumerate(entry_dates)
    }
    return (
        _AdjustedNavPlan(
            tables=tables,
            targets_by_entry=targets_by_entry,
            next_entry_by_date=next_entry_by_date,
            start_idx=tables.date_to_idx[entry_dates[0]],
            cost_rate=cost_rate,
            slippage_model=slippage_model,
        ),
        None,
    )


def _initial_adjusted_nav_ledger(config: ExecutionSimConfig) -> _AdjustedNavLedger:
    initial_value = float(config.portfolio_value)
    return _AdjustedNavLedger(
        cash=initial_value,
        previous_nav=initial_value,
        target_cash_notional=0.0,
        shares={},
        last_prices={},
        open_orders=[],
        order_rows=[],
        fill_rows=[],
        daily_rows=[],
        fee_group_notionals={},
    )


def _start_adjusted_nav_target_orders(
    ledger: _AdjustedNavLedger,
    *,
    plan: _AdjustedNavPlan,
    trade_date: pd.Timestamp,
    trade_idx: int,
    nav_before_orders: float,
    config: ExecutionSimConfig,
    intent: Rebalance | PartialCapitalRebalance | None = None,
    capital_metadata: tuple[str, str, str, str] | None = None,
    capital_audit: dict[str, Any] | None = None,
) -> None:
    protected = intent.no_order_symbols if intent is not None else frozenset()
    rebalance_date, target_weights = plan.targets_by_entry[trade_date]
    if intent is not None:
        target_weights = dict(intent.weights)
    protected_value = 0.0
    obligations = 0.0
    order_capital = nav_before_orders
    if isinstance(intent, PartialCapitalRebalance):
        try:
            projection = entry_capital_projection(
                ledger, plan.tables, trade_date, config, intent, capital_metadata
            )
        except PartialCapitalProjectionError as exc:
            if capital_audit is not None:
                capital_audit.update(actual_outcome="rejected", reason_code=exc.reason_code)
            if exc.reason_code == "missing_current_mark":
                raise _PlanningBlocked("incomplete_entry_valuation", str(exc)) from exc
            raise
        order_capital = projection.capital
        protected_value = projection.protected_current_value
        obligations = projection.protected_buy_obligations
        if capital_audit is not None:
            capital_audit.update(
                capital=order_capital,
                protected_current_value=protected_value,
                protected_buy_obligations=obligations,
            )
        if (
            protected_value + obligations + sum(target_weights.values()) * order_capital
            > order_capital + 1e-8
        ):
            raise _PlanningBlocked(
                "protected_budget_exceeded",
                "protected exposure and pending buy obligations exceed sleeve capital",
            )
    elif intent is not None and (protected or target_weights):
        actions = ledger.corporate_actions
        rights = actions.stock_by_symbol() if actions is not None else {}
        coverage = endpoint_marks(
            day=trade_date,
            shares=ledger.shares,
            cash=ledger.cash,
            price_table=plan.tables.price_table,
            config=config,
            last_prices=ledger.last_prices,
            suspension_table=plan.tables.suspension_table,
            trade_dates=plan.tables.trade_dates,
            stock_receivables=rights,
            cash_receivable=sum(actions.values(trade_date, plan.tables)[:1]) if actions else 0.0,
            stock_receivable_value=sum(actions.values(trade_date, plan.tables)[1:])
            if actions
            else 0.0,
        )
        if (
            not coverage["endpoint_complete"]
            or not np.isfinite(nav_before_orders)
            or nav_before_orders <= 0
        ):
            raise _PlanningBlocked(
                "incomplete_entry_valuation",
                "v2 rebalance requires complete owner valuation",
            )
        values = _position_values_by_symbol(
            ledger.shares, trade_date, plan.tables.price_table, ledger.last_prices
        )
        for symbol in protected:
            protected_value += values.get(symbol, 0.0)
            if rights.get(symbol, 0.0):
                price = plan.tables.price_table.at[trade_date, symbol]
                if not np.isfinite(price) or price <= 0:
                    raise _PlanningBlocked(
                        "unvalued_protected_stock_right",
                        "protected stock right requires owner valuation",
                    )
                protected_value += rights[symbol] * price
        obligations = sum(
            max(o.remaining_notional, 0.0)
            for o in ledger.open_orders
            if o.symbol in protected and o.side == "buy"
        )
        if (
            target_weights
            and protected_value + obligations + sum(target_weights.values()) * nav_before_orders
            > nav_before_orders + 1e-8
        ):
            raise _PlanningBlocked(
                "protected_budget_exceeded",
                "protected exposure and pending buy obligations exceed owner budget",
            )
    _finalize_open_nav_orders(
        [o for o in ledger.open_orders if o.symbol not in protected],
        ledger.order_rows,
        trade_date=trade_date,
        participation_rate=config.participation_rate,
        status_by_side={"buy": "cancelled_new_target", "sell": "replaced_new_target"},
    )
    retained = [o for o in ledger.open_orders if o.symbol in protected]
    ledger.target_cash_notional = max(
        _target_cash_notional(target_weights, order_capital) - protected_value - obligations,
        0.0,
    )
    if ledger.corporate_actions is not None:
        # Pending stock already contributes to economic exposure. Reduce only
        # the held-share target; never put untradable rights in execution shares.
        target_weights = dict(target_weights)
        for symbol, quantity in ledger.corporate_actions.stock_by_symbol().items():
            if symbol in protected:
                continue
            value = quantity * float(plan.tables.price_table.at[trade_date, symbol])
            weight = value / nav_before_orders if nav_before_orders > 0 else 0.0
            target_weights[symbol] = max(target_weights.get(symbol, 0.0) - weight, 0.0)
    ledger.open_orders = retained + _build_nav_orders_for_target(
        rebalance_date=rebalance_date,
        entry_date=trade_date,
        next_entry_date=plan.next_entry_by_date[trade_date],
        target_weights=target_weights,
        shares={s: q for s, q in ledger.shares.items() if s not in protected},
        cash=ledger.cash,
        nav=order_capital,
        trade_idx=trade_idx,
        tables=plan.tables,
        config=config,
        last_prices=ledger.last_prices,
    )

    if capital_audit is not None:
        capital_audit.update(actual_outcome="planned", reason_code=None)


def _retain_open_adjusted_nav_orders(
    ledger: _AdjustedNavLedger,
    *,
    trade_date: pd.Timestamp,
    trade_idx: int,
    config: ExecutionSimConfig,
) -> None:
    still_open: list[_NavOrder] = []
    for order in ledger.open_orders:
        day_number = trade_idx - order.start_idx + 1
        if _nav_order_is_complete(order):
            order.status = "filled"
            _append_nav_order_row(
                ledger.order_rows,
                order,
                trade_date=trade_date,
                participation_rate=config.participation_rate,
            )
        elif order.side == "buy" and _nav_order_should_abort_buy(order, config):
            order.status = "abandoned_zero_fill"
            _append_nav_order_row(
                ledger.order_rows,
                order,
                trade_date=trade_date,
                participation_rate=config.participation_rate,
            )
        elif day_number >= order.max_days:
            order.status = "cancelled_buy_deadline" if order.side == "buy" else "delayed_sell"
            _append_nav_order_row(
                ledger.order_rows,
                order,
                trade_date=trade_date,
                participation_rate=config.participation_rate,
            )
        else:
            still_open.append(order)
    ledger.open_orders = still_open


def _append_adjusted_nav_daily_row(
    ledger: _AdjustedNavLedger,
    *,
    plan: _AdjustedNavPlan,
    trade_date: pd.Timestamp,
    traded_notional: float,
    transaction_cost: CostBreakdown,
    config: ExecutionSimConfig,
) -> None:
    current_value = _positions_value(
        ledger.shares,
        trade_date,
        plan.tables.price_table,
        ledger.last_prices,
    )
    nav_after_orders = ledger.cash + current_value
    receipts: dict[str, float] = {}
    if ledger.corporate_actions is not None:
        cash_right, stock_right = ledger.corporate_actions.values(trade_date, plan.tables)
        nav_after_orders += cash_right + stock_right
        receipts = dict(zip(RECEIVABLE_COLUMNS, (cash_right, stock_right), strict=True))
    daily_return = (
        nav_after_orders / ledger.previous_nav - 1.0 if ledger.previous_nav > 0 else np.nan
    )
    ledger.previous_nav = nav_after_orders
    cash_weight, target_cash_weight, shortfall_cash_weight = _cash_weight_breakdown(
        cash=ledger.cash,
        target_cash_notional=ledger.target_cash_notional,
        nav=nav_after_orders,
    )
    ledger.daily_rows.append(
        {
            "trade_date": _format_date(trade_date),
            "executed_return": float(daily_return),
            "executed_nav": float(nav_after_orders / float(config.portfolio_value)),
            "portfolio_value": float(nav_after_orders),
            "cash": float(ledger.cash),
            "invested_value": float(current_value),
            "cash_weight": cash_weight,
            "target_cash_weight": target_cash_weight,
            "execution_shortfall_cash_weight": shortfall_cash_weight,
            "gross_exposure": float(current_value / nav_after_orders)
            if nav_after_orders > 0
            else np.nan,
            "traded_notional": float(traded_notional),
            "transaction_cost": float(transaction_cost.total_cost),
            "cost_commission": float(transaction_cost.commission),
            "cost_stamp_tax": float(transaction_cost.stamp_tax),
            "cost_transfer_fee": float(transaction_cost.transfer_fee),
            "cost_spread": float(transaction_cost.spread_cost),
            "cost_temporary_impact": float(transaction_cost.temporary_impact),
            "cost_permanent_impact": float(transaction_cost.permanent_impact),
            "cost_opportunity": float(transaction_cost.opportunity_cost),
            "cost_financing": float(transaction_cost.financing_cost),
            "open_orders": len(ledger.open_orders),
            **receipts,
        }
    )


def _process_adjusted_nav_trade_day(
    ledger: _AdjustedNavLedger,
    *,
    plan: _AdjustedNavPlan,
    trade_idx: int,
    config: ExecutionSimConfig,
    trade_fee_model: TradeFeeModel | None,
    decision: NoRebalance | Rebalance | PartialCapitalRebalance | None = None,
    planning_failure_policy: str = "raise",
    planning_failures: list[dict[str, Any]] | None = None,
    quote_sessions: dict[str, pd.Timestamp] | None = None,
    capital_metadata: tuple[str, str, str, str] | None = None,
    capital_rows: list[dict[str, Any]] | None = None,
) -> None:
    trade_date = plan.tables.trade_dates[trade_idx]
    actions = ledger.corporate_actions
    first_action = len(actions.action_rows) if actions is not None else 0
    first_native_order = len(ledger.order_rows)
    if actions is not None:
        affected = actions.open_day(ledger, trade_date)
        actions.validate_marks(ledger, trade_date, plan.tables)
        _finalize_open_nav_orders(
            [order for order in ledger.open_orders if order.symbol in affected],
            ledger.order_rows,
            trade_date=trade_date,
            participation_rate=config.participation_rate,
            status_by_side={
                "buy": "cancelled_corporate_action",
                "sell": "cancelled_corporate_action",
            },
        )
        ledger.open_orders = [order for order in ledger.open_orders if order.symbol not in affected]
    _refresh_last_prices(
        ledger.last_prices,
        ledger.shares,
        trade_date,
        plan.tables.price_table,
        quote_sessions=quote_sessions,
    )
    nav_before_orders = ledger.cash + _positions_value(
        ledger.shares,
        trade_date,
        plan.tables.price_table,
        ledger.last_prices,
    )
    if actions is not None:
        nav_before_orders += sum(actions.values(trade_date, plan.tables))
    capital_audit = None
    if isinstance(decision, PartialCapitalRebalance) and capital_rows is not None:
        full = endpoint_marks(
            day=trade_date,
            shares=ledger.shares,
            cash=ledger.cash,
            price_table=plan.tables.price_table,
            config=config,
            last_prices=ledger.last_prices,
        )
        capital_audit = {
            "entry_date": trade_date.date().isoformat(),
            "rebalance_date": plan.targets_by_entry[trade_date][0].date().isoformat(),
            "excluded_quantities": {
                symbol: float(ledger.shares.get(symbol, 0.0))
                for symbol in sorted(decision.excluded_capital_symbols)
            },
            "capital": None,
            "protected_current_value": None,
            "protected_buy_obligations": None,
            "full_account_complete": full["endpoint_complete"],
            "actual_outcome": "not_planned",
            "reason_code": None,
        }
        capital_rows.append(capital_audit)
    if trade_date in plan.targets_by_entry and not isinstance(decision, NoRebalance):
        try:
            _start_adjusted_nav_target_orders(
                ledger,
                plan=plan,
                trade_date=trade_date,
                trade_idx=trade_idx,
                nav_before_orders=nav_before_orders,
                config=config,
                intent=decision,
                capital_metadata=capital_metadata,
                capital_audit=capital_audit,
            )
        except _PlanningBlocked as exc:
            if capital_audit is not None:
                capital_audit.update(
                    actual_outcome="rejected",
                    reason_code=(
                        exc.__cause__.reason_code
                        if isinstance(exc.__cause__, PartialCapitalProjectionError)
                        else exc.reason_code
                    ),
                )
            if (
                planning_failure_policy == "skip_rebalance"
                and planning_failures is not None
                and exc.reason_code
                in {
                    "incomplete_entry_valuation",
                    "unvalued_protected_stock_right",
                    "protected_budget_exceeded",
                }
            ):
                # All these guards precede strategy order mutation. Native
                # events above stand; natural orders and marks below continue.
                if capital_audit is not None:
                    capital_audit["actual_outcome"] = "skip_rebalance"
                planning_failures.append(
                    {
                        "actual_outcome": "skip_rebalance",
                        "reason_code": exc.reason_code,
                        "entry_date": trade_date.date().isoformat(),
                        "strategy_order_actions_changed": False,
                        "native_continued": True,
                    }
                )
            else:
                raise DailyPlanningRejected(
                    str(exc),
                    DailyPlanningFailure(
                        reason_code=exc.reason_code,
                        entry_date=trade_date.date().isoformat(),
                        cash=ledger.cash,
                        shares=ledger.shares,
                        corporate_actions=tuple(actions.action_rows[first_action:])
                        if actions
                        else (),
                        native_order_cancellations=tuple(ledger.order_rows[first_native_order:]),
                    ),
                ) from exc

    cash_box = {"cash": ledger.cash}
    # Phase 4 T+1: 当日可卖数量 = 当日开盘前持仓快照 (排除当日新买).
    if config.enforce_t1:
        ledger.t1_available = {symbol: float(q) for symbol, q in ledger.shares.items()}
    else:
        ledger.t1_available = None
    market_rules = _MarketRules.from_config(
        config,
        limit_up_table=plan.tables.limit_up_table,
        limit_down_table=plan.tables.limit_down_table,
        listing_status_table=plan.tables.listing_status_table,
    )
    traded_notional, transaction_cost = _execute_nav_orders_for_day(
        open_orders=ledger.open_orders,
        shares=ledger.shares,
        cash_ref=cash_box,
        trade_date=trade_date,
        trade_idx=trade_idx,
        tables=plan.tables,
        config=config,
        cost_rate=plan.cost_rate,
        trade_fee_model=trade_fee_model,
        slippage_model=plan.slippage_model,
        fill_rows=ledger.fill_rows,
        fee_group_notionals=ledger.fee_group_notionals,
        market_rules=market_rules,
        t1_available=ledger.t1_available,
        sell_attempts=ledger.sell_attempts,
    )
    ledger.cash = float(cash_box["cash"])
    if actions is not None:
        actions.validate_marks(ledger, trade_date, plan.tables)
        actions.capture_close(ledger, trade_date)
        actions.snapshot(ledger, trade_date, plan.tables)
    # Include newly acquired positions before a later missing quote needs this mark.
    _refresh_last_prices(
        ledger.last_prices,
        ledger.shares,
        trade_date,
        plan.tables.price_table,
        quote_sessions=quote_sessions,
    )
    _retain_open_adjusted_nav_orders(
        ledger,
        trade_date=trade_date,
        trade_idx=trade_idx,
        config=config,
    )
    _append_adjusted_nav_daily_row(
        ledger,
        plan=plan,
        trade_date=trade_date,
        traded_notional=traded_notional,
        transaction_cost=transaction_cost,
        config=config,
    )


def _run_adjusted_nav_ledger(
    *,
    plan: _AdjustedNavPlan,
    sell_attempts: SellAttemptRecorder | None = None,
    config: ExecutionSimConfig,
    trade_fee_model: TradeFeeModel | None,
    corporate_actions: _CorporateActionLedger | None = None,
    _owner_policy: Callable[
        [_AdjustedNavLedger, pd.Timestamp],
        dict[str, float] | NoRebalance | Rebalance | PartialCapitalRebalance,
    ]
    | None = None,
    valuation_rows: list[dict[str, Any]] | None = None,
    valuation_metadata: tuple[str, str, str, str] | None = None,
    symbol_attribution_rows: list[dict[str, Any]] | None = None,
    daily_attribution_rows: list[dict[str, Any]] | None = None,
    planning_failure_policy: str = "raise",
    planning_failures: list[dict[str, Any]] | None = None,
    position_rows: list[dict[str, Any]] | None = None,
    capital_rows: list[dict[str, Any]] | None = None,
    position_metadata: tuple[str, str | None, str | None, str | None] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    ledger = _initial_adjusted_nav_ledger(config)
    ledger.sell_attempts = sell_attempts
    ledger.corporate_actions = corporate_actions
    quote_sessions: dict[str, pd.Timestamp] = {}
    opening_values: dict[str, float] = {}
    opening_complete = True
    for trade_idx in range(plan.start_idx, len(plan.tables.trade_dates)):
        trade_date = plan.tables.trade_dates[trade_idx]
        decision = None
        if _owner_policy is not None and trade_date in plan.targets_by_entry:
            rebalance_date, _ = plan.targets_by_entry[trade_date]
            weights = _owner_policy(ledger, trade_date)
            if isinstance(weights, PartialCapitalRebalance) and capital_rows is None:
                raise ValueError("partial capital intent requires its explicit native profile")
            if isinstance(weights, (NoRebalance, Rebalance, PartialCapitalRebalance)):
                decision = weights
            else:
                plan.targets_by_entry[trade_date] = (rebalance_date, weights)
        opening_equity = ledger.previous_nav
        first_fill = len(ledger.fill_rows)
        _process_adjusted_nav_trade_day(
            ledger,
            plan=plan,
            trade_idx=trade_idx,
            config=config,
            trade_fee_model=trade_fee_model,
            decision=decision,
            planning_failure_policy=planning_failure_policy,
            planning_failures=planning_failures,
            quote_sessions=quote_sessions if position_rows is not None else None,
            capital_metadata=valuation_metadata,
            capital_rows=capital_rows,
        )
        if valuation_rows is not None:
            row = ledger.daily_rows[-1]
            valuation_rows.append(
                endpoint_marks(
                    day=plan.tables.trade_dates[trade_idx],
                    shares=ledger.shares,
                    cash=ledger.cash,
                    price_table=plan.tables.price_table,
                    config=config,
                    last_prices=ledger.last_prices,
                    suspension_table=plan.tables.suspension_table,
                    trade_dates=plan.tables.trade_dates,
                    stock_receivables=(
                        corporate_actions.stock_by_symbol()
                        if corporate_actions is not None
                        else None
                    ),
                    cash_receivable=row.get("cash_receivable", 0.0),
                    stock_receivable_value=row.get("stock_receivable_value", 0.0),
                )
            )

            if position_rows is not None and position_metadata is not None:
                append_position_snapshots(
                    position_rows,
                    ledger=ledger,
                    tables=plan.tables,
                    day=trade_date,
                    coverage=valuation_rows[-1],
                    quote_sessions=quote_sessions,
                    metadata=position_metadata,
                )

            if valuation_metadata is not None:
                field, quantity, basis, currency = valuation_metadata
                ledger.completed_valuation = completed_valuation(
                    ledger,
                    plan.tables,
                    trade_date,
                    valuation_rows[-1],
                    price_field=field,
                    quantity_basis=quantity,
                    price_basis=basis,
                    currency=currency,
                )

        if symbol_attribution_rows is not None and daily_attribution_rows is not None:
            assert valuation_rows is not None
            closing_values = _position_values_by_symbol(
                ledger.shares,
                plan.tables.trade_dates[trade_idx],
                plan.tables.price_table,
                ledger.last_prices,
            )
            marks = valuation_rows[-1]
            symbols, daily_component = endpoint_attribution(
                opening_values=opening_values,
                closing_values=closing_values,
                fills=ledger.fill_rows[first_fill:],
                opening_equity=opening_equity,
                closing_equity=ledger.previous_nav,
                opening_complete=opening_complete,
                marks=marks,
                corporate_actions=corporate_actions is not None,
            )
            symbol_attribution_rows.extend(symbols)
            daily_attribution_rows.append(daily_component)
            opening_values = closing_values
            opening_complete = marks["endpoint_complete"]

    if ledger.open_orders:
        final_date = plan.tables.trade_dates[-1]
        _finalize_open_nav_orders(
            ledger.open_orders,
            ledger.order_rows,
            trade_date=final_date,
            participation_rate=config.participation_rate,
            status_by_side={"buy": "cancelled_buy_deadline", "sell": "delayed_sell"},
        )

    columns = _executed_daily_columns() + (
        RECEIVABLE_COLUMNS if corporate_actions is not None else []
    )
    daily = pd.DataFrame(ledger.daily_rows, columns=columns)
    orders = pd.DataFrame(ledger.order_rows, columns=_nav_order_columns())
    fills = pd.DataFrame(ledger.fill_rows, columns=_nav_fill_columns())
    return daily, orders, fills


def simulate_execution_adjusted_nav(
    positions: pd.DataFrame | None,
    pricing_data: pd.DataFrame | None,
    config: ExecutionSimConfig,
    *,
    price_col: str,
    tradable_col: str | None = None,
    buy_tradable_col: str | None = None,
    sell_tradable_col: str | None = None,
    limit_up_col: str | None = None,
    limit_down_col: str | None = None,
    listing_status_col: str | None = None,
    transaction_cost_bps: float = 0.0,
    trading_days_per_year: int = 252,
    trade_fee_model: TradeFeeModel | None = None,
    slippage_model: SlippageModel | None = None,
    prepared_tables: _ExecutionTables | None = None,
    corporate_actions: Iterable[CorporateAction] | None = None,
    price_basis: str | None = None,
    stock_allocations: tuple[StockAllocation, ...] = (),
    account_ref: str | None = None,
    _owner_policy: Callable[
        [_AdjustedNavLedger, pd.Timestamp],
        dict[str, float] | NoRebalance | Rebalance | PartialCapitalRebalance,
    ]
    | None = None,
    _valuation_metadata: tuple[str, str, str, str] | None = None,
    _planning_failure_policy: str = "raise",
    retain_daily_positions: bool = False,
    _partial_capital_profile: bool = False,
) -> ExecutionAdjustedNavResult:
    if config.record_sell_attempts and (price_basis != "raw" or not config.enabled):
        raise ValueError("record_sell_attempts requires enabled explicit raw adjusted-mode replay")
    sell_attempts = SellAttemptRecorder() if config.record_sell_attempts else None
    if type(retain_daily_positions) is not bool:
        raise ValueError("retain_daily_positions must be bool")

    def empty_result(*args: Any, **kwargs: Any) -> ExecutionAdjustedNavResult:
        result = _empty_adjusted_nav_result(*args, **kwargs)
        if sell_attempts is not None:
            result = replace(
                result,
                sell_attempts=sell_attempts.frame(),
                summary={**result.summary, "sell_attempt_diagnostics": sell_attempts.metadata()},
            )
        return (
            replace(result, position_snapshots=pd.DataFrame(columns=POSITION_SNAPSHOT_COLUMNS))
            if retain_daily_positions
            else result
        )

    if config.valuation_policy == "suspended_last_quote":
        _validate_valuation_selectors(
            config,
            price_col=price_col,
            tradable_col=tradable_col,
            buy_tradable_col=buy_tradable_col,
            sell_tradable_col=sell_tradable_col,
            limit_up_col=limit_up_col,
            limit_down_col=limit_down_col,
            listing_status_col=listing_status_col,
        )
        if price_basis != "adjusted" or corporate_actions is not None:
            raise ValueError(
                "suspended valuation requires adjusted prices without corporate actions"
            )
        if prepared_tables is not None and (
            prepared_tables.suspension_table is None
            or prepared_tables.valuation_suspension_col != config.valuation_suspension_col
            or not prepared_tables.valuation_execution_columns
            or config.valuation_suspension_col in prepared_tables.valuation_execution_columns
        ):
            raise ValueError("prepared tables require explicit valuation suspension evidence")
    if config.sell_round_lot is not None and price_basis not in (None, "raw"):
        raise ValueError("execution_sim.sell_round_lot requires raw share prices.")
    events = normalize_corporate_actions(corporate_actions, price_basis)
    allocations = bind_stock_allocations(tuple(stock_allocations), events, account_ref)
    if not config.enabled:
        return empty_result(config, status="disabled")
    if positions is None or positions.empty:
        return empty_result(config, status="no_positions")
    if pricing_data is None or pricing_data.empty:
        return empty_result(config, status="no_pricing_data")

    work_positions, status, extra = _prepare_long_only_execution_positions(positions)
    if status is not None or work_positions is None:
        return empty_result(config, status=status, extra=extra)

    if prepared_tables is None:
        tables, status, extra = _prepare_execution_tables(
            pricing_data,
            config,
            price_col=price_col,
            tradable_col=tradable_col,
            buy_tradable_col=buy_tradable_col,
            sell_tradable_col=sell_tradable_col,
            limit_up_col=limit_up_col,
            limit_down_col=limit_down_col,
            listing_status_col=listing_status_col,
        )
        if status is not None or tables is None:
            return empty_result(config, status=status or "no_trade_dates", extra=extra)
    else:
        tables = prepared_tables

    plan, status = _build_adjusted_nav_plan(
        work_positions,
        tables=tables,
        cost_rate=max(float(transaction_cost_bps), 0.0) / 10_000.0,
        slippage_model=slippage_model,
    )
    if status is not None or plan is None:
        return empty_result(config, status=status or "no_executable_entry_dates")

    _validate_continuous_trade_fee_model(
        trade_fee_model,
        work_positions=work_positions,
        trade_dates=tables.trade_dates[plan.start_idx :],
    )

    action_ledger = (
        _CorporateActionLedger(events, tables.trade_dates[plan.start_idx :], allocations)
        if events is not None
        else None
    )
    valuation_rows: list[dict[str, Any]] = []
    symbol_attribution_rows: list[dict[str, Any]] = []
    daily_attribution_rows: list[dict[str, Any]] = []
    planning_failures: list[dict[str, Any]] = []
    position_rows: list[dict[str, Any]] | None = [] if retain_daily_positions else None
    capital_rows: list[dict[str, Any]] | None = [] if _partial_capital_profile else None
    daily, orders, fills = _run_adjusted_nav_ledger(
        plan=plan,
        sell_attempts=sell_attempts,
        config=config,
        trade_fee_model=trade_fee_model,
        corporate_actions=action_ledger,
        _owner_policy=_owner_policy,
        valuation_metadata=_valuation_metadata,
        valuation_rows=valuation_rows,
        symbol_attribution_rows=symbol_attribution_rows,
        daily_attribution_rows=daily_attribution_rows,
        planning_failure_policy=_planning_failure_policy,
        planning_failures=planning_failures,
        position_rows=position_rows,
        capital_rows=capital_rows,
        position_metadata=_valuation_metadata
        or (price_col, f"{price_basis}_share" if price_basis else None, price_basis, None),
    )
    summary = _summarize_adjusted_nav(
        config,
        daily=daily,
        orders=orders,
        transaction_cost_bps=transaction_cost_bps,
        trading_days_per_year=trading_days_per_year,
        status="ok",
        trade_fee_model=trade_fee_model,
    )
    if capital_rows is not None:
        summary["partial_capital"] = {
            "basis": "current_nonexcluded_capital",
            "planned_rebalance_count": sum(
                row["actual_outcome"] == "planned" for row in capital_rows
            ),
            "skipped_rebalance_count": sum(
                row["actual_outcome"] == "skip_rebalance" for row in capital_rows
            ),
            "records": capital_rows,
        }
    if sell_attempts is not None:
        summary["sell_attempt_diagnostics"] = sell_attempts.metadata()
    action_frame, holdings = None, None
    if _planning_failure_policy != "raise":
        summary["planning_failures"] = {
            "policy": _planning_failure_policy,
            "skipped_rebalance_count": len(planning_failures),
            "records": planning_failures,
        }
    if action_ledger is not None:
        summary["corporate_actions"] = _action_conventions()
        if allocations:
            summary["corporate_actions"]["stock_allocation"] = (
                "caller_sourced_account_bound_integer_ex_date_award"
            )
        action_frame, holdings = action_ledger.frames()
    return ExecutionAdjustedNavResult(
        summary=summary,
        sell_attempts=sell_attempts.frame() if sell_attempts is not None else None,
        daily=daily,
        orders=orders,
        fills=fills,
        actions=action_frame,
        holdings=holdings,
        position_snapshots=pd.DataFrame(position_rows, columns=POSITION_SNAPSHOT_COLUMNS)
        if position_rows is not None
        else None,
        valuation_marks=pd.DataFrame(valuation_rows, columns=VALUATION_MARK_COLUMNS),
        symbol_attribution=pd.DataFrame(
            symbol_attribution_rows, columns=SYMBOL_ATTRIBUTION_COLUMNS
        ),
        daily_attribution=pd.DataFrame(daily_attribution_rows, columns=DAILY_ATTRIBUTION_COLUMNS),
    )


def _validate_continuous_trade_fee_model(
    trade_fee_model: TradeFeeModel | None,
    *,
    work_positions: pd.DataFrame,
    trade_dates: list[pd.Timestamp],
) -> None:
    if trade_fee_model is None or isinstance(trade_fee_model, DetailedTradeFeeModel):
        return
    if not isinstance(trade_fee_model, DatedTradeFeeModel):
        raise TypeError(f"unsupported trade_fee_model type: {type(trade_fee_model).__name__}")
    symbols = sorted(
        {
            str(symbol)
            for symbol in work_positions.loc[work_positions["weight"] > 0, "symbol"].tolist()
        }
    )
    markets = {trade_fee_model.market_for(symbol) for symbol in symbols}
    for market in markets:
        for trade_date in trade_dates:
            trade_fee_model.schedule.resolve(trade_date, market=market)
