# Valuation and scenario studies · Implementation history

[简体中文](#历史计划)

Check how the plans handle held positions before interpreting attribution or path experiments.

These are historical proposals. Task marks record the plan at the time. Check the current code and test results before relying on a step. Each filename links to the original revision.

## 历史计划

[English](#valuation-and-scenario-studies--implementation-history)

估值与情景研究。下方按日期收录当时的设想，勾选状态只反映原计划。展开后可通过文件名查看当时的完整版本。实际行为请以当前代码和测试为准。

<details>
<summary>2026-11-22 · Held-position mark evidence · 持仓价格依据</summary>

[2026-11-22-held-position-marks.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-11-22-held-position-marks.md)

# Held-position mark evidence implementation plan

Design: [held-position endpoint marks](../specs/2026-11-22-held-position-marks.md).
The user authorized implementation; root owns provider publication and consumers.

1. Write failing synthetic daily-runner and owner tests for future/unheld targets,
   missing held current marks, stale NAV, recovery intervals, exits/cash and rights.
2. Add a pure endpoint-evidence helper and optional result field. Instrument the
   existing ideal/adjusted live ledgers after valuation. Consume the emitted
   evidence in runner; preserve arithmetic and all financial tables.
3. Preserve the additive table in raw product transport. Add compatibility and
   transport checks. Update linked EN/ZH input contracts and ownership record.
4. Run focused then complete Core/SDK tests, Ruff/type checks where required,
   ownership checks, Cargo fmt/Clippy/tests/synthetic example and external strict
   docs build/verification. Record exact commands and any limitations.
5. Commit only this task after validation. Root independently reviews and controls
   push, merge and provider-before-consumer integration.

</details>

<details>
<summary>2026-11-24 · Suspension Valuation · 停牌估值</summary>

[2026-11-24-suspension-valuation.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-11-24-suspension-valuation.md)

# Suspension Valuation Implementation Plan

Use inline TDD execution and a fresh whole-branch review. Spec: docs/superpowers/specs/2026-11-24-suspension-valuation-design.md.

- ☑ Add failing synthetic tests for default equivalence, explicit suspension carry/resumption/no fill, missing/unknown/overage/future-only mark rejection, raw/action/ideal/capacity rejection and historical manifest acceptance.
- ☑ Implement optional config fields, suspension evidence projection, policy-aware owner endpoint evidence and SDK/backend compatibility. Preserve one ledger and actual executable quotes.
- ☑ Add direct/backend round-trip parity and source/age evidence tests; run affected and full Core/SDK tests and required repository gates without changing hooks.
- ☑ Update linked EN/ZH product docs. Commit; root coordinator handles provider PR/merge before consumers.

Review focus: unknown suspension metadata, prior quotes that the ledger never held, global-session age boundaries, unsupported raw/action modes, old immutable manifest shapes and current-vs-policy marks.


Implementation evidence: synthetic policy and prepared-selector regressions were observed RED before their fixes; action-artifact admission was separately observed RED→GREEN. The existing ledger and executable quote table remain unchanged. Homogeneous parallel tuple metadata passed both all-empty and mixed-row Parquet round trips. Ordinary wheels are used for isolated `python -I` full-suite validation; the initial source-PYTHONPATH preflight could not satisfy isolated packaging imports. Final source, gate logs and wheel receipts are retained outside Git. Fresh whole-branch review and publication remain the root coordinator's responsibility.


Final review fix pass: 20 material regressions failed before fixes, covering execution-selector aliases and prepared-table provenance, order-dependent normalized quote duplicates, and missing applied-policy context in normalized summaries. Centralized selector validation and bound projection metadata close native/direct/prepared bypasses; opt-in preparation rejects all duplicate normalized daily keys; native and normalized summaries retain the applied policy and carried-endpoint count. Additional acceptance covers identical duplicates, missing/conflicting projection metadata and default duplicate compatibility. Earlier validation at eaab873 predates these fixes; final installed-wheel and affected gates are recorded separately outside Git. No second review was dispatched.

The fix pass also observed a RED regression proving duplicate-key normalization must not create executable dates from timestamp labels. Normalization is now confined to validation keys; original executable-date parsing remains unchanged.

</details>

<details>
<summary>2026-11-26 · Daily symbol attribution · 每日个股归因</summary>

[2026-11-26-symbol-attribution.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-11-26-symbol-attribution.md)

# Daily symbol attribution implementation plan

**Goal:** Expose attribution captured from the existing daily financial owner without changing execution arithmetic.

**Architecture:** Snapshot owner position values after each session, combine with that session's recorded fill principal and fees, and reconcile to the existing equity change. Append optional result tables; never reconstruct holdings or cash.

**Tech stack:** Python, pandas, pytest.

## Constraints and review focus

Synthetic fixtures only. Existing result constructors remain compatible. Corporate actions are unsupported, and incomplete opening or closing valuation withholds PnL. Include exited symbols and fee-only rows. Preserve existing daily/orders/fills outputs. Cash-only sessions must reconcile without invented symbol exposure.

## Tasks

- ☑ Add failing synthetic tests for entry fees, price changes, exits, policy marks, incomplete endpoints and unsupported corporate actions.
- ☑ Add endpoint attribution capture beside the existing owner loop and optional result tables; test reconciliation and unchanged legacy tables.
- ☑ Document exact columns, status, units and supported semantics in linked English/Chinese documentation.
- ☑ Run owner Python regressions, static checks, Rust gates, synthetic CLI, ownership and strict documentation gates; record actual outcomes and commit locally.

Execution is native in this isolated task worktree under the explicitly assigned implementation task.

## Validation

Owner endpoint tests and the complete daily regression suite pass. Exact NaN-aware comparison against the base revision preserves all seven legacy fields across normal execution, approved carried marks, incomplete marks and corporate actions. Rust formatting, lint, tests and the documented synthetic CLI pass; ownership and paired rendered documentation gates pass. No code ownership transfer occurred, so the migration registry remains unchanged. Detailed generated receipts stay outside source.

</details>

<details>
<summary>2026-11-30 · Sourced Stock Allocation · 标明数据来源的股票配置</summary>

[2026-11-30-stock-allocation.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-11-30-stock-allocation.md)

# Sourced Stock Allocation Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Admit sourced integer daily awards through the existing financial owner.

**Architecture:** Daily-only immutable evidence binds an account and action. The
existing ledger recognizes the actual award at ex-date and releases it once.

**Tech Stack:** Python Core and standard-library SDK; existing Rust unchanged.

**Spec:** [Approved design](../specs/2026-11-30-stock-allocation-design.md).

## Implementation

- ☐ Write failing synthetic award, mismatch, causal and wire tests; capture RED.
- ☐ Add `daily/stock_allocations.py`, request and simulator optional inputs,
  ledger binding/receipts, SDK optional tape and adapter conversion. Keep minute
  types and default ratio path unchanged; reject unsupported evidence.
- ☐ Run focused tests, full Python checks, Rust required checks, synthetic CLI,
  ownership and external documentation validation. Preserve failed attempts.
- ☐ Update linked EN/ZH daily contract and ownership record; record immutable
  source and lock identities in retained task reproduction evidence.
- ☐ Commit, obtain independent root review, push authorized fork branch and
  open PR. Do not merge before root acceptance.

</details>

<details>
<summary>2026-12-07 · Causal scenario sessions · 因果情景会话</summary>

[2026-12-07-causal-scenarios.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-12-07-causal-scenarios.md)

# Causal scenario sessions implementation plan

**Goal:** Recompute decisions independently on each synthetic market path using causal
market observations and the existing minute financial owner's account feedback.

**Architecture:** Add an opt-in `run_session_scenarios` API alongside the unchanged
single-cut composer. Snapshot all inputs before calling factories. Construct one
fresh local market policy and one financial session per case. Pass immutable bar
prefixes and immutable delivered account observations at each scheduled decision.

**Scope:** Python minute, recomputed scenarios only; explicit information time equals
decision time (synthetic bar-close availability); one entry per decision clock.
Schedule target weights must be zero placeholders. Forecast/risk artifacts are
unsupported. No strategy training, new ledger, stochastic fills, or checkpoint forks.
Policies remain trusted code, not sandboxed. Factories receive identity only.

**Compatibility:** Existing scenario and session APIs and checkpoints are unchanged.
New receipts preserve source bytes, manifest projection, policy source/state identity,
per-decision observation/market/weight hashes and the latest successful checkpoint.
Restore/fork orchestration is explicitly outside this API.

## Tasks

- ☑ Add failing installed synthetic tests for market prefix immutability, multiple
  decision callbacks, account feedback after partial fills, path order invariance,
  reused-instance rejection, failures continuing, and invalid profiles.
- ☑ Implement immutable market view, local market policy protocol and session
  runner. Reuse minute session accounting, pending-report gate and validation.
- ☐ Add linked English/Chinese API documentation and run focused, full Python,
  ownership, Rust and documentation gates. Review, commit, push, PR and merge under
  repository controls; clean only this task after verified merge.

## Review record

Independent read-only review found two important issues. Regression tests reproduced
both before fixes: checkpoints now bind the underlying policy implementation, and
blocked decisions still run the owner's complete weight validation. Twenty focused
installed tests pass after those fixes. Final full validation and remote integration
records are retained outside the repository under the task's data contract.

## Review focus

Reject conflicting identities and duplicate scenario IDs; snapshot source artifacts
before any factory call; do not pass future manifests or placeholder weights to
policies; bind policy identity/config and preserve original exceptions/checkpoints;
do not turn cancellation into a failed attempt. A reused policy instance fails the
later case even when the earlier case failed. Failed receipt persistence must not
erase an original policy failure.

</details>

<details>
<summary>2026-12-07 · Reproducible path experiments · 可复现的路径实验</summary>

[2026-12-07-path-experiments.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-12-07-path-experiments.md)

# Reproducible path experiments implementation plan

**Goal:** Deliver paired market/execution/policy experiments, keyed random streams,
descriptive diagnostics, alternative common-block generators and safe minute forks.

**Architecture:** Keep one existing financial owner per path. Build immutable,
content-bound matrix cells and inject explicit keyed streams into fresh policy
factories. Analyze owner-reported values using Decimal and report every attempted
pair, missing value and failure. Add source-compatible block variants and
descriptive diagnostics. Fork only validated minute sessions with identical past,
schedule, configuration and tapes, rebuilding future market structures while
copying exact realized state into a new financial owner.

**Constraints:** Synthetic fixtures only; no new dependency, ledger, model training,
calibration claim, durable scheduler or mutation of historical checkpoint bindings.
Existing moving-block defaults and existing restore APIs remain unchanged.

## Interfaces and ownership

- Root: `scenarios/random_streams.py`, `experiments.py`, `analysis.py`, exports,
  experiment tests, paired EN/ZH experiment docs and overall integration.
- Generator worker: existing `backtest/market_paths.py`, new
  `backtest/path_diagnostics.py`, associated tests and market-path EN/ZH docs.
- Branch worker: new `sessions/branching.py`, branching tests and EN/ZH docs.
  No shared Git operations; root owns installs, commits, validation and merge.

## Tasks

- ☑ Test-first keyed streams: `RandomStream(seed, namespace).uniform(*event_key)`
  and `.normal(*event_key)`, stable identities and order-independent semantic keys.
- ☑ Test-first experiment matrix: `ExecutionCondition`, `PolicyVariant`,
  `ExperimentCell`, `ExperimentPlan`, `TrialContext`, `ExperimentRun`,
  `build_experiment(markets, executions, policies, *, seed, experiment_id)` and
  `run_experiment(plan, *, context, policy_factories)`. Retain admission before
  execution, all attempt results, interruption evidence and fresh policy isolation.
- ☑ Test-first metrics and `analyze_experiment`: paired policy/execution contrasts
  and differences of differences. Preserve exact monetary differences, declared
  daily drawdown frequency, undefined values, all failures and pair/market counts.
  Quantiles describe synthetic outcomes; no IID uncertainty or probability claim.
- ☑ Generator worker: circular/stationary common blocks, unchanged moving v1,
  prefix/order invariance, and source-bound descriptive path diagnostics.
- ☑ Branch worker: `fork_session(parent, manifest, *, context, policy)` returning
  a child session and immutable lineage. Reject changed history/topology/settings/
  tapes/policy implementation. Validate against full independent reruns including
  pending orders, delayed reports, impact, policy state and financial events.
- ☐ Integrate exports, executable synthetic walkthrough and paired documentation.
  Run installed full suites, ownership, static, Rust and strict documentation gates;
  independent review, PR, current-main validation, merge and task-only closeout.

## Review focus

Random keys must omit the compared policy from external shock streams. Matrix
order must not change identity. Report failures rather than selecting surviving
pairs. Never infer returns from NAV when capital flows require unavailable owner
adjustments. Do not treat execution cells as independent market observations.
Do not alter source checkpoint digests/bindings or copy derived future structures
into forks. Retain full pinned runtimes for saved historical checkpoint evidence.

## Execution evidence

Independent review reproduced inconsistent trial axes under unchanged admission
identity and duplicate DataFrame label failures. Regressions now enforce canonical
axis/stream identities and Cartesian coverage, and make diagnostics independent
of row labels. Additional RED/GREEN cases cover exact large monetary arithmetic,
result-file alias rejection, the declared fork capability and child checkpoint
identity. Installed wheels passed 106 combined synthetic tests, including all active
branch boundaries. The eight-cell walkthrough produced hand-checked paired means
775, -225 and -450 and survived offline reload. Full final gate and integration
records are retained outside the source repository under this task's data contract.

</details>
