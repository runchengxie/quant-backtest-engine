"""Causal paths through the real minute account; no alternate ledger or matcher."""

import copy
import json
from dataclasses import replace
from decimal import Decimal

import pytest
from quant_backtest_engine.product import manifest_to_json, parse_manifest
from test_scenario_runner import DECISION, ENTRY, FILL, artifact, fixture


def session_fixture(tmp_path, identifier="full", volume="1000"):
    case, context = fixture(tmp_path, identifier)
    wire = manifest_to_json(case.manifest)
    wire["policy"] = {
        "id": "cash-rule",
        "version": "v1",
        "state_schema": "cash-rule.v1",
        "config": {},
    }
    targets = wire["inline_inputs"]["targets"]
    targets[0]["information_time"] = DECISION
    later = str(int(FILL) + 60_000_000_000)
    targets.append(
        {
            **targets[0],
            "information_time": later,
            "decision_time": later,
            "entry_time": str(int(later) + 60_000_000_000),
        }
    )
    bars = wire["inline_inputs"]["bars"]
    bars[-1].update(volume=volume, amount=str(int(volume) * 10))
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
    return replace(case, manifest=parse_manifest(wire)), context


class CashRule:
    policy_id = "cash-rule"
    version = "v1"
    state_schema = "cash-rule.v1"

    def __init__(self, fail=False):
        self.calls = 0
        self.seen = []
        self.fail = fail

    def decide(self, observation, market):
        self.calls += 1
        if self.fail and self.calls == 2:
            raise RuntimeError("second decision failed")
        assert "proposed_weights" not in observation.account
        assert all(int(row["time"]) <= int(market.as_of_ns) for row in market.bars)
        with pytest.raises(TypeError):
            market.bars[0]["close"] = "999"
        with pytest.raises(TypeError):
            observation.account["cash"] = "999"
        self.seen.append((observation, market))
        return {"A": "1" if Decimal(observation.account["cash"]) >= 500 else "0"}

    def state(self):
        return {"calls": self.calls}

    def restore_state(self, state):
        self.calls = state["calls"]


def run(cases, context, factory):
    from quant_backtest_core.scenarios import run_session_scenarios

    return run_session_scenarios(cases, context=context, policy_factory=factory)


def receipt(context, attempt):
    return json.loads((context.output_root / attempt.composition.uri).read_bytes())


def test_recomputes_with_actual_fill_feedback_and_immutable_market_prefix(tmp_path):
    full, context = session_fixture(tmp_path)
    partial, _ = session_fixture(tmp_path, "partial", "10")
    policies = []

    def factory(identity):
        assert not hasattr(identity, "manifest")
        policy = CashRule()
        policies.append(policy)
        return policy

    attempts = run([full, partial], context, factory)
    assert [a.status for a in attempts] == ["completed", "completed"]
    assert [p.calls for p in policies] == [2, 2]
    assert [len(m.bars) for _, m in policies[0].seen] == [2, 4]
    assert policies[0].seen[0][0].account["cash"] == "1000.0"
    assert policies[0].seen[1][0].account["cash"] == "0.0"
    assert policies[1].seen[1][0].account["cash"] == "900.0"
    assert policies[0].seen[1][0].account["holdings"]["A"] == "100"
    assert policies[1].seen[1][0].account["holdings"]["A"] == "10"
    for attempt, expected, blocked in zip(attempts, ["0", "1"], [False, True]):
        evidence = receipt(context, attempt)
        assert evidence["decisions"][1]["weights"] == {"A": expected}
        assert evidence["decisions"][1]["blocked_by_pending_reports_or_orders"] is blocked
        assert evidence["executed_manifest"]["scenario"] is None
        assert evidence["identity"]["id"] == attempt.identity.id
        assert evidence["checkpoint_scope"] == "exact-input-session-only; no counterfactual restore"


def test_order_and_future_values_do_not_change_earlier_decisions(tmp_path):
    a, context = session_fixture(tmp_path)
    b, _ = session_fixture(tmp_path, "partial", "10")
    changed = manifest_to_json(a.manifest)
    for bar in changed["inline_inputs"]["bars"][2:]:
        bar.update(open="12", high="12", low="12", close="12", amount=str(int(bar["volume"]) * 12))
    changed_case = replace(a, manifest=parse_manifest(changed))
    first = run([a, b], context, lambda identity: CashRule())
    other = replace(context, output_root=tmp_path / "reverse")
    reverse = run([b, a], other, lambda identity: CashRule())
    assert all(attempt.status == "completed" for attempt in (*first, *reverse))
    assert receipt(context, first[0])["decisions"] == receipt(other, reverse[1])["decisions"]
    third_context = replace(context, output_root=tmp_path / "changed")
    third = run([changed_case], third_context, lambda identity: CashRule())
    assert third[0].status == "completed"
    assert (
        receipt(context, first[0])["decisions"][0]
        == receipt(third_context, third[0])["decisions"][0]
    )


def test_failure_preserves_checkpoint_and_continues_without_reusing_policy(tmp_path):
    a, context = session_fixture(tmp_path)
    b, _ = session_fixture(tmp_path, "next")
    shared = CashRule(fail=True)
    attempts = run([a, b], context, lambda identity: shared)
    assert [a.status for a in attempts] == ["failed", "failed"]
    assert attempts[0].failure.message == "second decision failed"
    assert "fresh" in attempts[1].failure.message
    evidence = receipt(context, attempts[0])
    checkpoint = json.loads(
        (context.output_root / evidence["last_successful_checkpoint"]["uri"]).read_bytes()
    )
    saved_policy = checkpoint["owner_state"]["policy"]
    assert saved_policy["schema"] == "scenario-market-policy-state.v1"
    assert saved_policy["state"] == {"calls": 1}
    assert saved_policy["implementation"] == evidence["policy"]["source"]
    assert evidence["failure"]["message"] == "second decision failed"
    separate = replace(context, output_root=tmp_path / "continue")
    attempts = run([a, b], separate, lambda identity: CashRule(fail=identity.id == "full"))
    assert [a.status for a in attempts] == ["failed", "completed"]


@pytest.mark.parametrize("invalid", ["fixed", "risk", "nonzero", "lag", "duplicate", "identity"])
def test_unsupported_profiles_fail_before_factory(tmp_path, invalid):
    case, context = session_fixture(tmp_path)
    wire = manifest_to_json(case.manifest)
    if invalid == "fixed":
        case = replace(case, identity=replace(case.identity, forecast_mode="fixed"))
    elif invalid == "risk":
        wire["risk"] = {"uri": "unused.json", "sha256": "3" * 64, "media_type": "application/json"}
    elif invalid == "nonzero":
        wire["inline_inputs"]["targets"][0]["weight"] = "1"
    elif invalid == "lag":
        wire["inline_inputs"]["targets"][0]["information_time"] = str(int(DECISION) - 1)
    elif invalid == "duplicate":
        row = wire["inline_inputs"]["targets"][0]
        wire["inline_inputs"]["targets"].append({**row, "entry_time": str(int(ENTRY) + 1)})
    else:
        from dataclasses import asdict

        wire["scenario"] = asdict(replace(case.identity, id="conflict"))
    case = replace(case, manifest=parse_manifest(wire))
    called = []
    attempts = run([case], context, lambda identity: called.append(identity))
    assert attempts[0].status == "failed"
    assert not called


def test_inputs_are_snapshotted_before_factories_and_cancellation_propagates(tmp_path):
    a, context = session_fixture(tmp_path)
    b, _ = session_fixture(tmp_path, "next")
    wire = manifest_to_json(b.manifest)
    bars = copy.deepcopy(wire["inline_inputs"].pop("bars"))
    ref = artifact(context.artifact_root, "bars.json", bars)
    from dataclasses import asdict

    wire["inputs"]["bars"] = asdict(ref)
    b = replace(b, manifest=parse_manifest(wire))

    def factory(identity):
        if identity.id == "full":
            (context.artifact_root / "bars.json").write_text("[]")
        return CashRule()

    attempts = run([a, b], context, factory)
    assert attempts[0].status == "completed"
    assert attempts[1].status == "failed"
    assert "digest" in attempts[1].failure.message or "mutation" in attempts[1].failure.message

    def cancel(identity):
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        run([a], replace(context, output_root=tmp_path / "cancel"), cancel)


def test_delayed_reports_hide_fills_and_keep_owner_order_gate(tmp_path):
    case, context = session_fixture(tmp_path)
    wire = manifest_to_json(case.manifest)
    wire["settings"]["report_delay_seconds"] = "600"
    policy = CashRule()
    attempts = run([replace(case, manifest=parse_manifest(wire))], context, lambda identity: policy)
    assert attempts[0].status == "completed"
    assert policy.seen[1][0].account["cash"] == "1000.0"
    assert not policy.seen[1][0].account["holdings"]
    assert policy.seen[1][0].reports[-1]["status"] == "undelivered_financial_report"
    assert receipt(context, attempts[0])["decisions"][1]["blocked_by_pending_reports_or_orders"]


def test_duplicate_case_and_existing_outputs_never_overwrite(tmp_path):
    case, context = session_fixture(tmp_path)
    policies = []

    def factory(identity):
        policy = CashRule()
        policies.append(policy)
        return policy

    attempts = run([case, case], context, factory)
    assert [attempt.status for attempt in attempts] == ["completed", "failed"]
    saved = (context.output_root / attempts[0].composition.uri).read_bytes()
    repeated = run([case], context, factory)
    assert repeated[0].status == "failed"
    assert len(policies) == 1
    assert (context.output_root / attempts[0].composition.uri).read_bytes() == saved


@pytest.mark.parametrize("invalid", ["identity", "weights", "state"])
def test_invalid_policies_fail_with_evidence(tmp_path, invalid):
    case, context = session_fixture(tmp_path)

    class Invalid(CashRule):
        def decide(self, observation, market):
            return {"A": 1.0}

    policy = Invalid() if invalid == "weights" else CashRule()
    if invalid == "identity":
        policy.policy_id = "other"
    if invalid == "state":
        policy.state = lambda: {"bad": float("nan")}
    attempts = run([case], context, lambda identity: policy)
    assert attempts[0].status == "failed"
    assert attempts[0].composition is not None
    assert receipt(context, attempts[0])["status"] == "failed"


def test_public_market_view_rejects_future_and_noncanonical_clock():
    from quant_backtest_core.scenarios import MarketView

    with pytest.raises(ValueError):
        MarketView("10", ({"time": "11"},))
    with pytest.raises(ValueError):
        MarketView("10", ({"time": "01"},))


@pytest.mark.parametrize("weights", [{"A": "-0.1"}, {"A": "1.1"}, {"A": "0.6", "B": "0.6"}])
def test_blocked_decisions_still_reject_invalid_portfolio_weights(tmp_path, weights):
    case, context = session_fixture(tmp_path, volume="10")

    class InvalidBlocked(CashRule):
        def decide(self, observation, market):
            return weights if observation.reports else super().decide(observation, market)

    attempts = run([case], context, lambda identity: InvalidBlocked())
    assert attempts[0].status == "failed"
    assert attempts[0].failure.stage == "owner"


def test_checkpoint_binding_distinguishes_underlying_policy_implementations(tmp_path):
    case, context = session_fixture(tmp_path)
    other, _ = session_fixture(tmp_path, "other")

    class OtherRule(CashRule):
        pass

    attempts = run(
        [case, other],
        context,
        lambda identity: CashRule() if identity.id == "full" else OtherRule(),
    )
    assert all(attempt.status == "completed" for attempt in attempts)
    checkpoints = []
    for attempt in attempts:
        ref = receipt(context, attempt)["last_successful_checkpoint"]
        checkpoints.append(json.loads((context.output_root / ref["uri"]).read_bytes()))
    assert checkpoints[0]["binding_sha256"] != checkpoints[1]["binding_sha256"]


def test_shared_tape_exact_legacy_and_incremental_hashes(tmp_path):
    from quant_backtest_core.scenarios.causal import _MarketHistory
    from quant_backtest_core.scenarios.contracts import digest, plain

    case, context = session_fixture(tmp_path)
    sibling, _ = session_fixture(tmp_path, "sibling")
    policies = []

    def factory(identity):
        policies.append(CashRule())
        return policies[-1]

    attempts = run([case, sibling], context, factory)
    assert all(a.status == "completed" for a in attempts)
    assert policies[0].seen[0][1].bars[0] is policies[1].seen[0][1].bars[0]
    for policy, attempt in zip(policies, attempts):
        for (_, view), row in zip(policy.seen, receipt(context, attempt)["decisions"], strict=True):
            assert row["market_sha256"] == digest(plain(view))
            assert row["bars_sha256"] == digest(plain(view.bars))
    tape = _MarketHistory([{"time": str(i), "symbol": "沪", "nested": [i]} for i in (5, 1, 3)])
    for clock in ("0", "3", "5", "2", "4", "3"):
        view, legacy, prefix = tape.observe(clock)
        assert legacy == digest(plain(view))
        assert prefix == digest(plain(view.bars))
        assert all(int(b["time"]) <= int(clock) for b in view.bars)
