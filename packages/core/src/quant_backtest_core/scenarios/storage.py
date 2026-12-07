"""Verify saved experiment envelopes and reload results without policy execution."""

from __future__ import annotations

import hashlib
from pathlib import Path

from quant_backtest_engine.product import (
    ArtifactRef,
    FailureInfo,
    ScenarioIdentity,
    parse_manifest,
    parse_result,
    result_to_json,
)

from .contracts import ScenarioAttempt, ScenarioCase, decode, digest, plain, shape
from .experiments import (
    ExperimentCell,
    ExperimentPlan,
    ExperimentRun,
    TrialContext,
    _cell_wire,
)
from .random_streams import RandomStream
from .runner import _no_alias, _read


def load_experiment(root: Path) -> ExperimentRun:
    """Hashes detect accidental changes, not a malicious author rewriting evidence."""
    root = Path(root)
    _no_alias(root)
    _no_alias(root / "experiment-result.json")
    raw_result = (root / "experiment-result.json").read_bytes()
    result = decode(raw_result)
    shape(result, ("schema", "plan_id", "admission", "attempts"))
    if result["schema"] != "scenario-experiment-result.v1":
        raise ValueError("unsupported saved experiment result")
    admission = ArtifactRef(**result["admission"])
    if admission.uri != "experiment-plan.json":
        raise ValueError("saved experiment admission must use its canonical path")
    record = decode(_read(admission, root))
    shape(record, ("schema", "plan_id", "experiment_id", "seed", "cells", "scope"))
    if record["schema"] != "scenario-experiment.v1" or result["plan_id"] != record["plan_id"]:
        raise ValueError("saved experiment plan/result identity mismatch")
    cells = []
    for cell in record["cells"]:
        shape(
            cell,
            (
                "cell_id",
                "market_key",
                "execution_key",
                "policy_key",
                "identity",
                "manifest",
                "streams",
            ),
        )
        identity = ScenarioIdentity(**cell["identity"])
        key, market, execution, policy = (
            record["experiment_id"],
            cell["market_key"],
            cell["execution_key"],
            cell["policy_key"],
        )
        trial = TrialContext(
            identity,
            market,
            execution,
            policy,
            RandomStream(record["seed"], (key, "market", market)),
            RandomStream(record["seed"], (key, "execution", market, execution)),
            RandomStream(record["seed"], (key, "policy", market, execution, policy)),
        )
        restored = ExperimentCell(
            cell["cell_id"],
            market,
            execution,
            policy,
            ScenarioCase(identity, parse_manifest(cell["manifest"])),
            trial,
        )
        if _cell_wire(restored) != cell:
            raise ValueError("saved experiment cell/random-stream identity mismatch")
        cells.append(restored)
    plan = ExperimentPlan(record["experiment_id"], record["seed"], tuple(cells), record["plan_id"])
    if len(result["attempts"]) != len(cells):
        raise ValueError("saved experiment does not cover all planned attempts")
    attempts = []
    for cell, attempt in zip(cells, result["attempts"], strict=True):
        shape(attempt, ("cell_id", "identity", "status", "failure", "composition", "result"))
        if attempt["cell_id"] != cell.cell_id:
            raise ValueError("saved attempt cell identity mismatch")
        failure = FailureInfo(**attempt["failure"]) if attempt["failure"] is not None else None
        composition = (
            ArtifactRef(**attempt["composition"]) if attempt["composition"] is not None else None
        )
        financial = parse_result(attempt["result"]) if attempt["result"] is not None else None
        restored_attempt = ScenarioAttempt(
            ScenarioIdentity(**attempt["identity"]),
            attempt["status"],
            financial,
            failure,
            composition=composition,
        )
        if composition is not None:
            expected = "session-case-" + digest(plain(restored_attempt.identity)) + "/receipt.json"
            if composition.uri != expected:
                raise ValueError("saved composition must identify its own case namespace")
            receipt = decode(_read(composition, root))
            if (
                receipt["identity"] != plain(restored_attempt.identity)
                or receipt["status"] != restored_attempt.status
            ):
                raise ValueError("saved composition identity/status mismatch")
            if (
                financial is not None
                and restored_attempt.status == "completed"
                and receipt["result"] != result_to_json(financial)
            ):
                raise ValueError("saved composition and financial result differ")
        attempts.append(restored_attempt)
    artifact = ArtifactRef(
        "experiment-result.json", hashlib.sha256(raw_result).hexdigest(), "application/json"
    )
    return ExperimentRun(plan, tuple(attempts), admission, artifact)
