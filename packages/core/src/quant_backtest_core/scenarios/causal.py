"""Immutable causal market inputs for explicitly trusted local policies."""

from __future__ import annotations

import hashlib
from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from importlib import import_module
from typing import Any, Protocol

from quant_backtest_engine.product import JsonValue, ProductManifest
from quant_backtest_engine.product.validation import _decimal, _ns

from ..artifacts import json_bytes
from ..backends.protocol import BackendContext
from ..sessions.protocol import LocalPolicy, SessionObservation, freeze
from .contracts import digest, plain


@dataclass(frozen=True, slots=True)
class MarketView:
    """Synthetic bar-close availability; not observed vendor arrival times."""

    as_of_ns: str
    bars: tuple[Mapping[str, JsonValue], ...]

    def __post_init__(self) -> None:
        _ns(self.as_of_ns, "market as_of_ns")
        for row in self.bars:
            instant = row["time"]
            if not isinstance(instant, str):
                raise ValueError("bar time must be a UTC nanosecond string")
            _ns(instant, "bar time")
            if int(instant) > int(self.as_of_ns):
                raise ValueError("future bar in market view")
        object.__setattr__(self, "bars", freeze(self.bars))


class _MarketHistory:
    """One immutable tape per distinct market, with a sequential evidence cache."""

    def __init__(self, bars: list[dict[str, Any]]) -> None:
        ordered = sorted(bars, key=lambda row: (int(row["time"]), row["symbol"]))
        for row in ordered:
            _ns(row["time"], "bar time")
        self.bars = freeze(ordered)
        self.times = tuple(int(row["time"]) for row in ordered)
        self._encoded = bytearray()
        self._prefix = hashlib.sha256(b"[")
        self._ends = [0]
        self._summaries: dict[str, tuple[str, str]] = {}

    def observe(self, clock: str) -> tuple[MarketView, str, str]:
        _ns(clock, "market as_of_ns")
        end = bisect_right(self.times, int(clock))
        # Only hand the callback an immutable prefix, never the backing tape.
        # Construction already validated and froze every row. The upper bound
        # above enforces the same visibility invariant as MarketView.__post_init__.
        view = object.__new__(MarketView)
        object.__setattr__(view, "as_of_ns", clock)
        object.__setattr__(view, "bars", self.bars[:end])
        if clock not in self._summaries:
            for i in range(len(self._ends) - 1, end):
                chunk = (b"," if i else b"") + json_bytes(plain(self.bars[i]))[:-1]
                self._encoded.extend(chunk)
                self._prefix.update(chunk)
                self._ends.append(len(self._encoded))
            visible = memoryview(self._encoded)[: self._ends[end]]
            # v1 starts with the changing clock. Keep its exact canonical bytes.
            legacy = hashlib.sha256(b'{"as_of_ns":' + json_bytes(clock)[:-1] + b',"bars":[')
            legacy.update(visible)
            legacy.update(b"]}\n")
            if end == len(self._ends) - 1:
                prefix = self._prefix.copy()
            else:
                # A later sibling may request an unseen, earlier boundary.
                prefix = hashlib.sha256(b"[")
                prefix.update(visible)
            prefix.update(b"]\n")
            self._summaries[clock] = legacy.hexdigest(), prefix.hexdigest()
        return view, *self._summaries[clock]


class MarketPolicy(Protocol):
    policy_id: str
    version: str
    state_schema: str

    def decide(self, observation: SessionObservation, market: MarketView) -> Mapping[str, str]: ...
    def state(self) -> JsonValue: ...
    def restore_state(self, state: JsonValue) -> None: ...


def _validate_schedule(rows: Sequence[Mapping[str, Any]]) -> None:
    schedule: dict[str, str] = {}
    for row in rows:
        decision = row["decision_time"]
        if row.get("information_time") != decision:
            raise ValueError("session scenario information_time must equal decision_time")
        if Decimal(row["weight"]) != 0:
            raise ValueError("session scenario schedules require zero placeholder weights")
        if decision in schedule and schedule[decision] != row["entry_time"]:
            raise ValueError("session scenarios require one entry per decision clock")
        schedule[decision] = row["entry_time"]


def market_session_policy(
    manifest: ProductManifest, *, context: BackendContext, policy: MarketPolicy
) -> LocalPolicy:
    """Adapt a fresh market policy for ordinary open/step/checkpoint/fork sessions.

    The raw minute manifest must use the causal zero-weight schedule profile.
    Construct a fresh underlying policy and adapter for each independent session.
    """
    from ..backends.minute import prepare
    from .runner import _callback_source

    _, inputs, _ = prepare(manifest, context)
    wire = inputs["loaded"]
    if wire["policy"] is None or wire["policy"]["config"]:
        raise ValueError("market session policy requires an empty-config policy reference")
    _validate_schedule(wire["inline_inputs"]["targets"])
    source, _, _ = _callback_source(policy)  # type: ignore[arg-type]
    return CausalPolicy(policy, wire["inline_inputs"]["bars"], source)


class CausalPolicy:
    """Adapt market decisions to the existing session's single financial owner."""

    def __init__(
        self,
        policy: MarketPolicy,
        bars: list[dict[str, Any]] | _MarketHistory,
        implementation: dict[str, Any],
    ) -> None:
        self.policy = policy
        self.implementation = freeze(implementation)
        self.policy_id, self.version, self.state_schema = (
            policy.policy_id,
            policy.version,
            policy.state_schema,
        )
        self._history = bars if isinstance(bars, _MarketHistory) else _MarketHistory(bars)
        self.bars = self._history.bars
        self.times = self._history.times
        self.decisions: list[dict[str, Any]] = []

    def decide(self, observation: SessionObservation) -> Mapping[str, str]:
        market, market_hash, bars_hash = self._history.observe(observation.as_of_ns)
        # The schedule carries no forecast. Do not expose even its placeholders.
        visible = SessionObservation(
            observation.cursor,
            observation.as_of_ns,
            {k: v for k, v in observation.account.items() if k != "proposed_weights"},
            observation.reports,
        )
        before = digest(self.policy.state())
        weights = self.policy.decide(visible, market)
        if not isinstance(weights, Mapping):
            raise ValueError("market policy must return decimal target weights")
        weights = dict(weights)
        for symbol, weight in weights.items():
            if not isinstance(symbol, str) or not symbol.strip():
                raise ValueError("policy symbols must be nonempty strings")
            _decimal(weight, "weight")
        from .._minute._minute_validation import _validate_target_weights

        pd = import_module("pandas")
        # Reuse owner range/sum semantics even when its pending gate will return
        # no order. Dummy ordered clocks here validate weights only; real schedule
        # clocks have already been validated by the owner.
        _validate_target_weights(
            pd.DataFrame(
                [
                    {"weight": float(w), "decision_time": 0, "entry_time": 1}
                    for w in weights.values()
                ],
                columns=["weight", "decision_time", "entry_time"],
            )
        )
        self.decisions.append(
            {
                "as_of_ns": market.as_of_ns,
                "market_sha256": market_hash,
                "bars_sha256": bars_hash,
                "bar_count": len(market.bars),
                "observation": plain(visible),
                "observation_sha256": digest(plain(visible)),
                "weights": weights,
                "weights_sha256": digest(weights),
                "policy_state_before_sha256": before,
                "policy_state_after_sha256": digest(self.policy.state()),
                "blocked_by_pending_reports_or_orders": bool(observation.reports),
            }
        )
        return weights

    def state(self) -> JsonValue:
        return {
            "schema": "scenario-market-policy-state.v1",
            "implementation": plain(self.implementation),
            "state": self.policy.state(),
        }

    def restore_state(self, state: JsonValue) -> None:
        if (
            not isinstance(state, dict)
            or set(state) != {"schema", "implementation", "state"}
            or state["schema"] != "scenario-market-policy-state.v1"
            or state["implementation"] != plain(self.implementation)
        ):
            raise ValueError("market policy checkpoint implementation mismatch")
        self.policy.restore_state(state["state"])
