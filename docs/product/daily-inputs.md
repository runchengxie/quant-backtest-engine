# Daily execution inputs

[中文](daily-inputs.zh-CN.md)

Core 0.3.0 implements the independent daily graph, daily-input.v1 validation and python.daily backend. Release still requires merged-source and exact-wheel receipts. Install [daily] with the matching SDK. Task13 metadata, config and summary are reused unchanged; original financial tables remain.

## Explicit native request

`DailyReplayRequest` takes positions and pricing DataFrames, an
`ExecutionCalendar`, rebalance-date keyed `ClockSet` values, the owned
`ExecutionSimConfig`, mode (`ideal`, `capacity`, `adjusted`, `sequenced`),
price basis, corporate actions and an optional fee model. Keyword-only
`layout` and `decision_timing` are required. No strategy code, provider import,
executable command or serialized code is accepted as a selector.

`DailyInputLayout` names `price_col`, `mark_price_col`, `tradable_col`,
`buy_tradable_col`, `sell_tradable_col`, `currency`, `quantity_unit`,
`price_unit` and each selected column's `liquidity_units`. Unused selectors
are explicitly `None`. The owner uses the same price table for execution and
valuation, so `mark_price_col == price_col` is required; separate marks are
unsupported. For raw CNY prices, units are `raw_share` and `CNY/raw_share`;
adjusted basis uses `adjusted_share` and `CNY/adjusted_share`. Liquidity
units are `CNY` with multiplier 1, or e.g. `1000 CNY` with multiplier 1000.
The manifest adapter must compare currency and share basis against these
declarations. Native metadata alone is not manifest admission.

Lot sizes, T+1, liquidity multiplier and price-limit/listing selectors remain
solely in `ExecutionSimConfig`. Its parser and class were transferred
from Platform commit `7a618bddd8fdeee5dbe37fe5b54a9698e0de5355`, with a
NumPy-only dependency closure. Missing selected columns and enabled rule inputs
fail without source defaults. Instrument/rule columns must be supplied by the
caller. Legacy mode-specific kwargs remain on direct APIs; an adapter must
reject settings it cannot represent. Sparse targets do not imply missing
calendar sessions should be synthesized.

A new request with `corporate_actions=()` means no action request:
`legacy_corporate_actions()` maps it to legacy `None`. Nonempty tuples
require raw prices and the exact existing `CorporateAction` class and
normalization. Direct legacy APIs keep their different opt-in behavior:
raw `()` enables action evidence, while adjusted `()` raises.

## Local prior-session decision policy

Profile `local-asia-shanghai-regular-prior-close.v1` is restricted to
`Asia/Shanghai` regular sessions with the previous session's 15:00 close cutoff;
other calendar timezones are rejected. Callers must supply regular-session dates.
The date-only calendar does not establish exchange session hours: early closes
and other market calendars are unsupported by this profile.

The opt-in native Python call `run_daily(request, decision_policy=policy,
decision_universe=("A", "B"))` selects targets from actual owner state.
`policy(observation)` returns a symbol-to-weight mapping. Both keyword arguments
must be supplied together. This is supported only in `adjusted` mode; it is not
accepted by JSON manifests, the CLI, remote workers or checkpoint restoration.
Callable identity, strategy inputs and reproduction provenance remain the caller's
responsibility. A local callback is trusted code, not a security sandbox.

The request's nonempty static `positions` rows declare the entire immutable
rebalance/entry schedule; their weights are ignored on this opt-in path. A single
zero-weight placeholder row per decision is sufficient. Existing request admission
still applies. Every rebalance date must be the calendar session immediately before
its entry date. Its decision clock must be at or after 15:00 and before midnight
in Asia/Shanghai, and strictly before entry. The calendar must include those
rebalance sessions. Pricing still covers every execution session. The explicit
universe is fixed for the run and must name supplied pricing symbols; dated fees
must cover its markets and supplied execution dates before the callback runs.

Immediately before entry-day processing, the same financial ledger supplies an
immutable `DailyDecisionObservation` (from `daily.decision_policy`): declared
rebalance date, entry date and decision timestamp; last completed session date;
actual cash; positive held shares; and immutable pending-order residuals.
The first observation represents cash-only initialization with
`completed_session=None`. Later observations must end on the declared rebalance
session. No entry-day corporate action, price refresh, execution or quote is
observed. Prices, marks, NAV and future market-rule values are not supplied.
`sellable_shares` and `receivables` are explicitly `None` (unknown), rather than
invented from the previous day's T+1 limits or incompletely exposed rights.
A held-share balance is not proof that it can be sold.

Weights must be finite and nonnegative (Python and NumPy booleans are rejected), total at most one, with keys inside the
explicit universe; an empty mapping requests cash. Invalid targets fail before
that entry day's processing. The original ledger continues order generation,
cancellation, fills, costs and accounting; no holdings are reconstructed from
plans or fills. Unfilled buys do not become held shares, while unfilled sells
remain actual holdings. The callback runs once per declared entry and cannot add
sessions. Static calls retain their previous behavior. This interface adds no
restoration, external cash flows, complete receivables feedback, execution-time
strategy callback or original-strategy equivalence claim. Held shares suffice
for membership decisions, but a weight-deviation rebalance band is unsupported:
it would require confirmed marks and portfolio NAV from the previous completed
session and must fail closed when either is unknown. Entry-day quotes and target
weights cannot substitute for that valuation evidence.

## Sourced integer stock awards

`StockAllocation` from `quant_backtest_core.daily.stock_allocations` is a
daily-only caller assertion. Pass optional keyword-only `stock_allocations=()`
and `account_ref=None` to `DailyReplayRequest` or
`simulate_execution_adjusted_nav`. With awards, `account_ref` is required and
must match every allocation's nonsecret account reference. This binds evidence
to one simulated account; Engine does not authenticate source documents.

Each record supplies `event_id`, `symbol`, `account_ref`, integer
`record_shares` and `allocated_shares`, `available_date`, `effective_date`,
`source_ref` and lowercase 64-hex `source_sha256`. The action must distribute
stock; event and symbol must match. Exactly one award per event is allowed.
`record_shares` must be positive and exactly match actual record-date closing
holdings captured in this replay. Both quantities and their sum are bounded
by `2**53 - 1`; booleans and fractional inputs are rejected.

The actual award must equal the floor or ceiling of
`Decimal(record_shares) * Decimal(str(action.stock_per_share))`, using the
existing action's normalized ratio and fixed sufficient decimal precision.
No float tolerance widens these bounds. A zero award is valid when the
theoretical entitlement is below one share. Broader redistribution mechanisms
are unsupported; Engine never chooses the floor/ceiling itself.

This narrow profile requires `record_date < available_date <= effective_date`
and `effective_date == ex_date`. Availability declares that the evidence was
known **before that daily session opens**, not merely sometime during the day.
Intraday evidence and evidence first available after ex-date are rejected;
they cannot rewrite earlier holdings or NAV. The record session must lie
inside the executed replay. Imported record ownership is unsupported.

The existing daily owner recognizes the actual integer receivable at ex-date
and transfers it once on `stock_tradable_date`; cash, sell-lot and T+1 rules
remain with that owner. No cash in lieu is inferred. Award-enabled action
receipts add `theoretical_stock_shares`, `allocated_stock_shares`,
`allocation_account_ref`, `allocation_source_ref`, `allocation_source_sha256`,
`allocation_available_date` and `allocation_effective_date`. Before availability,
actual/source fields are missing; theoretical `stock_shares` remains visible.
After availability `stock_shares` reports the actual award. Calls without
awards retain the original ratio calculation and table columns.

In `daily-input.v1`, set optional `settings.account_ref` and optional
`tapes.stock_allocations` (inline rows or a hash-bound `ArtifactRef`). Quantity
fields use canonical nonnegative integer decimal **strings**; dates use
`YYYY-MM-DD`. Artifact contents undergo the same validation after loading.
Only raw-price `adjusted`/`sequenced` daily replay supports awards. The shared
`CorporateAction` and all minute contracts are unchanged. Synthetic 101-share,
0.45-ratio fixtures prove explicit 45/46-share release and later legal odd-lot
exit; real account-award source admission remains unverified.

## Clocks and supplied sessions

Every strict `YYYY-MM-DD` rebalance date has explicit information, decision
and entry clocks. Require information ≤ decision ≤ entry, and availability
≤ decision when availability is independently evidenced. Entry means earliest
eligible order time, not a realized fill. Other clock fields remain nullable;
there is no generic total ordering of all clocks.

`DailyDecisionTiming` preserves nullable signal, earliest-order, execution
window start/end, timing-policy ID and calendar reference. The mapping may be
empty for native callers with independent clocks. A future ResearchClock
translator preserves every supplied field and source constraint: information
≤ signal ≤ decision ≤ valuation; decision ≤ earliest order; paired window
bounds with decision ≤ start ≤ end ≤ valuation; earliest order ≤ end.
Earliest order may be later than window start. Entry is the maximum of the
two supplied lower bounds, the sole lower bound, or unknown without either.
Unspecified availability stays unknown. `utc_ns` converts aware timestamps
to exact UTC nanosecond strings without float epoch seconds, preserving
nanoseconds even beyond JavaScript's safe integer range.

Calendar dates are labels, not instants. `ExecutionCalendar.from_dates`
sorts and deduplicates strict valid dates. The exact installed IANA timezone
identifier is retained. The semantic digest hashes UTF-8 JSON with ordered keys
`schema`, `timezone`, `open_dates`; schema `execution-calendar.v1`;
`ensure_ascii=True`; compact comma/colon separators; no BOM; exactly one LF.
The constructor rejects mismatches. An `ArtifactRef.sha256` instead hashes
the exact original artifact bytes; it need not equal this semantic digest.

`execution_dates(calendar, start=..., end=...)` is inclusive.
`execution_date_map(signal_dates, shift_days, calendar)` retains original
arithmetic: shift ≤ 0 chooses the first supplied session on/after the signal;
positive shift N chooses the Nth supplied session strictly after it.
Exhausted keys return `None`; legacy wrappers omit those keys.
Empty input never fetches a provider, creates weekdays or invokes a future
callback. A tuple or digest cannot prove the real market-calendar horizon.
The later executable profile must check target coverage against supplied
sessions, without claiming an invented calendar-coverage authority.

## Supported summaries and unknown evidence

`summarize_execution(daily, fills, evidence=...)` returns only
`daily_return`, `cumulative_return`, `turnover`, `total_fees` and
`valuation_complete`. `DailySummaryEvidence` is immutable, uses schema
`daily-summary-evidence.v1`, declares each table available/unavailable, and
aligns valuation/zero-flow flags exactly to daily row order. Availability
attests the entire declared run interval, including explicit empty evidence,
not simply that a DataFrame exists. These are owner/caller assertions, not
source authentication inferred by Engine. Contradictory status or row
alignment fails.

A True valuation flag attests complete opening/closing marks, cash, holdings
and receivables for that return interval. A True zero-flow flag proves no
external capital throughout the interval, including initial-to-first-row.
Only finite owner `executed_return` values with both flags True survive;
unknown positions stay `None`. Full supported ordered returns compound
using the original product-minus-one. Never compound a dropna subset.
For literal initial NAV 100, closing NAVs 110 and 99 and owner returns
0.1 and -0.1, the cumulative return is -0.01.

Complete marks with a deposit can still give `valuation_complete=True`
and unknown return. This seam does not implement flow adjustment; the exact
`CapitalObservation` path still requires its existing complete initial and
ordered before/after-flow observations. Supported empty daily evidence gives
`()`, 0.0, True; unavailable empty gives `()`, None, False.

Turnover remains unknown until a named original basis is supported; gross
currency notional is not a rate. Fees sum finite `cost_commission`,
`cost_stamp_tax` and `cost_transfer_fee` from one declared complete
actual-fills source. Explicit supported empty fills with all three columns
give zero. Missing status, column or component gives unknown. No daily
fallback, daily-plus-fill addition, `transaction_cost` addition, second cash
debit or additional impact debit is performed.

Original financial tables, period/turnover conventions and arithmetic remain
owned by the extracted execution implementation. IC, alpha and broad research
statistics remain Platform; Task 15 reconstructs the original statistics,
including H1/H2 sums, from owned results with compatible wrappers retaining
the owned result-class identity. This conservative summary is not a claim of
parity with that research dictionary.

## Product wire and example

The complete synthetic request is tests/fixtures/product/daily.json with daily-calendar.json. Inputs are exactly positions and pricing; an explicit corporate_actions tape is required. Settings contain mode, config, layout, decision_clocks, decision_timing and fee_model; unknown fields fail. Decimal config values, weights, prices, liquidity and fee rates are decimal strings; clocks are exact UTC-nanosecond strings.

Python layout.liquidity_units remains a mapping; the wire uses [{"column":"amount","unit":"CNY"}] to separate dynamic column names from monetary keys. Duplicate columns, unknown record fields and unrepresentable units fail. fee_model accepts only null, fixed detailed or dated structures, never module paths. portfolio_value equals initial cash. The product is restricted to CNY, Asia/Shanghai and explicit raw/adjusted share units.

run_daily has no policy/scenario/flow/risk/forecast transformation and no checkpoint/restore. Ideal rejects trading controls; capacity accepts liquidity/participation limits, general or side-specific tradability, execution windows and zero-fill abort, but rejects `enforce_price_limits`, `enforce_listing_status`, `enforce_t1`, non-null `round_lot`/`sell_round_lot`, corporate actions and fees before execution. Capacity requires `unfilled_buy_action=keep_cash` and `unfilled_sell_action=keep_position`; alternatives are rejected; it has no share/cash/fee ledger; adjusted/sequenced retain the original modeled cash/share path. Each return requires complete opening and closing valuations. The fresh run opens with finite positive configured cash and no holdings or receivables. Under the default valuation policy, later interval endpoints require positive finite current marks for actual held shares and outstanding stock rights on both adjacent ledger dates. Future targets and exited zero-share symbols do not require marks. A missing mark makes that interval and the next interval unknown; support resumes after two complete endpoints. Original carried NAV/returns remain unchanged in raw owner tables. Adjusted/sequenced reject active `enforce_listing_status` before execution because the preserved buy path does not enforce it.

## Installed synthetic example

Run the committed synthetic fixture using the matching ordinary wheels:

```sh
quant-backtest capabilities python.daily
quant-backtest run-manifest tests/fixtures/product/daily.json \
  --artifact-root tests/fixtures/product --output-root "$DAILY_OUTPUT"
```

The neutral adapter preserves explicit liquidity selectors and their unit declarations; it disables the legacy parser's automatic `amount` addition. A custom `turnover_cny` column needs only its own CNY unit, with no `amount` column. Direct legacy parser defaults remain unchanged.

## Held-position endpoint coverage

`ExecutionAdjustedNavResult.valuation_marks` is an additive optional DataFrame
(default `None` for older constructors). Successful ideal, adjusted and sequenced
owners emit one row per `daily` row, after execution, directly from the live
shares, cash and rights ledger. No targets or fills are replayed to infer holdings.
The original daily, order, fill, cash and corporate-action arithmetic is unchanged.

Rows contain `trade_date` (the same YYYYMMDD label as `daily`), `held_symbols`,
`held_count`, `stock_receivable_symbols`, `required_marks`, `current_marks`,
`missing_symbols`, `cash_complete`, `receivables_complete`, `endpoint_complete`
and `reason`. Symbol collections are sorted tuples (arrays on the JSON wire).
Required marks cover the union of positive held shares and positive outstanding
stock rights. Under the default `current_mark_only` policy, only the current supplied finite
positive quote certifies an endpoint. A cached last price may preserve raw NAV
but does not count as a current mark. The explicit suspension policy below can
certify an endpoint using separately reported carried-price evidence.

Cash and cash/stock receivable amounts must be finite. A known cash receivable
after selling the shares needs no stock quote. Pending stock rights still need
their current raw mark; existing corporate-action rejection rules remain active.
Success reasons are `current_marks`, `cash_only` or `cash_and_receivables`.
Failures are semicolon-separated `missing_current_price`,
`invalid_position_quantity`, `nonfinite_cash` or `nonfinite_receivable`.

`run_daily` fails closed when owner coverage is absent and rejects misaligned
rows. It certifies an interval only when both adjacent endpoints are complete,
using the known fresh-run cash state for the first opening endpoint. Recovery
therefore leaves the return from the last incomplete endpoint unknown. This
evidence checks supplied prices, not their independent source authenticity.
The product preserves `valuation_marks` in raw `tables` and `owner_tables`;
the normalized economic `valuations` event ledger remains unavailable. Capacity
has no such ledger and does not gain valuation certification.


## Explicit suspension valuation {#explicit-suspension-valuation}

`ExecutionSimConfig` accepts three optional fields. Old `daily-input.v1`
manifests may omit all three and retain the default behavior.

| Field | Default | Opt-in requirement |
| --- | --- | --- |
| `valuation_policy` | `current_mark_only` | `suspended_last_quote` |
| `valuation_suspension_col` | `None` | A normalized, nonempty separate Boolean column |
| `valuation_max_stale_sessions` | `None` | A positive integer, excluding Boolean values |

The opt-in applies only to `adjusted`/`sequenced` replay using adjusted synthetic
total-return units, with no corporate-action events. Raw-share, ideal and capacity
requests reject it. Referenced action tapes are loaded and checked before
execution; only an empty tape is accepted. Direct `simulate_execution_adjusted_nav` callers must pass
`price_basis="adjusted"` and leave `corporate_actions=None`; direct adjusted `()`
retains its existing rejection. A suspension column must differ from all declared execution inputs: price,
general/directional tradability, price-limit and listing selectors, liquidity
columns, `trade_date` and `symbol`. It is a caller assertion of
suspension, never inferred from a missing quote or blocked buy/sell permission.
On the wire the selected column is required on each pricing row and accepts
Boolean or null values. Missing rows, nulls and unknown native values do not
prove suspension; only an actual Boolean `True` qualifies.

For example, synthetic callers can explicitly choose:

```python
config = ExecutionSimConfig(
    enabled=True,
    valuation_policy="suspended_last_quote",
    valuation_suspension_col="is_suspended",
    valuation_max_stale_sessions=2,
)
```

A positive finite current quote always wins. With no valid current quote, an
actual held symbol qualifies only when its suspension flag is explicitly true,
the live ledger already holds a positive finite cached price matching the
latest actual strictly prior valid quote, and its age does not exceed the
configured limit. Age counts all supplied replay sessions, including sessions
with no quote for that symbol; the previous session has age 1. The owner checks
only strictly prior dates and never substitutes a future observation.
`prepare_execution_tables` must enable the policy and use the suspension selector
declared by the replay. Prepared tables bind their reserved execution selectors;
missing or conflicting projection metadata is rejected even when replay kwargs
omit the original trading controls.

Opt-in table preparation normalizes a copy of pricing keys to daily session
labels for validation, then rejects every duplicate `(trade_date, symbol)` key before deduplication, including
identical rows and contradictory suspension flags in either order. The direct
default policy retains legacy first-row handling; neutral replay requests already
reject duplicate pricing keys. Validation does not change executable date parsing.

This policy attests existing ledger valuation and changes no cash, holdings,
fees, target sizing, fill logic or executable price. A missing executable quote
still produces no fill. Suspended prices can be stale; a complete endpoint means
complete **under the declared policy**, not independently verified fair value or
liquidation proceeds. Corporate actions, stock rights, delisting recovery values
and unknown suspension metadata are outside this opt-in. Raw-share support would
need a separate corporate-action and rights valuation contract.

`valuation_marks` additionally reports `valuation_policy`,
`policy_valued_symbols`, `policy_quote_dates`, `policy_quote_ages` and
`unresolved_symbols`. The policy symbols are sorted; quote dates (ISO date
labels) and integer session ages are parallel tuples in the same symbol order.
Empty collections are `()`, represented as arrays on JSON transport, so columns
remain compatible with Parquet even when all rows have no carried marks.
Numeric ages use decimal strings on the product result wire. `current_marks`
and `missing_symbols` retain their current-quote meanings; a carried symbol
remains in `missing_symbols` but leaves `unresolved_symbols`. The success reason
`suspended_last_quote` identifies carried evidence; incomplete mixed endpoints
can also include `missing_current_price`. Both adjacent endpoint requirements
still apply to summary returns. The normalized `valuations` event table remains
unavailable.


The native `execution_summary` and normalized product `summary` both include
`valuation_policy` and `policy_valued_endpoints`. The latter counts closing
endpoints with at least one separately reported carried mark, including mixed
endpoints that remain incomplete for another symbol. It is zero for the default
policy. The native count is an integer; the product wire uses a decimal string.
Consumers must retain these fields with `valuation_complete`: policy-complete
valuation does not imply that every mark was current.

## Explicit local daily intents (v2)

The opt-in Python profile `local-asia-shanghai-regular-prior-close.v2` uses the same
single financial owner and prior-session callback clock as v1. Select it with
`run_daily(..., decision_profile=DAILY_DECISION_INTENTS_PROFILE)`. Import that
constant, `NoRebalance`, and `Rebalance` from `quant_backtest_core.daily.decision_policy`.
The default v1 mapping interface and static replay financial tables retain their
behavior; `{}` remains liquidation in v1. v2 requires a typed intent:

- `NoRebalance("reason_code")` skips strategy target creation, cancellation and
  target-cash reset. It does not pause fills, expiry, zero-fill aborts, corporate
  actions, settlement or T+1 updates. The result records its explicit reason.
- `Rebalance(weights, no_order_symbols=frozenset())` applies full-target semantics
  to every unprotected symbol. Empty weights still liquidate unprotected holdings;
  zero weight is a sell target. Weights and protected names must be disjoint,
  including zero weights. Symbols must belong to the explicit universe and weights
  must be finite, nonnegative, non-bool numbers totaling at most one.

Protected pending orders retain their original objects, remaining quantities and
notionals, creation dates, deadlines, fill history and native fee identity. They
may still fill or expire, and corporate actions may cancel them. A skipped decision
never renews an existing deadline. Native fee groups include the trade date, so
protection does not combine minimum commissions across sessions.

Every v2 percent target, and every protected rebalance including empty weights,
requires complete entry-session owner valuation before strategy order mutation.
The latter restriction keeps target-cash diagnostics truthful even without active
weights. `NoRebalance` does not require valuation. The owner rejects a mixed target
when protected holdings and stock rights, remaining protected buy obligations and
active target notionals exceed NAV. Protected sells do not supply assumed proceeds;
weights are never privately normalized. Native available-cash and fee controls still
bound actual fills. Target cash is the nonnegative residual after active targets,
protected exposure and protected remaining buy obligations, before fees; it records
that decision's plan and is not recomputed when an order later expires. A failure
following entry-day corporate actions does not roll back those native actions.

A v2 observation's immutable `valuation` is `None` initially. Later it captures the
previous completed session from that owner's daily NAV and endpoint mark coverage,
before next-entry quotes or actions. It contains per-symbol held and stock-right
quantities and values, actual price field, quantity/price basis, currency, cash and
receivable completeness, policy, source session/age and missing reasons. `nav` is
`None` unless coverage is complete and the owner's NAV is finite and positive.
Legacy finite NAV or cached last prices alone do not certify it. Marks distinguish
`current`, `policy_valued` suspended quotes, and `unknown`; policy values never become
current quotes. Date-only source and valuation clocks remain `None`,
`time_semantics="session_date_only"`, and `close_confirmed=False`. In particular an
`adj_open` mark is an owner execution mark, not evidence of a confirmed close.

Set `require_completed_valuation=True` to reject unavailable completed valuation
before invoking the callback and before next-entry corporate actions. This requires
the owner's declared mark basis, not a close-price capability. The optional
`allow_initial_cash_bootstrap=True` admits only the fresh initial cash-only state
with finite positive configured cash, no holdings, rights or pending orders; its
valuation remains `None`. Both flags require v2 and must be bools; bootstrap also
requires the valuation requirement. There is no implicit fallback intent. JSON,
CLI callable transport, restoration, external flows and close-confirmed valuation
are outside this local profile.

A v2 entry-planning rejection raises `DailyPlanningRejected` (a `ValueError`
subclass, from `daily.decision_intents`). Its frozen `context` records the reason
code, `stage="entry_planning"`, entry date, native cash/shares, and only that entry's
already-observed corporate-action rows and native order cancellations. No strategy
target cancellation has occurred. `account_complete=False` explicitly prevents
this diagnostic snapshot from being treated as a completed result or restore point.
Native actions are not rolled back. Other validation errors retain their own error
paths; this exception does not conceal unrelated financial or input failures.

### Opt-in continuation after entry-planning failure

`run_daily(..., planning_failure_policy="skip_rebalance")` is available only for
adjusted replay with a native v2 policy. The default `"raise"` preserves the
exception above and all default financial tables. Unknown values and incompatible
profiles are rejected before account processing; the option does not change the
request or its fingerprint.

The opt-in consumes only the owner's `incomplete_entry_valuation`,
`unvalued_protected_stock_right`, and `protected_budget_exceeded` planning guards.
These occur after entry-day corporate actions and native cancellations, but before
strategy order cancellation, new targets or target-cash mutation. The new rebalance
is skipped while the same ledger continues natural pending fills, deadlines,
T+1, fees, corporate actions and daily marks. Native actions are never rolled back,
and old orders keep their original identity and deadlines. Unknown planning reasons
and other errors still raise.

Only opt-in results add `summary["planning_failures"]`, containing `policy`,
`skipped_rebalance_count`, and `records`. Each record has
`actual_outcome="skip_rebalance"`, `reason_code`, `entry_date`,
`strategy_order_actions_changed=False`, and `native_continued=True`. The separate
decision-policy journal still records the proposed prior-session intent. Neither
journal certifies complete valuation: missing marks and unknown interval returns
remain unknown under the original coverage rules. Skipping does not restore an
account from an exception context, supply a price or claim executable capacity.

## Optional raw-share sell-attempt diagnostics

For the in-process Python native daily owner, set
`ExecutionSimConfig(record_sell_attempts=True)` with an enabled simulator,
`mode="adjusted"` and explicit `price_basis="raw"`. Here **adjusted mode**
means execution-adjusted account replay, not adjusted prices. Other modes,
adjusted price basis and an implicit basis are unsupported with this option.
The serialized `daily-input.v1` product config does not adopt this option.
Existing market-rule admission restrictions still apply.

The default is off: `result.sell_attempts is None`, with no new summary
metadata. On returns a typed DataFrame, including a typed empty frame when
there were no eligible sell-order visits, plus `summary.sell_attempt_diagnostics`.
This is observational evidence; it changes no request, rounding, fee, fill,
cash, position or valuation calculation. It does not certify historical causes,
continuous valuation, calibrated impact or account completeness.

The table schema is `daily.raw-sell-attempt.v1`:

| Fields | Type and meaning |
| --- | --- |
| `schema_version`, `phase`, `side` | Text: schema, logical `native_sell_attempt` phase and `sell`; not observed intraday events |
| `order_key`, `attempt_key`, `trade_date`, `attempt_ordinal`, `symbol` | Run-local order key; order/session/ordinal attempt key; ISO session date; uint32 ordinal; native symbol |
| `outcome`, `stop_stage`, `reason_code` | `filled` or `not_filled`; actual branch stage and observed reason below |
| `original_requested_quantity`, `original_requested_notional` | Native original request; quantity is null when the owner used a notional-only request |
| `remaining_request_quantity`, `remaining_request_notional` | Native remaining request before the attempted mutation, when computed |
| `pre_trade_shares`, `pre_trade_sellable_shares` | Native held and T+1-limited sellable quantities if the sizing stage was reached |
| `capacity_notional`, `capacity_quantity`, `pre_lot_quantity`, `post_lot_quantity` | Existing capacity and min-request/capacity/sellable quantity, before and after the existing lot policy |
| `observed_execution_price`, `actual_fill_quantity`, `filled_notional` | Native observed price and actual committed fill; a positive candidate is not a committed fill |
| `reservation_status`, `reserved_shares` | Always `unsupported` and null: this path has no separate reservation contract |

Numeric observations are float64 in the owner's existing raw-share/currency
units, preserving binary64 values; they do not introduce another monetary or
quantity ledger. Nonfinite or uncomputed observations are null. Actual fill
quantity and notional are zero only for an observed normal no-commit outcome.
Listing/limit/quote early exits leave later sizing fields null. Do not replace
null with zero or infer reserved shares from held minus sellable shares.

Reasons are `listing_not_tradable`, `limit_down_gate`,
`missing_execution_price`, `zero_capacity`, `zero_pre_lot_quantity`,
`zero_after_lot_quantization`, `below_notional_threshold`,
`fee_cash_not_committed` and `filled`. Capacity folds several existing gates
and liquidity constraints together: `zero_capacity` does not identify which
one caused it, and no code asserts a broker/exchange rejection. A partial
committed fill is `filled`; its residual is not a speculative failure reason.
Completed orders filtered before the sell loop are not attempts.

An order key reuses the existing native fee-order key components: formation,
entry, side, symbol and start-session index. An attempt adds its actual session
and within-order/session ordinal. These keys require an **outer run identity**;
they are not globally unique or stable real-order identities across runs,
accounts, versions or changed input ordering. The caller retains run/source,
dependency and frozen-input hashes alongside the table, not in a new engine
manifest or a second account ledger. Final order status is still a later summary,
never a replacement for a same-session attempt record.

Exceptions propagate unchanged. Trace persistence for an aborted run is not
guaranteed; an absent failed-run trace does not prove no attempt occurred.
The raw-share path does not gain the adjusted-price `suspended_last_quote`
policy through diagnostics, nor does it gain cached-mark source dates or ages.
