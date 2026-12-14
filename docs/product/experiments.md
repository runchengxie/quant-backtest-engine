# Paired multi-path experiments

[简体中文](experiments.zh-CN.md)

Use `build_experiment` and `run_experiment` to compare policies on the same
execution-ready market cases and execution conditions. The full factorial matrix
is retained, including failed attempts. `analyze_experiment` reports paired
differences and execution/policy interactions without treating synthetic paths as
independent market observations.

```python
from quant_backtest_core.scenarios import (
    ExecutionCondition, PolicyVariant, build_experiment, run_experiment,
    analyze_experiment, load_experiment,
)

plan = build_experiment(
    markets,  # {semantic_market_key: ScenarioCase}; recomputed minute cases
    [ExecutionCondition("normal", {}),
     ExecutionCondition("thin", {"config": {"participation_rate": "0.1"}})],
    [PolicyVariant("control", control_policy_ref),
     PolicyVariant("candidate", candidate_policy_ref)],
    seed=17, experiment_id="declared-synthetic-study",
)
run = run_experiment(plan, context=context, policy_factories=factories)
report = analyze_experiment(run, baseline_policy="control", baseline_execution="normal")
same_report = analyze_experiment(load_experiment(context.output_root),
                                baseline_policy="control", baseline_execution="normal")
assert same_report == report
```

Install the core `[scenario]` extra. Run the installed synthetic walkthrough with
a new directory:

```sh
python -I -B packages/core/examples/product/path_experiments.py --output-root "$DATA_ROOT/path-experiment-example"
```

The example has two supplied liquidity paths, two participation conditions and
two policies: eight independent financial owners. Initial cash is CNY `1000`,
prices are `10`, fees/impact are zero, and fills are hand-checkable. Mean paired
traded notional is `775`, the thin-minus-normal difference is `-225`, and the
policy/execution difference of differences is `-450`. These describe this fixture,
not market performance or a recommended investment strategy.

## Identities and independent state

`ExecutionCondition(key, settings)` accepts only minute `config`, `impact` and
`report_delay_seconds` overrides. Config keys merge into the supplied case; the
other settings replace their declared values. SDK and owner validation reject
unsupported values. Initial account, currency, financial tapes and target clocks
are not execution overrides. `PolicyVariant(key, PolicyRef)` requires the same
empty-config local policy profile as [causal scenarios](scenarios.md).

Axes require unique semantic keys. Cells are canonical by market, execution and
policy keys; reordered inputs do not change identities. The content-bound plan
contains complete manifests, original artifact hashes and all cell identities.
Adding unrelated cells does not shift existing cells' draw keys. Caller-declared
market base/transformation hashes remain declarations; the matrix does not verify
how market inputs were generated.

Each factory is registered under its policy key and receives one immutable
`TrialContext`: scenario identity, three axis keys and three `RandomStream`s.
Factories must return fresh policies. The existing causal runner enforces direct
instance isolation and reuses the minute owner, including pending-order/report
gates. Shared mutable subobjects and hidden dependencies remain caller responsibility.

## Common random numbers

| Stream | Namespace dimensions | Comparison semantics |
| --- | --- | --- |
| Market | Experiment, market key | Shared across execution conditions and policies |
| Execution | Experiment, market key, execution key | Shared across policies |
| Policy | Experiment, all three axis keys | Independent policy state |

`RandomStream(seed, namespace).uniform(*event_key)` and `.normal(*event_key)` are
stateless. Key draws by explicit event identity, symbol, UTC clock and purpose,
not by call order or a global RNG cursor. Event keys accept strings and integers;
their types are distinct. Uniform endpoints are open. `.derived_seed` exposes a
nonnegative 63-bit seed for explicitly seeded external generators. Pin the runtime
for exact floating-point normal-draw reproduction.

Factories receive these streams; the current deterministic minute matcher does
not silently turn them into stochastic fills. The caller must explicitly consume
streams in its generator/policy/model. A stream identity is not proof of actual
consumption. Already generated market inputs are reused across policy cells;
separately generating each policy's market history would defeat the comparison.

## Statistics and missing evidence

Available metrics are terminal NAV, total return, **daily** maximum drawdown,
filled gross notional, fill transaction costs, unfilled submitted quantities and
gross turnover divided by initial cash. Monetary sums and differences preserve
finite decimal digits; ratios use at least 50-digit decimal precision. Submitted
unfilled quantities can repeat portfolio demand across parent orders and are not
an economic opportunity-cost estimate.

Owner-reported cumulative returns account for external capital flows. If flows
exist or their table is unavailable, NAV alone cannot establish investment return;
missing owner adjustments remain null. Daily drawdown includes the initial account
anchor and uses flow-adjusted cumulative returns where required. It does not
measure intraday drawdown. Unknown valuations are not replaced by zero.

The report includes absolute outcome groups, all attempts, failure rate, paired
policy contrasts, paired execution contrasts and differences of differences.
Each comparison gives eligible pairs, completed pairs, failed exclusions, valid
metric counts, missing exclusions and distinct market counts. One failed cell
does not remove its successful control from the experiment record. Multiple
execution cells sharing a market path do not increase independent market sample
size. Quantiles use linear interpolation (type 7) and describe supplied scenarios;
no IID standard errors, confidence intervals or calibrated probabilities are inferred.

## Persistence and scope

The output root must be new and disjoint from source artifacts. Before factories
run, `experiment-plan.json` records all admitted cells. Each case writes its own
composition receipt and owner outputs. `experiment-result.json` retains every
normal attempt. Cancellation propagates after writing interruption evidence;
the admission and any completed case receipts remain, without invented outcomes
for unstarted cells. Durable admission, retries, parallel scheduling and resume
remain Runtime responsibilities.

`load_experiment` checks plan content identity, stream identities, typed results,
case receipt hashes and ordered coverage before offline analysis. Keep these
files together. Digests detect accidental mutation, not maliciously rewritten
evidence. Preserve original bytes, code, dependencies and source revisions for
reproduction. This layer does not fit research models or calibrate generator
probabilities. Use [path diagnostics](../backtest/market-paths.md) and separately
qualified market evidence before interpreting synthetic tails. For shared-history
execution see [restricted checkpoint branches](branching.md).

## Reproduce the capital and execution lab

Use an environment with the minute extra. Each grid deduplicates 900 stage requests into 585 complete four-day single-stock simulations and checks the 180 website cases. Each case adds participation limits, latency, fees and impact in order. Differences use terminal values rounded to cents. The baseline still respects lots and price limits. The fill denominator counts all submitted shares including repeat submissions. No scenario probabilities or real capacity estimates are implied. Timings exclude interpreter startup and imports. Linux peak RSS for the parent and largest child do not measure aggregate concurrent memory.

The final command selects queue size and permanent impact from synthetic observations and checks held-out samples. Real calibration needs sequenced order, cancellation and fill records with comparable price benchmarks.

```sh
python scripts/build/decision_lab.py --workers 1
python scripts/build/decision_lab.py --workers 2
python scripts/verify/decision_calibration.py
```

## Five-day exit replay

Run `python scripts/build/exit_lab.py` to check the bilingual replay against 20
independent minute simulations. Each starts by buying 1,000 shares for CNY 10
each with CNY 10,050 available. Five days follow with three observations per
day at 09:30, 09:36 and 09:39 Shanghai time. Orders enter at 09:31. A 10%
participation cap rounds down to whole lots of 100. Both sides pay 0.05%.
A half-weight target on the first exit day requests a sale of 500 shares.
The other plans exit immediately, wait one day, or keep all shares. Unfinished
exits retry daily. No stop logic or intraday queue is inferred.

At 80% lower volume, each eligible interval allows one lot. Two suspended or
limit-down days leave 400 shares after day five. Suspensions carry the previous
mark. Groups require identical daily shares and cent-rounded total values.
The checks cover event order, volume, price restrictions and daily account
arithmetic, including deliberately corrupted examples. They cannot establish
point-in-time data quality or strategy robustness. Keep strategy selection and
out-of-sample testing separate from these deterministic illustrations.

A separate shared-account example nets opposing demands and allocates two
100-share executions by remaining demand. Compare with one hypothetical
200-share execution. Whole-lot rounding per fill can change who receives shares.
