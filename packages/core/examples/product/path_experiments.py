"""Installed synthetic full-matrix walkthrough; outputs require a new directory."""

import argparse
import importlib.util
import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

from quant_backtest_engine.product import PolicyRef, manifest_to_json, parse_manifest

from quant_backtest_core.artifacts import json_bytes
from quant_backtest_core.scenarios import (
    ExecutionCondition,
    PolicyVariant,
    analyze_experiment,
    build_experiment,
    load_experiment,
    run_experiment,
)
from quant_backtest_core.scenarios.contracts import digest


class CashAwarePolicy:
    policy_id = "cash-rule"
    version = "v1"
    state_schema = "cash-rule.v1"

    def __init__(self):
        self.calls = 0

    def decide(self, observation, market):
        self.calls += 1
        assert all(int(bar["time"]) <= int(market.as_of_ns) for bar in market.bars)
        return {"A": "1" if Decimal(observation.account["cash"]) >= 500 else "0"}

    def state(self):
        return {"calls": self.calls}

    def restore_state(self, state):
        self.calls = state["calls"]


class HoldCash(CashAwarePolicy):
    def decide(self, observation, market):
        self.calls += 1
        return {"A": "0"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-root", required=True, type=Path)
    root = parser.parse_args().output_root
    root.mkdir(parents=True, exist_ok=False)
    # Reuse the explicit local synthetic fixture, while importing core from the
    # installed environment (this script also runs with python -I).
    source = Path(__file__).with_name("scenarios.py")
    spec = importlib.util.spec_from_file_location("synthetic_scenario_fixture", source)
    fixture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture)
    markets = {}
    for key, volume in (("a", "100"), ("b", "1000")):
        case, context = fixture.fixture(root, identifier=key, close="10")
        wire = manifest_to_json(case.manifest)
        first = wire["inline_inputs"]["targets"][0]
        first["information_time"] = first["decision_time"]
        later = str(int(fixture.FILL) + 60_000_000_000)
        wire["inline_inputs"]["targets"].append(
            {
                **first,
                "information_time": later,
                "decision_time": later,
                "entry_time": str(int(later) + 60_000_000_000),
            }
        )
        bars = wire["inline_inputs"]["bars"]
        for instant in (later, str(int(later) + 240_000_000_000)):
            bars.append(
                {
                    **bars[-1],
                    "time": instant,
                    "interval_start": str(int(instant) - 30_000_000_000),
                    "volume": "0",
                    "amount": "0",
                }
            )
        base_hash = digest(wire)
        bars[2].update(volume=volume, amount=str(int(volume) * 10))
        identity = replace(
            case.identity,
            base_input_sha256=base_hash,
            transformation_sha256=digest({"synthetic_fill_volume": volume}),
        )
        markets[key] = replace(case, identity=identity, manifest=parse_manifest(wire))
    reference = PolicyRef("cash-rule", "v1", "cash-rule.v1", {})
    plan = build_experiment(
        markets,
        [
            ExecutionCondition("normal", {}),
            ExecutionCondition("thin", {"config": {"participation_rate": "0.1"}}),
        ],
        [PolicyVariant("cash", reference), PolicyVariant("trade", reference)],
        seed=17,
        experiment_id="synthetic-paired-demo",
    )
    run = run_experiment(
        plan,
        context=context,
        policy_factories={
            "cash": lambda trial: HoldCash(),
            "trade": lambda trial: CashAwarePolicy(),
        },
    )
    report = analyze_experiment(run, baseline_policy="cash", baseline_execution="normal")
    assert report == analyze_experiment(
        load_experiment(context.output_root), baseline_policy="cash", baseline_execution="normal"
    )
    assert report["completed"] == 8 and report["failed"] == 0
    assert report["policy_comparisons"][0]["metrics"]["filled_notional"]["mean"] == "775"
    assert report["execution_comparisons"][0]["metrics"]["filled_notional"]["mean"] == "-225"
    assert report["interactions"][0]["metrics"]["filled_notional"]["mean"] == "-450"
    (root / "analysis.json").write_bytes(json_bytes(report))
    print(
        json.dumps(
            {
                "plan_id": plan.plan_id,
                "attempts": len(run.attempts),
                "status": "synthetic paired oracle passed",
                "analysis": str(root / "analysis.json"),
            }
        )
    )


if __name__ == "__main__":
    main()
