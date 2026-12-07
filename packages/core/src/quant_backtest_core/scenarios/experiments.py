"""Content-bound factorial sensitivity experiments, without durable job scheduling."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from quant_backtest_engine.product import (
    ArtifactRef,
    JsonValue,
    PolicyRef,
    ScenarioIdentity,
    manifest_to_json,
    parse_manifest,
    result_to_json,
)

from ..artifacts import json_bytes, write_new
from ..backends.protocol import BackendContext
from ..sessions.protocol import freeze
from .causal import MarketPolicy
from .contracts import ScenarioAttempt, ScenarioCase, digest, plain
from .random_streams import RandomStream
from .runner import _no_alias
from .session_runner import run_session_scenarios


def _key(value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("experiment axes require nonempty semantic keys")


@dataclass(frozen=True, slots=True)
class ExecutionCondition:
    key: str
    settings: Mapping[str, JsonValue]

    def __post_init__(self) -> None:
        _key(self.key)
        if not isinstance(self.settings, Mapping) or set(self.settings) - {
            "config",
            "impact",
            "report_delay_seconds",
        }:
            raise ValueError(
                "execution overrides support config, impact and report_delay_seconds only"
            )
        if "config" in self.settings and not isinstance(self.settings["config"], Mapping):
            raise ValueError("execution config must be a mapping")
        json_bytes(plain(self.settings))
        object.__setattr__(self, "settings", freeze(self.settings))


@dataclass(frozen=True, slots=True)
class PolicyVariant:
    key: str
    policy: PolicyRef

    def __post_init__(self) -> None:
        _key(self.key)
        if not isinstance(self.policy, PolicyRef) or self.policy.config:
            raise ValueError("policy variant requires a typed empty-config local policy reference")


@dataclass(frozen=True, slots=True)
class TrialContext:
    identity: ScenarioIdentity
    market_key: str
    execution_key: str
    policy_key: str
    market_stream: RandomStream
    execution_stream: RandomStream
    policy_stream: RandomStream


@dataclass(frozen=True, slots=True)
class ExperimentCell:
    cell_id: str
    market_key: str
    execution_key: str
    policy_key: str
    case: ScenarioCase
    trial: TrialContext


def _cell_wire(cell: ExperimentCell) -> dict[str, Any]:
    return {
        "cell_id": cell.cell_id,
        "market_key": cell.market_key,
        "execution_key": cell.execution_key,
        "policy_key": cell.policy_key,
        "identity": plain(cell.case.identity),
        "manifest": manifest_to_json(cell.case.manifest),
        "streams": {
            name: {"stream_id": stream.stream_id, "derived_seed": stream.derived_seed}
            for name, stream in (
                ("market", cell.trial.market_stream),
                ("execution", cell.trial.execution_stream),
                ("policy", cell.trial.policy_stream),
            )
        },
    }


def _plan_id(experiment_id: str, seed: int, cells: tuple[ExperimentCell, ...]) -> str:
    return digest(["scenario-experiment.v1", experiment_id, seed, [_cell_wire(c) for c in cells]])


@dataclass(frozen=True, slots=True)
class ExperimentPlan:
    experiment_id: str
    seed: int
    cells: tuple[ExperimentCell, ...]
    plan_id: str

    def __post_init__(self) -> None:
        _key(self.experiment_id)
        if type(self.seed) is not int or not isinstance(self.cells, tuple) or not self.cells:
            raise ValueError("experiment requires an integer seed and nonempty immutable cells")
        keys = [(c.market_key, c.execution_key, c.policy_key) for c in self.cells]
        if keys != sorted(set(keys)) or len({c.cell_id for c in self.cells}) != len(self.cells):
            raise ValueError("experiment cells must be canonical and unique")
        if len(keys) != len({k[0] for k in keys}) * len({k[1] for k in keys}) * len(
            {k[2] for k in keys}
        ):
            raise ValueError("experiment cells must cover the complete factorial matrix")
        for cell in self.cells:
            for key in (cell.market_key, cell.execution_key, cell.policy_key):
                _key(key)
            if (cell.trial.market_key, cell.trial.execution_key, cell.trial.policy_key) != (
                cell.market_key,
                cell.execution_key,
                cell.policy_key,
            ):
                raise ValueError("trial axis keys differ from admitted cell")
            expected_streams = (
                RandomStream(self.seed, (self.experiment_id, "market", cell.market_key)),
                RandomStream(
                    self.seed,
                    (self.experiment_id, "execution", cell.market_key, cell.execution_key),
                ),
                RandomStream(
                    self.seed,
                    (
                        self.experiment_id,
                        "policy",
                        cell.market_key,
                        cell.execution_key,
                        cell.policy_key,
                    ),
                ),
            )
            if (
                cell.trial.market_stream,
                cell.trial.execution_stream,
                cell.trial.policy_stream,
            ) != expected_streams or cell.case.identity.seed != expected_streams[1].derived_seed:
                raise ValueError("trial streams must preserve canonical external shock sharing")
        if any(
            c.cell_id != c.case.identity.id or c.trial.identity != c.case.identity
            for c in self.cells
        ):
            raise ValueError("experiment cell identity mismatch")
        if self.plan_id != _plan_id(self.experiment_id, self.seed, self.cells):
            raise ValueError("experiment plan content identity mismatch")


@dataclass(frozen=True, slots=True)
class ExperimentRun:
    plan: ExperimentPlan
    attempts: tuple[ScenarioAttempt, ...]
    admission: ArtifactRef
    result_artifact: ArtifactRef

    def __post_init__(self) -> None:
        if len(self.attempts) != len(self.plan.cells) or any(
            attempt.identity != cell.case.identity
            for cell, attempt in zip(self.plan.cells, self.attempts, strict=True)
        ):
            raise ValueError("experiment attempts must cover every planned cell in order")


def build_experiment(
    markets: Mapping[str, ScenarioCase],
    executions: Sequence[ExecutionCondition],
    policies: Sequence[PolicyVariant],
    *,
    seed: int,
    experiment_id: str,
) -> ExperimentPlan:
    """Cross already execution-ready market cases; do not infer missing market semantics."""
    _key(experiment_id)
    if type(seed) is not int or not markets or not executions or not policies:
        raise ValueError("experiment requires an integer seed and nonempty axes")
    for key in markets:
        _key(key)
    if len({e.key for e in executions}) != len(executions) or len({p.key for p in policies}) != len(
        policies
    ):
        raise ValueError("duplicate experiment axis key")
    cells = []
    for market_key, market in sorted(markets.items()):
        original: dict[str, Any] = manifest_to_json(market.manifest)
        if market.identity.forecast_mode != "recomputed" or (
            original["backend_id"],
            original["input_schema"],
        ) != ("python.minute", "minute-input.v1"):
            raise ValueError("experiments require recomputed minute scenario cases")
        if original["scenario"] not in (None, plain(market.identity)):
            raise ValueError("market case identity conflicts with manifest")
        market_stream = RandomStream(seed, (experiment_id, "market", market_key))
        for execution in sorted(executions, key=lambda e: e.key):
            external = RandomStream(seed, (experiment_id, "execution", market_key, execution.key))
            for policy in sorted(policies, key=lambda p: p.key):
                wire: dict[str, Any] = manifest_to_json(market.manifest)
                for name, value in plain(execution.settings).items():
                    if name == "config":
                        wire["settings"]["config"].update(value)
                    else:
                        wire["settings"][name] = value
                wire["policy"] = plain(policy.policy)
                transform = digest(
                    [
                        "scenario-experiment-cell.v1",
                        experiment_id,
                        seed,
                        market_key,
                        execution.key,
                        policy.key,
                        plain(market.identity),
                        wire,
                    ]
                )
                identity = ScenarioIdentity(
                    "cell-" + transform,
                    market.identity.family,
                    external.derived_seed,
                    market.identity.base_input_sha256,
                    transform,
                    "recomputed",
                )
                wire["scenario"] = plain(identity)
                case = ScenarioCase(identity, parse_manifest(wire))
                trial = TrialContext(
                    identity,
                    market_key,
                    execution.key,
                    policy.key,
                    market_stream,
                    external,
                    RandomStream(
                        seed, (experiment_id, "policy", market_key, execution.key, policy.key)
                    ),
                )
                cells.append(
                    ExperimentCell(identity.id, market_key, execution.key, policy.key, case, trial)
                )
    frozen = tuple(cells)
    return ExperimentPlan(experiment_id, seed, frozen, _plan_id(experiment_id, seed, frozen))


def run_experiment(
    plan: ExperimentPlan,
    *,
    context: BackendContext,
    policy_factories: Mapping[str, Callable[[TrialContext], MarketPolicy]],
) -> ExperimentRun:
    """Persist complete admission, then run independently; cancellation stays cancellation."""
    expected = {c.policy_key for c in plan.cells}
    if set(policy_factories) != expected or any(not callable(f) for f in policy_factories.values()):
        raise ValueError("policy factories must exactly cover planned policy keys")
    factories = dict(policy_factories)
    _no_alias(context.output_root)
    _no_alias(context.artifact_root)
    output, inputs = context.output_root.resolve(), context.artifact_root.resolve()
    if output.is_relative_to(inputs) or inputs.is_relative_to(output):
        raise ValueError("experiment source and output roots must be disjoint")
    context.output_root.mkdir(parents=True, exist_ok=False)

    def save(uri: str, value: Any) -> ArtifactRef:
        raw = json_bytes(value)
        import hashlib

        write_new(context.output_root / uri, raw)
        return ArtifactRef(uri, hashlib.sha256(raw).hexdigest(), "application/json")

    admission = save(
        "experiment-plan.json",
        {
            "schema": "scenario-experiment.v1",
            "plan_id": plan.plan_id,
            "experiment_id": plan.experiment_id,
            "seed": plan.seed,
            "cells": [_cell_wire(c) for c in plan.cells],
            "scope": "synthetic factorial sensitivity; streams explicitly consumed by caller; not a scheduler",
        },
    )
    lookup = {c.cell_id: c for c in plan.cells}

    def factory(identity: ScenarioIdentity) -> MarketPolicy:
        cell = lookup[identity.id]
        return factories[cell.policy_key](cell.trial)

    try:
        attempts = run_session_scenarios(
            [c.case for c in plan.cells], context=context, policy_factory=factory
        )
    except BaseException as exc:
        # Admission and completed case receipts survive; never fabricate attempts
        # for cancelled/unstarted cells. Runtime owns durable recovery/scheduling.
        try:
            save(
                "experiment-interrupted.json",
                {
                    "schema": "scenario-experiment-interrupted.v1",
                    "plan_id": plan.plan_id,
                    "error_type": type(exc).__name__,
                    "completed_receipts": "inspect each planned case namespace",
                },
            )
        except Exception:
            pass  # The original cancellation/error remains authoritative.
        raise
    artifact = save(
        "experiment-result.json",
        {
            "schema": "scenario-experiment-result.v1",
            "plan_id": plan.plan_id,
            "admission": plain(admission),
            "attempts": [
                {
                    "cell_id": c.cell_id,
                    "status": a.status,
                    "identity": plain(a.identity),
                    "failure": plain(a.failure),
                    "composition": plain(a.composition),
                    "result": result_to_json(a.result) if a.result else None,
                }
                for c, a in zip(plan.cells, attempts, strict=True)
            ],
        },
    )
    return ExperimentRun(plan, attempts, admission, artifact)
