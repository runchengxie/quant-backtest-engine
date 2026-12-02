"""Optional observations of native raw-share sell branches; no financial state."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np
import pandas as pd

if TYPE_CHECKING:
    from .models import _NavOrder

SCHEMA_VERSION = "daily.raw-sell-attempt.v1"
_TEXT = (
    "schema_version",
    "order_key",
    "attempt_key",
    "trade_date",
    "phase",
    "symbol",
    "side",
    "outcome",
    "stop_stage",
    "reason_code",
    "reservation_status",
)
_NUMERIC = (
    "original_requested_quantity",
    "original_requested_notional",
    "pre_trade_shares",
    "pre_trade_sellable_shares",
    "remaining_request_quantity",
    "remaining_request_notional",
    "capacity_notional",
    "capacity_quantity",
    "pre_lot_quantity",
    "post_lot_quantity",
    "actual_fill_quantity",
    "observed_execution_price",
    "filled_notional",
    "reserved_shares",
)


class SellAttemptRecorder:
    """Run-local only: callers bind keys to their source/input/run receipt."""

    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self._ordinals: dict[tuple[str, str], int] = {}

    def begin(self, order: _NavOrder, day: pd.Timestamp) -> dict[str, Any]:
        from .orders_nav_fees import _nav_fee_order_id

        key = _nav_fee_order_id(order)
        session = day.strftime("%Y-%m-%d")
        ordinal = self._ordinals.get((key, session), 0) + 1
        self._ordinals[key, session] = ordinal
        return {
            **dict.fromkeys(_NUMERIC),
            "schema_version": SCHEMA_VERSION,
            "order_key": key,
            "attempt_key": f"{key}/{session}/{ordinal}",
            "trade_date": session,
            "phase": "native_sell_attempt",
            "attempt_ordinal": ordinal,
            "symbol": order.symbol,
            "side": "sell",
            "original_requested_quantity": order.requested_quantity,
            "original_requested_notional": order.requested_notional,
            "remaining_request_notional": order.remaining_notional,
            "reservation_status": "unsupported",
            "actual_fill_quantity": 0.0,
            "filled_notional": 0.0,
        }

    def finish(self, row: dict[str, Any], stage: str, reason: str) -> None:
        row.update(
            stop_stage=stage,
            reason_code=reason,
            outcome="filled" if reason == "filled" else "not_filled",
        )
        self.rows.append(row)

    def frame(self) -> pd.DataFrame:
        data: dict[str, pd.Series] = {
            name: pd.Series([row.get(name) for row in self.rows], dtype="str") for name in _TEXT
        }
        data["attempt_ordinal"] = pd.Series(
            [row["attempt_ordinal"] for row in self.rows], dtype="uint32"
        )
        for name in _NUMERIC:
            values = [row.get(name) for row in self.rows]
            data[name] = pd.Series(
                [float(v) if v is not None and np.isfinite(v) else np.nan for v in values],
                dtype="float64",
            )
        return pd.DataFrame(data)

    def metadata(self) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "scope": "adjusted_mode_raw_share_sell",
            "row_count": len(self.rows),
            "reservation_status": "unsupported",
            "key_scope": "run_local_requires_outer_run_identity",
            "failure_trace_persistence": "not_guaranteed",
        }
