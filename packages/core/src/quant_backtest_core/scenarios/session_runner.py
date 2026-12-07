"""Independent multi-decision paths using the existing minute financial session."""

from __future__ import annotations

import copy
import hashlib
from collections.abc import Callable, Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any

from quant_backtest_engine.product import (
    ArtifactRef,
    FailureInfo,
    ScenarioIdentity,
    manifest_to_json,
    parse_manifest,
    result_to_json,
)

from ..artifacts import json_bytes, resolve_local, write_new
from ..backends.protocol import BackendContext
from ..sessions.minute import MinuteFinancialSession
from .causal import CausalPolicy, MarketPolicy
from .contracts import FAMILIES, ScenarioAttempt, ScenarioCase, decode, digest, plain
from .runner import _callback_source, _no_alias, _read, _verify_captured


def _snapshot(case: ScenarioCase, root: Path) -> dict[str, Any]:
    wire: dict[str, Any] = manifest_to_json(case.manifest)
    if wire["scenario"] not in (None, plain(case.identity)):
        raise ValueError("case and manifest scenario identities conflict")
    if case.identity.family not in FAMILIES or case.identity.forecast_mode != "recomputed":
        raise ValueError("session scenarios require a supported recomputed scenario")
    if (wire["backend_id"], wire["input_schema"]) != ("python.minute", "minute-input.v1"):
        raise ValueError("session scenarios require python.minute/minute-input.v1")
    if wire["forecast"] is not None or wire["risk"] is not None:
        raise ValueError("session scenarios do not accept forecast or risk artifacts")
    if wire["policy"] is None or wire["policy"]["config"]:
        raise ValueError("session scenarios require an explicit empty-config local policy identity")
    captured: list[dict[str, Any]] = []

    def capture(reference: dict[str, Any], pointer: str) -> Any:
        ref = ArtifactRef(**reference)
        raw = _read(ref, root)
        snapshot = ArtifactRef("artifacts/" + ref.sha256 + ".json", ref.sha256, ref.media_type)
        captured.append(
            {"pointer": pointer, "reference": reference, "snapshot": plain(snapshot), "bytes": raw}
        )
        return decode(raw)

    capture(wire["calendar"], "/calendar")
    wire["calendar"] = captured[-1]["snapshot"]
    for name, reference in wire["inputs"].items():
        wire["inline_inputs"][name] = capture(reference, "/inputs/" + name)
    wire["inputs"] = {}
    for name, tape in wire["tapes"].items():
        if isinstance(tape, dict):
            wire["tapes"][name] = capture(tape, "/tapes/" + name)
    wire["scenario"] = None
    parse_manifest(wire)
    schedule: dict[str, str] = {}
    for row in wire["inline_inputs"]["targets"]:
        decision = row["decision_time"]
        if row.get("information_time") != decision:
            raise ValueError("session scenario information_time must equal decision_time")
        if Decimal(row["weight"]) != 0:
            raise ValueError("session scenario schedules require zero placeholder weights")
        if decision in schedule and schedule[decision] != row["entry_time"]:
            raise ValueError("session scenarios require one entry per decision clock")
        schedule[decision] = row["entry_time"]
    return {"executed": wire, "captured": captured}


def _save(root: Path, uri: str, raw: bytes, media: str = "application/json") -> ArtifactRef:
    write_new(resolve_local(root, uri), raw)
    return ArtifactRef(uri, hashlib.sha256(raw).hexdigest(), media)


def run_session_scenarios(
    cases: Sequence[ScenarioCase],
    *,
    context: BackendContext,
    policy_factory: Callable[[ScenarioIdentity], MarketPolicy],
) -> tuple[ScenarioAttempt, ...]:
    """Sequential multi-decision paths, fresh policies, causal bar-close inputs.

    Factories and policies are trusted local code. Neither receives future input
    manifests through this API. Hidden globals, closures and shared subobjects are
    not sandboxed. Use a new output root; cancellations propagate immediately.
    """
    cases = tuple(
        ScenarioCase(
            ScenarioIdentity(**plain(case.identity)),
            parse_manifest(manifest_to_json(case.manifest)),
        )
        for case in cases
    )
    snapshots: list[dict[str, Any] | Exception] = []
    for case in cases:
        try:
            snapshots.append(_snapshot(case, context.artifact_root))
        except Exception as exc:
            snapshots.append(exc)
    attempts = []
    seen: set[str] = set()
    policies: list[MarketPolicy] = []  # Strong references prevent object-id recycling.
    for case, snapshot in zip(cases, snapshots, strict=True):
        namespace = "session-case-" + digest(plain(case.identity))
        evidence: dict[str, Any] = {
            "schema": "scenario-session-composition.v1",
            "identity": plain(case.identity),
            "original_manifest": manifest_to_json(case.manifest),
            "original_manifest_sha256": digest(manifest_to_json(case.manifest)),
            "executed_manifest": None,
            "executed_manifest_sha256": None,
            "source_artifacts": [],
            "policy": None,
            "decisions": [],
            "last_successful_checkpoint": None,
            "checkpoint_scope": "exact-input-session-only; no counterfactual restore",
            "availability": "synthetic-bar-close-convention.v1; not observed arrival",
            "trust": "trusted local factory/policy; hidden dependencies and shared subobjects unverified",
            "lineage": "declared scenario identity; transformation and calibration unverified",
            "result": None,
            "status": "failed",
            "failure": None,
            "stage": "snapshot",
        }
        result, failure, composition = None, None, None
        session = None
        reserved = False
        try:
            _no_alias(context.output_root)
            _no_alias(context.artifact_root)
            output, inputs = context.output_root.resolve(), context.artifact_root.resolve()
            if output.is_relative_to(inputs) or inputs.is_relative_to(output):
                raise ValueError("scenario source and output roots must be disjoint")
            if case.identity.id in seen:
                raise ValueError("duplicate scenario id")
            seen.add(case.identity.id)
            destination = resolve_local(context.output_root, namespace)
            _no_alias(context.output_root / namespace)
            destination.mkdir(parents=True, exist_ok=False)
            reserved = True
            if isinstance(snapshot, Exception):
                raise snapshot
            sources = destination / "sources"
            sources.mkdir()
            for record in snapshot["captured"]:
                path = resolve_local(sources, record["snapshot"]["uri"])
                if not path.exists():
                    write_new(path, record["bytes"])
            evidence["source_artifacts"] = [
                {k: v for k, v in record.items() if k != "bytes"} for record in snapshot["captured"]
            ]
            evidence["executed_manifest"] = copy.deepcopy(snapshot["executed"])
            evidence["executed_manifest_sha256"] = digest(snapshot["executed"])
            _verify_captured(snapshot["captured"], context.artifact_root, sources)
            evidence["stage"] = "policy-factory"
            policy = policy_factory(case.identity)
            if any(policy is previous for previous in policies):
                raise ValueError("policy_factory must return a fresh policy for every scenario")
            policies.append(policy)
            source, source_path, source_bytes = _callback_source(policy)  # type: ignore[arg-type]
            if source_bytes is not None:
                write_new(sources / "policy.py", source_bytes)
            evidence["policy"] = {
                "source": source,
                "initial_state": plain(policy.state()),
                "initial_state_sha256": digest(policy.state()),
            }
            wrapper = CausalPolicy(policy, snapshot["executed"]["inline_inputs"]["bars"], source)
            evidence["decisions"] = wrapper.decisions
            _verify_captured(snapshot["captured"], context.artifact_root, sources)
            evidence["stage"] = "owner"
            owner_context = BackendContext(
                sources, destination / "execution", context.rust_executable, context.rust_sha256
            )
            session = MinuteFinancialSession(
                parse_manifest(snapshot["executed"]), owner_context, wrapper
            )
            result = session.finish()
            _verify_captured(snapshot["captured"], context.artifact_root, sources)
            if source_path is not None and source_path.read_bytes() != source_bytes:
                raise ValueError("observed policy implementation source mutation")
            evidence.update(result=result_to_json(result), status="completed", stage="completed")
        except Exception as exc:
            failure = FailureInfo(
                type(exc).__name__, str(exc) or type(exc).__name__, evidence["stage"], None
            )
            evidence.update(status="failed", failure=plain(failure))
        if reserved:
            try:
                if session is not None:
                    evidence["last_successful_checkpoint"] = plain(
                        _save(
                            context.output_root,
                            namespace + "/last-checkpoint.json",
                            session.last_successful_checkpoint,
                        )
                    )
                composition = _save(
                    context.output_root, namespace + "/receipt.json", json_bytes(evidence)
                )
            except Exception as exc:
                if failure is None:
                    failure = FailureInfo(
                        type(exc).__name__, str(exc) or type(exc).__name__, "receipt", None
                    )
        attempts.append(
            ScenarioAttempt(
                case.identity,
                "failed" if failure else "completed",
                result,
                failure,
                composition=composition,
            )
        )
    return tuple(attempts)
