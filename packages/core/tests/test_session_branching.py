"""Restricted counterfactual forks retain the minute financial owner."""

import hashlib

import pytest
from quant_backtest_engine.product import manifest_to_json, parse_manifest, result_to_json
from test_product_sessions import setup

from quant_backtest_core.sessions.policies import TargetWeights


def child_manifest(manifest, fork_ns, *, change=True):
    wire = manifest_to_json(manifest)
    wire["output_uri"] = "child.json"
    if change:
        for row in wire["inline_inputs"]["bars"]:
            if int(row["interval_start"]) > fork_ns:
                row["volume"] = "100000"
                row["amount"] = str(float(row["close"]) * 100000)
    return parse_manifest(wire)


def test_fork_matches_independent_run_and_preserves_parent(tmp_path):
    from quant_backtest_core.sessions.branching import fork_session

    sessions, manifest, context = setup(tmp_path)
    parent = sessions.open_session(manifest, context=context)
    for _ in range(3):
        parent.step()
    before = parent.checkpoint()
    child = child_manifest(manifest, int(parent.observe().as_of_ns))
    branch = fork_session(parent, child, context=context, policy=TargetWeights())
    assert parent.checkpoint() == before
    assert branch.receipt.parent_checkpoint_sha256 == hashlib.sha256(before).hexdigest()
    assert (
        branch.receipt.child_checkpoint_sha256
        == hashlib.sha256(branch.session.checkpoint()).hexdigest()
    )
    assert branch.session.checkpoint() != before
    recovered = sessions.restore_session(
        child,
        branch.session.checkpoint(),
        context=type(context)(context.artifact_root, tmp_path / "restored"),
    )
    assert recovered.checkpoint() == branch.session.checkpoint()
    with pytest.raises(ValueError, match="binding mismatch"):
        sessions.restore_session(child, before, context=context)
    expected = sessions.open_session(
        child, context=type(context)(context.artifact_root, tmp_path / "full")
    )
    actual = branch.session.finish()
    expected_result = expected.finish()
    assert result_to_json(actual) == result_to_json(expected_result)
    from quant_backtest_core.backtest._minute_checkpoint import _FIELDS, _wire

    assert _wire({k: getattr(branch.session.owner.simulation, k) for k in _FIELDS}) == _wire(
        {k: getattr(expected.owner.simulation, k) for k in _FIELDS}
    )
    assert parent.checkpoint() == before


@pytest.mark.parametrize(
    "bad",
    [
        "history",
        "interval",
        "config",
        "targets",
        "same-output",
        "same-policy",
        "initial",
        "finished",
        "corrupt",
        "delete",
        "symbol",
        "tape",
        "straddling",
        "exhausted",
        "failed",
    ],
)
def test_restricted_forks_reject_unsupported_changes(tmp_path, bad):
    from quant_backtest_core.sessions.branching import fork_session

    sessions, manifest, context = setup(tmp_path)
    if bad == "straddling":
        source = manifest_to_json(manifest)
        source["inline_inputs"]["bars"][1]["interval_start"] = source["inline_inputs"]["bars"][0][
            "time"
        ]
        manifest = parse_manifest(source)
    parent = sessions.open_session(manifest, context=context)
    if bad != "initial":
        parent.step()
    wire = manifest_to_json(manifest)
    wire["output_uri"] = "child.json"
    if bad == "history":
        wire["inline_inputs"]["bars"][0]["close"] = "10.1"
    if bad == "interval":
        wire["inline_inputs"]["bars"][-1]["interval_start"] = str(
            int(wire["inline_inputs"]["bars"][-1]["interval_start"]) + 1
        )
    if bad == "delete":
        wire["inline_inputs"]["bars"].pop()
    if bad == "symbol":
        wire["inline_inputs"]["bars"][-1]["symbol"] = "B"
    if bad == "tape":
        wire["tapes"]["capital_flows"][0]["amount"] = "99"
    if bad == "straddling":
        fork_ns = int(parent.observe().as_of_ns)
        row = next(
            row
            for row in wire["inline_inputs"]["bars"]
            if int(row["interval_start"]) <= fork_ns < int(row["time"])
        )
        row["tradable"] = not row["tradable"]
    if bad == "exhausted":
        while parent.step() is not None:
            pass
    if bad == "failed":
        parent.owner.failed = True
    if bad == "config":
        wire["settings"]["report_delay_seconds"] = "1"
    if bad == "targets":
        wire["inline_inputs"]["targets"][0]["weight"] = "0.1"
    if bad == "same-output":
        wire["output_uri"] = manifest.output_uri
    if bad == "finished":
        parent.finish()
    if bad == "corrupt":
        parent.last_successful_checkpoint = b"{}"
    policy = parent.policy if bad == "same-policy" else TargetWeights()
    with pytest.raises(ValueError):
        fork_session(parent, parse_manifest(wire), context=context, policy=policy)


class RandomPolicy:
    """Config and exact RNG position are part of the captured policy state."""

    policy_id = "random-weights"
    version = "v1"
    state_schema = "random-weights.v1"

    def __init__(self, seed=17):
        self.seed = seed
        self.position = seed
        self.calls = 0

    def decide(self, observation):
        self.position = (1664525 * self.position + 1013904223) % 2**32
        self.calls += 1
        factor = 0.5 if self.position % 2 else 1.0
        return {
            symbol: str(float(weight) * factor)
            for symbol, weight in observation.account["proposed_weights"].items()
        }

    def state(self):
        return {"seed": self.seed, "position": self.position, "calls": self.calls}

    def restore_state(self, state):
        self.seed, self.position, self.calls = state["seed"], state["position"], state["calls"]


def test_declared_future_bar_fork_capability_admits_and_executes_a_branch(tmp_path):
    from quant_backtest_core.sessions import fork_session

    sessions, manifest, context = setup(tmp_path)
    wire = manifest_to_json(manifest)
    wire["required_capabilities"].append("future_bar_fork")
    manifest = parse_manifest(wire)
    parent = sessions.open_session(manifest, context=context)
    parent.step()
    child = child_manifest(manifest, int(parent.observe().as_of_ns))
    branch = fork_session(parent, child, context=context, policy=TargetWeights())
    assert branch.session.step().cursor == parent.observe().cursor + 1


def test_each_active_boundary_rng_tapes_and_sibling_isolation(tmp_path):
    from quant_backtest_core.backtest._minute_checkpoint import _FIELDS, _wire
    from quant_backtest_core.sessions.branching import fork_session

    sessions, manifest, context = setup(tmp_path)
    wire = manifest_to_json(manifest)
    wire["policy"] = {
        "id": RandomPolicy.policy_id,
        "version": "v1",
        "state_schema": RandomPolicy.state_schema,
        "config": {},
    }
    manifest = parse_manifest(wire)
    parent = sessions.open_session(manifest, context=context, policy=RandomPolicy())
    saw_pending = saw_partial = saw_queue = saw_impact = saw_rights = False
    while parent.owner.cursor < len(parent.owner.simulation.times) - 1:
        parent.step()
        checkpoint = parent.checkpoint()
        fork_ns = int(parent.observe().as_of_ns)
        cursor = parent.owner.cursor
        child = child_manifest(manifest, fork_ns)
        branch_context = type(context)(context.artifact_root, tmp_path / f"fork-{cursor}")
        branch = fork_session(parent, child, context=branch_context, policy=RandomPolicy())
        sibling = fork_session(
            parent,
            child,
            context=type(context)(context.artifact_root, tmp_path / f"sibling-{cursor}"),
            policy=RandomPolicy(),
        )
        sibling_checkpoint = sibling.session.checkpoint()
        saw_pending |= bool(parent.owner.simulation.pending)
        saw_partial |= any(
            0 < order["filled_quantity"] < order["quantity"]
            for order in parent.owner.simulation.pending
        )
        saw_queue |= bool(parent.owner.queue)
        saw_impact |= bool(parent.owner.simulation.impact_model._states)
        saw_rights |= bool(parent.owner.simulation.rights)
        expected = sessions.open_session(
            child,
            context=type(context)(context.artifact_root, tmp_path / f"full-{cursor}"),
            policy=RandomPolicy(),
        )
        assert result_to_json(branch.session.finish()) == result_to_json(expected.finish())
        assert _wire({k: getattr(branch.session.owner.simulation, k) for k in _FIELDS}) == _wire(
            {k: getattr(expected.owner.simulation, k) for k in _FIELDS}
        )
        assert branch.session.policy.state() == expected.policy.state()
        assert (
            branch.session.owner.simulation.impact_model.checkpoint()
            == expected.owner.simulation.impact_model.checkpoint()
        )
        assert sibling.session.checkpoint() == sibling_checkpoint
        assert parent.checkpoint() == checkpoint
    assert saw_pending and saw_partial and saw_queue and saw_impact and saw_rights


def test_fresh_policy_initial_config_and_roundtrip_required(tmp_path):
    from quant_backtest_core.sessions.branching import fork_session

    sessions, manifest, context = setup(tmp_path)
    wire = manifest_to_json(manifest)
    wire["policy"] = {
        "id": RandomPolicy.policy_id,
        "version": "v1",
        "state_schema": RandomPolicy.state_schema,
        "config": {},
    }
    parent = sessions.open_session(parse_manifest(wire), context=context, policy=RandomPolicy())
    parent.step()
    child = child_manifest(parent.manifest, int(parent.observe().as_of_ns))
    with pytest.raises(ValueError, match="initial policy"):
        fork_session(parent, child, context=context, policy=RandomPolicy(seed=99))
    policy = RandomPolicy()
    policy.restore_state = lambda state: None
    with pytest.raises(ValueError, match="round-trip"):
        fork_session(parent, child, context=context, policy=policy)


def test_batch_fork_reuses_boundary_and_isolates_children(tmp_path):
    from dataclasses import replace

    sessions, manifest, context = setup(tmp_path)
    parent = sessions.open_session(manifest, context=context)
    for _ in range(3):
        parent.step()
    before = parent.checkpoint()
    children = [
        (
            child_manifest(manifest, int(parent.observe().as_of_ns), change=bool(i)),
            replace(context, output_root=tmp_path / str(i)),
            TargetWeights(),
        )
        for i in range(2)
    ]
    with pytest.raises(ValueError, match="fresh policy"):
        sessions.fork_sessions(parent, [children[0], children[0]])
    with pytest.raises(ValueError, match="overwrite"):
        sessions.fork_sessions(parent, [children[0], (*children[0][:2], TargetWeights())])
    forks = sessions.fork_sessions(parent, children)
    untouched = forks[1].session.checkpoint()
    for i, branch in enumerate(forks):
        assert branch.receipt.parent_checkpoint_sha256 == hashlib.sha256(before).hexdigest()
        full = sessions.open_session(
            children[i][0], context=replace(context, output_root=tmp_path / f"full{i}")
        )
        assert result_to_json(branch.session.finish()) == result_to_json(full.finish())
        if not i:
            assert forks[1].session.checkpoint() == untouched
    assert parent.checkpoint() == before


def test_future_decisions_reject_history_and_match_complete_reruns(tmp_path):
    from dataclasses import replace

    sessions, manifest, context = setup(tmp_path)
    fixture = manifest_to_json(manifest)
    fixture["settings"]["report_delay_seconds"] = "0"
    fixture["tapes"] = {name: [] for name in fixture["tapes"]}
    fixture["settings"]["config"]["participation_rate"] = "1"
    manifest = parse_manifest(fixture)
    parent = sessions.open_session(manifest, context=context)
    for _ in range(3):
        parent.step()
    checkpoint = parent.checkpoint()

    def alternative(weight, name):
        wire = manifest_to_json(manifest)
        wire["inline_inputs"]["targets"][1]["weight"] = weight
        return parse_manifest(wire), replace(context, output_root=tmp_path / name)

    choices = [alternative("0", "exit"), alternative("1", "hold")]
    branches = sessions.fork_decisions(parent, choices)
    outcomes = []
    for branch, (m, c) in zip(branches, choices, strict=True):
        assert branch.receipt.schema == "minute-decision-branch.v1"
        restored = sessions.restore_session(
            m,
            branch.session.checkpoint(),
            context=replace(c, output_root=c.output_root / "restore"),
        )
        expected = sessions.open_session(
            m, context=replace(c, output_root=c.output_root / "full")
        ).finish()
        assert (
            result_to_json(branch.session.finish())
            == result_to_json(expected)
            == result_to_json(restored.finish())
        )
        outcomes.append(next(t.rows for t in expected.tables if t.name == "fills"))
    assert outcomes[0] != outcomes[1]
    for table, index, key, value in [
        ("targets", 0, "weight", "0.5"),
        ("bars", -1, "volume", "0"),
        ("targets", 1, "symbol", "B"),
    ]:
        wire = manifest_to_json(manifest)
        wire["inline_inputs"][table][index][key] = value
        with pytest.raises(ValueError):
            sessions.fork_decisions(parent, [(parse_manifest(wire), choices[0][1])])
    assert parent.checkpoint() == checkpoint
