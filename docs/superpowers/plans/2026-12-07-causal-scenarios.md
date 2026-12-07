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

- [x] Add failing installed synthetic tests for market prefix immutability, multiple
  decision callbacks, account feedback after partial fills, path order invariance,
  reused-instance rejection, failures continuing, and invalid profiles.
- [x] Implement immutable market view, local market policy protocol and session
  runner. Reuse minute session accounting, pending-report gate and validation.
- [ ] Add linked English/Chinese API documentation and run focused, full Python,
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
