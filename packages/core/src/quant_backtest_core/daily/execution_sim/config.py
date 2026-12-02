# SPDX-License-Identifier: Apache-2.0
# Source: quant-platform 7a618bddd8fdeee5dbe37fe5b54a9698e0de5355
# Original: packages/platform/src/quant_platform/_portfolio/execution_sim/config.py
# Original SHA256: c21866701033c4ba98a69288d23ec6c757fcf71412278412b7021c1a72f14de5
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, cast

import numpy as np

SELL_UNTIL_NEXT_REBALANCE = "until_next_rebalance"

__all__ = [
    "SELL_UNTIL_NEXT_REBALANCE",
    "ExecutionSimConfig",
    "build_execution_sim_config",
    "describe_execution_sim_config",
    "required_execution_sim_columns",
]


@dataclass(frozen=True)
class ExecutionSimConfig:
    enabled: bool = False
    portfolio_value: float = 1_000_000.0
    participation_rate: float = 0.05
    liquidity_cols: tuple[str, ...] = ("medadv20_amount", "amount")
    # Liquidity columns retain their source-data unit. Tushare daily
    # ``amount`` is conventionally in thousand CNY; generic callers often
    # provide notional values directly in CNY.
    liquidity_notional_multiplier: float = 1.0
    buy_max_days: int = 5
    sell_max_days: int | str = 10
    zero_fill_abort_days_buy: int | None = 5
    unfilled_buy_action: str = "keep_cash"
    unfilled_sell_action: str = "keep_position"
    # Phase 4 (市场规则与时间戳) opt-in 契约: 默认全部关闭, 保持现有固定对照场景基线.
    round_lot: int | None = None
    enforce_t1: bool = False
    enforce_price_limits: bool = False
    enforce_listing_status: bool = False
    limit_up_col: str | None = None
    limit_down_col: str | None = None
    listing_status_col: str | None = None
    lot_tolerance: float = 1e-6
    # Independent opt-in raw-share sell policy; round_lot applies to buys only.
    sell_round_lot: int | None = None

    record_sell_attempts: bool = False

    valuation_policy: str = "current_mark_only"
    valuation_suspension_col: str | None = None
    valuation_max_stale_sessions: int | None = None

    def __post_init__(self) -> None:
        if type(self.record_sell_attempts) is not bool:
            raise ValueError("record_sell_attempts must be bool")
        if self.valuation_policy not in ("current_mark_only", "suspended_last_quote"):
            raise ValueError("unsupported execution_sim.valuation_policy")
        column = self.valuation_suspension_col
        if column is not None and (
            not isinstance(column, str) or not column or column.strip() != column
        ):
            raise ValueError("valuation_suspension_col must be normalized nonempty text")
        age = self.valuation_max_stale_sessions
        if age is not None and (type(age) is not int or age <= 0):
            raise ValueError("valuation_max_stale_sessions must be a positive integer")
        if self.valuation_policy == "suspended_last_quote" and (column is None or age is None):
            raise ValueError(
                "suspended_last_quote valuation requires suspension column and age limit"
            )
        value = self.sell_round_lot
        if value is not None and (type(value) is not int or value <= 0):
            raise ValueError("execution_sim.sell_round_lot must be a positive integer or None.")
        if value is not None and (not np.isfinite(self.lot_tolerance) or self.lot_tolerance < 0):
            raise ValueError("execution_sim.lot_tolerance must be finite and >= 0.")


@dataclass(frozen=True)
class _MarketRuleConfig:
    round_lot: int | None
    enforce_t1: bool
    enforce_price_limits: bool
    enforce_listing_status: bool
    limit_up_col: str | None
    limit_down_col: str | None
    listing_status_col: str | None
    lot_tolerance: float


def build_execution_sim_config(
    sim_cfg: object,
    *,
    default_portfolio_value: float = 1_000_000.0,
    default_liquidity_col: str = "medadv20_amount",
) -> ExecutionSimConfig:
    if sim_cfg is None:
        return ExecutionSimConfig(enabled=False)
    if isinstance(sim_cfg, bool):
        if not sim_cfg:
            return ExecutionSimConfig(enabled=False)
        sim_cfg = {"enabled": True}
    if not isinstance(sim_cfg, Mapping):
        raise ValueError("backtest.execution_sim must be a mapping or boolean.")

    record_sell_attempts = sim_cfg.get("record_sell_attempts", False)
    if type(record_sell_attempts) is not bool:
        raise ValueError("record_sell_attempts must be bool")
    enabled = bool(sim_cfg.get("enabled", False))
    if not enabled:
        return ExecutionSimConfig(enabled=False, record_sell_attempts=record_sell_attempts)

    portfolio_value = _coerce_positive_float(
        sim_cfg.get("portfolio_value", default_portfolio_value),
        label="execution_sim.portfolio_value",
    )
    participation_rate = _coerce_positive_float(
        sim_cfg.get("participation_rate", sim_cfg.get("participation", 0.05)),
        label="execution_sim.participation_rate",
    )
    liquidity_notional_multiplier = _coerce_positive_float(
        sim_cfg.get("liquidity_notional_multiplier", 1.0),
        label="execution_sim.liquidity_notional_multiplier",
    )
    liquidity_cols = _resolve_liquidity_cols(
        cast("Mapping[str, Any]", sim_cfg),
        default_liquidity_col=default_liquidity_col,
    )
    buy_max_days = _coerce_positive_int(
        sim_cfg.get("buy_max_days", 5),
        label="execution_sim.buy_max_days",
    )
    sell_max_days = _resolve_sell_max_days(sim_cfg.get("sell_max_days", 10))
    zero_fill_abort_days_buy_raw = sim_cfg.get("zero_fill_abort_days_buy", 5)
    if zero_fill_abort_days_buy_raw is None:
        zero_fill_abort_days_buy = None
    else:
        zero_fill_abort_days_buy = _coerce_positive_int(
            zero_fill_abort_days_buy_raw,
            label="execution_sim.zero_fill_abort_days_buy",
        )

    unfilled_buy_action = str(sim_cfg.get("unfilled_buy_action", "keep_cash")).strip().lower()
    if unfilled_buy_action != "keep_cash":
        raise ValueError("execution_sim.unfilled_buy_action must be 'keep_cash'.")
    unfilled_sell_action = str(sim_cfg.get("unfilled_sell_action", "keep_position")).strip().lower()
    if unfilled_sell_action != "keep_position":
        raise ValueError("execution_sim.unfilled_sell_action must be 'keep_position'.")

    market_rules = _resolve_market_rule_config(sim_cfg)

    return ExecutionSimConfig(
        enabled=True,
        record_sell_attempts=record_sell_attempts,
        portfolio_value=portfolio_value,
        participation_rate=participation_rate,
        liquidity_cols=liquidity_cols,
        liquidity_notional_multiplier=liquidity_notional_multiplier,
        buy_max_days=buy_max_days,
        sell_max_days=sell_max_days,
        zero_fill_abort_days_buy=zero_fill_abort_days_buy,
        unfilled_buy_action=unfilled_buy_action,
        unfilled_sell_action=unfilled_sell_action,
        sell_round_lot=sim_cfg.get("sell_round_lot"),
        valuation_policy=sim_cfg.get("valuation_policy", "current_mark_only"),
        valuation_suspension_col=sim_cfg.get("valuation_suspension_col"),
        valuation_max_stale_sessions=sim_cfg.get("valuation_max_stale_sessions"),
        round_lot=market_rules.round_lot,
        enforce_t1=market_rules.enforce_t1,
        enforce_price_limits=market_rules.enforce_price_limits,
        enforce_listing_status=market_rules.enforce_listing_status,
        limit_up_col=market_rules.limit_up_col,
        limit_down_col=market_rules.limit_down_col,
        listing_status_col=market_rules.listing_status_col,
        lot_tolerance=market_rules.lot_tolerance,
    )


def _resolve_market_rule_config(config: Mapping[str, Any]) -> _MarketRuleConfig:
    round_lot_raw = config.get("round_lot")
    round_lot = (
        None
        if round_lot_raw is None
        else _coerce_positive_int(round_lot_raw, label="execution_sim.round_lot")
    )
    lot_tolerance = float(cast("float", config.get("lot_tolerance", 1e-6)))
    if not np.isfinite(lot_tolerance) or lot_tolerance < 0:
        raise ValueError("execution_sim.lot_tolerance must be >= 0.")
    return _MarketRuleConfig(
        round_lot=round_lot,
        enforce_t1=bool(config.get("enforce_t1", False)),
        enforce_price_limits=bool(config.get("enforce_price_limits", False)),
        enforce_listing_status=bool(config.get("enforce_listing_status", False)),
        limit_up_col=_coerce_optional_str(config.get("limit_up_col")),
        limit_down_col=_coerce_optional_str(config.get("limit_down_col")),
        listing_status_col=_coerce_optional_str(config.get("listing_status_col")),
        lot_tolerance=lot_tolerance,
    )


def required_execution_sim_columns(
    config: ExecutionSimConfig,
    *,
    price_col: str,
    tradable_col: str | None,
) -> set[str]:
    del tradable_col
    if not config.enabled:
        return set()
    columns = {str(price_col), *config.liquidity_cols}
    if config.valuation_policy == "suspended_last_quote":
        columns.add(str(config.valuation_suspension_col))
    if config.enforce_price_limits:
        columns.update(column for column in (config.limit_up_col, config.limit_down_col) if column)
    if config.enforce_listing_status and config.listing_status_col:
        columns.add(config.listing_status_col)
    return {col for col in columns if col}


def describe_execution_sim_config(config: ExecutionSimConfig) -> dict[str, Any]:
    return {
        **({"record_sell_attempts": True} if config.record_sell_attempts else {}),
        "valuation_policy": config.valuation_policy,
        "valuation_suspension_col": config.valuation_suspension_col,
        "valuation_max_stale_sessions": config.valuation_max_stale_sessions,
        "enabled": bool(config.enabled),
        "portfolio_value": float(config.portfolio_value),
        "participation_rate": float(config.participation_rate),
        "liquidity_cols": list(config.liquidity_cols),
        "liquidity_notional_multiplier": float(config.liquidity_notional_multiplier),
        "buy_max_days": int(config.buy_max_days),
        "sell_max_days": config.sell_max_days,
        "zero_fill_abort_days_buy": config.zero_fill_abort_days_buy,
        "unfilled_buy_action": config.unfilled_buy_action,
        "unfilled_sell_action": config.unfilled_sell_action,
        "round_lot": config.round_lot,
        "sell_round_lot": config.sell_round_lot,
        "enforce_t1": bool(config.enforce_t1),
        "enforce_price_limits": bool(config.enforce_price_limits),
        "enforce_listing_status": bool(config.enforce_listing_status),
        "limit_up_col": config.limit_up_col,
        "limit_down_col": config.limit_down_col,
        "listing_status_col": config.listing_status_col,
        "lot_tolerance": float(config.lot_tolerance),
    }


def _coerce_optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _resolve_liquidity_cols(
    cfg: Mapping[str, Any],
    *,
    default_liquidity_col: str,
) -> tuple[str, ...]:
    raw_cols = cfg.get("liquidity_cols")
    if raw_cols is None:
        raw_cols = [cfg.get("liquidity_col", default_liquidity_col)]
    elif isinstance(raw_cols, str):
        raw_cols = [raw_cols]
    else:
        raw_cols = list(raw_cols)

    if bool(cfg.get("cap_daily_amount", True)):
        daily_col = str(cfg.get("daily_amount_col", "amount")).strip()
        if daily_col:
            raw_cols.append(daily_col)

    cols = [str(col).strip() for col in raw_cols if str(col).strip()]
    cols = list(dict.fromkeys(cols))
    if not cols:
        raise ValueError("execution_sim.liquidity_cols must not be empty.")
    return tuple(cols)


def _resolve_sell_max_days(value: object) -> int | str:
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {SELL_UNTIL_NEXT_REBALANCE, "until_next", "next_rebalance"}:
            return SELL_UNTIL_NEXT_REBALANCE
    return _coerce_positive_int(value, label="execution_sim.sell_max_days")


def _coerce_positive_float(value: Any, *, label: str) -> float:
    number = float(value)
    if not np.isfinite(number) or number <= 0:
        raise ValueError(f"{label} must be > 0.")
    return number


def _coerce_positive_int(value: Any, *, label: str) -> int:
    number = int(value)
    if number <= 0:
        raise ValueError(f"{label} must be a positive integer.")
    return number


def _validate_valuation_selectors(
    config: ExecutionSimConfig,
    *,
    price_col: str,
    tradable_col: str | None = None,
    buy_tradable_col: str | None = None,
    sell_tradable_col: str | None = None,
    limit_up_col: str | None = None,
    limit_down_col: str | None = None,
    listing_status_col: str | None = None,
) -> tuple[str, ...]:
    """Bind suspension evidence to a column separate from execution inputs.

    Keep the projection's reserved selectors with prepared tables: replay kwargs
    alone cannot prove which control columns those tables actually contain.
    """
    columns = {"trade_date", "symbol", price_col, *config.liquidity_cols}
    columns.update(
        column
        for column in (
            tradable_col,
            buy_tradable_col,
            sell_tradable_col,
            limit_up_col,
            limit_down_col,
            listing_status_col,
            config.limit_up_col,
            config.limit_down_col,
            config.listing_status_col,
        )
        if column is not None
    )
    if (
        config.valuation_policy == "suspended_last_quote"
        and config.valuation_suspension_col in columns
    ):
        raise ValueError(
            "valuation suspension requires a separate column from all execution inputs"
        )
    return tuple(sorted(columns))
