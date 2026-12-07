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

- [x] Test-first keyed streams: `RandomStream(seed, namespace).uniform(*event_key)`
  and `.normal(*event_key)`, stable identities and order-independent semantic keys.
- [x] Test-first experiment matrix: `ExecutionCondition`, `PolicyVariant`,
  `ExperimentCell`, `ExperimentPlan`, `TrialContext`, `ExperimentRun`,
  `build_experiment(markets, executions, policies, *, seed, experiment_id)` and
  `run_experiment(plan, *, context, policy_factories)`. Retain admission before
  execution, all attempt results, interruption evidence and fresh policy isolation.
- [x] Test-first metrics and `analyze_experiment`: paired policy/execution contrasts
  and differences of differences. Preserve exact monetary differences, declared
  daily drawdown frequency, undefined values, all failures and pair/market counts.
  Quantiles describe synthetic outcomes; no IID uncertainty or probability claim.
- [x] Generator worker: circular/stationary common blocks, unchanged moving v1,
  prefix/order invariance, and source-bound descriptive path diagnostics.
- [x] Branch worker: `fork_session(parent, manifest, *, context, policy)` returning
  a child session and immutable lineage. Reject changed history/topology/settings/
  tapes/policy implementation. Validate against full independent reruns including
  pending orders, delayed reports, impact, policy state and financial events.
- [ ] Integrate exports, executable synthetic walkthrough and paired documentation.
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
