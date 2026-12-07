"""Opt-in forks of an active minute owner, restricted to future bar values.

This is deliberately separate from restore: the parent's checkpoint and input
binding are never changed. Local policies are trusted to capture their complete
configuration and RNG state in state(), as required for resumable execution.
"""

from __future__ import annotations

import copy
import hashlib
from dataclasses import dataclass
from typing import Any

from quant_backtest_engine.product import ProductManifest, manifest_to_json

from ..artifacts import json_bytes, output_paths
from ..backends.minute import prepare
from ..backends.protocol import BackendContext
from .checkpoint import decode, digest, policy_identity
from .minute import MinuteFinancialSession
from .protocol import LocalPolicy

_MUTABLE = frozenset(
    {"open", "high", "low", "close", "volume", "amount", "up_limit", "down_limit", "tradable"}
)


@dataclass(frozen=True, slots=True)
class BranchReceipt:
    parent_checkpoint_sha256: str
    parent_manifest_sha256: str
    child_manifest_sha256: str
    child_checkpoint_sha256: str
    fork_clock_ns: str
    cursor: int
    schema: str = "minute-session-branch.v1"


@dataclass(frozen=True, slots=True)
class BranchedSession:
    session: MinuteFinancialSession
    receipt: BranchReceipt


def _validate_inputs(
    parent_inputs: dict[str, Any], child_inputs: dict[str, Any], fork: int
) -> None:
    old, new = copy.deepcopy(parent_inputs), copy.deepcopy(child_inputs)
    old_bars = old["loaded"]["inline_inputs"].pop("bars")
    new_bars = new["loaded"]["inline_inputs"].pop("bars")
    old["loaded"].pop("output_uri")
    new["loaded"].pop("output_uri")
    if old != new:
        raise ValueError("branch changes non-bar inputs, configuration or identity")
    if len(old_bars) != len(new_bars):
        raise ValueError("branch changes bar topology")
    for before, after in zip(old_bars, new_bars):
        if before == after:
            continue
        if set(before) != set(after) or any(
            before[k] != after[k] for k in before if k not in _MUTABLE
        ):
            raise ValueError("branch changes bar topology or provenance")
        if int(before["interval_start"]) <= fork:
            raise ValueError("changed bar must start strictly after the fork clock")


def fork_session(
    parent: MinuteFinancialSession,
    manifest: ProductManifest,
    *,
    context: BackendContext,
    policy: LocalPolicy,
) -> BranchedSession:
    """Clone a successful boundary into a fresh owner with validated future bars.

    The fresh policy must have the same implementation and initial state as the
    parent's original policy. Its complete state is then restored at the fork.
    No policy decisions or historical financial events are replayed.
    """
    from ..backtest._minute_checkpoint import _FIELDS, _unwire
    from ..backtest.impact import LinearImpact
    from ..backtest.minute_session import MinuteSession
    from .policies import PolicyBridge

    if type(parent) is not MinuteFinancialSession:
        raise ValueError("branch requires an exact minute financial session")
    parent._healthy()
    owner = parent.owner
    if (
        parent.result is not None
        or owner.finished
        or owner.failed
        or not 0 < owner.cursor < len(owner.simulation.times)
    ):
        raise ValueError("branch requires a healthy active processed boundary")
    if policy is parent.policy or type(policy) is not type(parent.policy):
        raise ValueError("branch requires a fresh policy of the same implementation")
    payload = parent.checkpoint()
    value = decode(payload)
    if payload != parent._checkpoint():
        raise ValueError("parent differs from its last successful checkpoint")
    parent_paths = set(output_paths(parent.manifest.output_uri, parent.context))
    if parent_paths.intersection(output_paths(manifest.output_uri, context)):
        raise ValueError("branch output would overwrite parent output")
    _, parent_inputs, provider = prepare(parent.manifest, parent.context)
    _, child_inputs, child_provider = prepare(manifest, context)
    if provider != parent.provider or child_provider != parent.provider:
        raise ValueError("branch provider/source identity mismatch")
    initial_binding = digest(
        {
            "manifest": manifest_to_json(parent.manifest),
            "inputs": parent_inputs,
            "provider": parent._provider_wire(),
            "policy": policy_identity(policy),
        }
    )
    if initial_binding != parent.binding:
        raise ValueError("branch requires identical initial policy state and source/input binding")
    original_manifest: dict[str, Any] = manifest_to_json(parent.manifest)
    child_manifest: dict[str, Any] = manifest_to_json(manifest)
    for wire in (original_manifest, child_manifest):
        wire.pop("output_uri")
        wire["inline_inputs"].pop("bars", None)
        wire["inputs"].pop("bars", None)
    if original_manifest != child_manifest:
        raise ValueError("branch changes non-bar manifest/source identity")
    fork = owner.simulation.times[owner.cursor - 1]
    _validate_inputs(parent_inputs, child_inputs, int(fork.value))
    child = MinuteFinancialSession(manifest, context, policy)
    if child.owner.simulation.times != owner.simulation.times:
        raise ValueError("branch changes event topology")
    # Enforce the original native decoder, source binding and complete schema on
    # ORIGINAL inputs. Never alter either checkpoint digest or binding.
    state = value["owner_state"]
    policy.restore_state(copy.deepcopy(state["policy"]))
    if json_bytes(policy.state()) != json_bytes(state["policy"]):
        raise ValueError("branch policy state does not round-trip")
    validated = MinuteSession.restore(
        owner.targets,
        owner.bars,
        owner.config,
        state,
        policy=PolicyBridge(policy),
        **owner.tapes,
    )
    if (
        validated.cursor != owner.cursor
        or validated.simulation.times[: owner.cursor] != owner.simulation.times[: owner.cursor]
    ):
        raise ValueError("branch processed prefix mismatch")
    realized = _unwire(state["state"])
    if set(realized) != set(_FIELDS):
        raise ValueError("branch financial checkpoint incomplete")
    for key in _FIELDS:
        setattr(child.owner.simulation, key, realized[key])
    child.owner.simulation.pending = [
        o for o in child.owner.simulation.orders if o["status"] == "pending"
    ]
    child.owner.delivered, child.owner.queue, child.owner.trace = _unwire(state["delivery"])
    child.owner.simulation.impact_model = (
        LinearImpact.restore(state["impact"]) if state["impact"] else None
    )
    child.owner.cursor = owner.cursor
    child.bridge.cursor = owner.cursor
    # Child constructor retains its own future grouped bars/schedules and native
    # input binding; the newly emitted checkpoint truthfully binds child inputs.
    child.last_successful_checkpoint = child._checkpoint()
    child._observation = child._observe()
    if parent.checkpoint() != payload:
        raise ValueError("parent changed while branching")
    return BranchedSession(
        child,
        BranchReceipt(
            hashlib.sha256(payload).hexdigest(),
            parent.manifest_hash,
            child.manifest_hash,
            hashlib.sha256(child.last_successful_checkpoint).hexdigest(),
            str(fork.value),
            owner.cursor,
        ),
    )
