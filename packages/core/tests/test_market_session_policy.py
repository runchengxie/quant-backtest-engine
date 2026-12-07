"""Market policies can use the ordinary step/checkpoint/fork session contract."""

from dataclasses import replace

import pytest
from quant_backtest_engine.product import manifest_to_json, parse_manifest, result_to_json
from test_session_scenarios import CashRule, session_fixture


def test_market_policy_fork_uses_child_future_and_matches_full_rerun(tmp_path):
    from quant_backtest_core.scenarios.causal import market_session_policy
    from quant_backtest_core.sessions import fork_session, open_session

    case, context = session_fixture(tmp_path)
    parent_policy = CashRule()
    parent = open_session(
        case.manifest,
        context=context,
        policy=market_session_policy(case.manifest, context=context, policy=parent_policy),
    )
    parent.step()
    checkpoint = parent.checkpoint()
    wire = manifest_to_json(case.manifest)
    wire["output_uri"] = "child.json"
    row = wire["inline_inputs"]["bars"][2]
    row.update(volume="10", amount="100")
    manifest = parse_manifest(wire)
    child_policy = CashRule()
    child = fork_session(
        parent,
        manifest,
        context=context,
        policy=market_session_policy(manifest, context=context, policy=child_policy),
    )
    full_policy = CashRule()
    full_context = replace(context, output_root=tmp_path / "independent")
    expected = open_session(
        manifest,
        context=full_context,
        policy=market_session_policy(manifest, context=full_context, policy=full_policy),
    )
    assert result_to_json(child.session.finish()) == result_to_json(expected.finish())
    assert parent.checkpoint() == checkpoint
    assert child_policy.seen[1][0].account["holdings"]["A"] == "10"
    assert child_policy.seen[1][0].account["cash"] == "900.0"
    assert len(child_policy.seen[0][1].bars) == 2


def test_market_session_adapter_rejects_lagged_or_nonzero_schedule(tmp_path):
    from quant_backtest_core.scenarios.causal import market_session_policy

    case, context = session_fixture(tmp_path)
    for field, value in (("information_time", "1"), ("weight", "1")):
        wire = manifest_to_json(case.manifest)
        wire["inline_inputs"]["targets"][0][field] = value
        with pytest.raises(ValueError):
            market_session_policy(parse_manifest(wire), context=context, policy=CashRule())
