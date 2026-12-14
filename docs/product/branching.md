# Restricted minute session branches

[简体中文](branching.zh-CN.md)

`fork_session(parent, child_manifest, context=child_context, policy=fresh_policy)`
creates an independent minute financial owner at the parent's last successful
processed event boundary. The returned `BranchedSession` contains `session` and
an immutable `BranchReceipt`. This is an explicit local capability for controlled
counterfactual experiments; ordinary checkpoint restore retains exact input binding.
The minute descriptor declares `future_bar_fork`; this is a local live-session
capability with the restrictions below, not a generic remote restore operation.

```python
from quant_backtest_core.sessions.branching import fork_session
from quant_backtest_core.sessions.policies import TargetWeights

branch = fork_session(
    parent, child_manifest, context=child_context, policy=TargetWeights()
)
child_result = branch.session.finish()
receipt = branch.receipt
```

For two-argument causal market policies, first use
`market_session_policy(manifest, context=context, policy=fresh_market_policy)` from
`quant_backtest_core.scenarios`, then pass that adapter to `open_session` or
`fork_session`. Build the child adapter from the child manifest so later market
views use child bars. The same explicit zero-weight, information-equals-decision
schedule applies. Each adapter needs a distinct fresh underlying policy; hidden
shared subobjects are still caller responsibility. Raw session manifests reject
scenario/forecast/risk transformations. Matrix composition and raw live sessions
remain separate APIs; [experiments](experiments.md) use full independent runs.

The parent must be healthy, active, and have processed at least one event, with
future events remaining. Forking does not run historical events or policy
callbacks. The native owner supplies the only financial ledger. Pending order
aliases, cash, positions, T+1 quantities, corporate-action rights, valuations,
capital-flow accounting, delayed deliveries, policy state and impact state are
copied through the existing lossless checkpoint codec. The child retains its own
constructed future bars and event schedule.

Only existing future bars' OHLC, volume, amount, price limits and `tradable` values
may change. A changed bar's `interval_start` must be **strictly later** than the
fork clock. Rows, ordering, symbols, timestamps, intervals and provenance fields
must match. All targets, financial tapes, calendars, account configuration,
report delays, impact coefficients, policy identity and provider/source identities
must match. The loaded manifest must otherwise match, except `output_uri`.
Parent and child output destinations must differ, including resolved path aliases.
The normal output writer also refuses existing artifacts.

Pass a distinct fresh policy of the exact same implementation and initial state.
The policy's `state()` must capture its complete configuration and RNG state;
`restore_state()` must restore it exactly. The fork verifies the original initial
binding and the restored state round-trip. Arbitrary local Python behavior and
uncaptured external state cannot be audited by this API: policies remain trusted
local code. Do not share mutable external objects between policies or mutate a
session concurrently with a fork.

The parent checkpoint bytes, digest and input identity remain unchanged. The
parent checkpoint is validated against the original inputs with the existing
native restore implementation; no binding is rewritten to accept changed bars.
A newly generated child checkpoint binds the child's own inputs. The separate
receipt records the SHA-256 of the exact parent and initial child checkpoints, both manifest hashes,
UTC nanosecond fork clock and cursor. Persist this receipt alongside experiment
outputs when retaining lineage; it is not financial result evidence by itself.

## Continue several paths from one checkpoint

Step the parent to the branch point. Give each future a distinct output destination and a fresh instance of the same policy. The batch reads and decodes the parent checkpoint once and validates each child separately. Pending orders, reports and account state evolve independently. Only bars starting after the boundary may change. The ordinary experiment matrix still runs independently.

```python
from quant_backtest_core.sessions import fork_sessions
from quant_backtest_core.sessions.policies import TargetWeights

branches = fork_sessions(parent, [
    (first_manifest, first_context, TargetWeights()),
    (second_manifest, second_context, TargetWeights()),
])
results = [branch.session.finish() for branch in branches]
```

## Choose the next target from the same account

With the built-in target weights policy, compare exits, reductions and additions from a successful boundary. Only inline weights for decisions strictly after that boundary and output destinations may change. Keep market inputs, instruments and clocks identical. Pending orders, delayed reports and locks still apply, so a different target may yield identical fills. Receipts use `minute-decision-branch.v1`. This interface cannot replace policy code.

```python
from quant_backtest_core.sessions import fork_decisions

branches = fork_decisions(parent, [(exit_manifest, exit_context),
                                   (add_manifest, add_context)])
results = [branch.session.finish() for branch in branches]
```
