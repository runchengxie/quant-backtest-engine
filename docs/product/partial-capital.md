# Explicit partial capital planning

[简体中文](partial-capital.zh-CN.md)

The optional local profile `DAILY_PARTIAL_CAPITAL_PROFILE` lets a caller
explicitly exclude held securities from **deployable planning capital**. It
keeps their native quantities and full-account valuation unchanged. It does not
assign their economic value zero, settle a delisting or create a second NAV.
A missing full-account mark still makes strict account returns unknown.

Import the profile from `quant_backtest_core.daily.decision_policy`, the distinct
`PartialCapitalRebalance` from `daily.decision_intents`, and checked helpers from
`daily.partial_capital`. The profile string is
`local-asia-shanghai-regular-prior-close.partial-capital.v1`.
Old v1/v2 profiles reject the new intent. The new profile also accepts ordinary
`Rebalance` with its unchanged full-account meaning, and `NoRebalance`.
Fresh-cash bootstrap uses an explicitly checked ordinary `Rebalance`; an empty
exclusion is not a partial intent.

## Supported state and shared projection

This profile requires adjusted fractional shares, CNY, `current_mark_only`,
finite nonnegative cash and long-only quantities, no corporate-action ledger and
zero receivables. It rejects raw-share and suspended-price-policy semantics.
The request binds the price-field spelling; the engine does not infer a vendor
column or reinterpret an execution mark as a different decision clock.

The public immutable `PartialCapitalState` contains session/stage, native cash,
shares, current prices, pending orders, price/quantity/currency metadata,
completeness flags and explicit corporate-action/receivable evidence. Both
mappings and pending records are copied and frozen. A state describes an
observation, not another ledger.

```python
state = partial_capital_state_from_observation(
    observation, price_field=request.layout.price_col
)
projection = project_partial_capital(
    state,
    excluded_capital_symbols=frozenset({"A"}),
    no_order_symbols=frozenset({"A"}),
)
intent = PartialCapitalRebalance(
    {"B": 0.5}, frozenset({"A"}), frozenset({"A"})
)
```

The observation helper requires the declared completed D session and its owner
valuation to agree, a valid same-session post-close decision timestamp, and a
later entry date. It checks `owner_execution_mark`, the caller-bound price
field, `adjusted_share`/`adjusted`/`CNY`, complete cash/quantities/receivables,
actual quantities and cash, and consistent mark amounts. Only a current mark
with same-session source and age zero becomes a current price. Unknown marks
stay `None`; cached values cannot be relabeled current. Fresh cash has no
completed valuation and therefore does not pass this helper.

At entry the owner constructs a separate `entry_before_strategy` state from its
actual cash, shares and current execution table after native events. It does not
label this pre-order state a completed session. Both stages call the same public
`project_partial_capital` calculation:

`K = cash + sum(current_price * shares for nonexcluded holdings)`.

`PartialCapitalProjection` returns `capital`, `included_values`,
`protected_current_value`, `protected_buy_obligations` and
`excluded_quantities`. These values budget new orders; they are not a NAV or
performance series. Weights are fractions of K. Included protected exposure and
its pending buy obligations reserve K once each. Excluded cached notional is
neither spendable nor subtracted again.

## Exclusion and execution rules

The excluded set E must be nonempty, contain positive native holdings and be a
subset of `no_order_symbols`. Targets cannot overlap protected symbols. Every
held security lacking a current mark must belong to E. Any outstanding native
buy **or sell** on E rejects the partial plan, because a natural order could
otherwise change the isolated holding. Other protected natural orders retain
their existing lifecycle. A returning quote does not automatically remove E;
the caller must explicitly change a later intent to include it again.

The actual entry revalidates the same frozen E. A new quote gap outside E cannot
silently expand it. Strategy cancellations/new orders occur only after budget
admission. Actual cash, fills, quantities, fees and full-account valuation remain
owned by the existing simulator.

For a synthetic account with 200 cash, A40 and B40 shares at 10, excluding A gives
K600. A half-K target for B sells 100 of B; A stays40. If A's quote is missing,
the existing numeric cache may still show account value1000, while strict
full-account performance remains unknown. If A later quotes12 but stays
explicitly excluded, K remains based on cash and B. Fees continue to reduce
actual cash through the native fee model; they are not deducted a second time.

## Typed failures and actual audit

`PartialCapitalProjectionError(ValueError)` exposes read-only `reason_code`.

| Code | Meaning |
| --- | --- |
| `pending_excluded_order` | E has an outstanding native buy or sell. |
| `missing_current_mark` | A nonexcluded holding has no current price. |
| `nonpositive_capital` | No positive deployable K. |
| `invalid_state` | Invalid cash/quantity, completeness flag or pending-order evidence. |
| `unsupported_basis` | Incompatible or unknown field/unit/currency/policy/CA/rights scope. |
| `invalid_exclusion` | Invalid, empty or unprotected exclusion, or no positive held quantity. |
| `invalid_session` | Inconsistent completed session or decision clock. |
| `invalid_mark_evidence` | Contradictory quantity, current provenance or amount evidence. |

A caller may deliberately turn only `pending_excluded_order` or
`nonpositive_capital` into its own `NoRebalance`. Other input/evidence errors
should propagate. At actual entry only `missing_current_mark` maps to the
existing `incomplete_entry_valuation` planning failure. The explicitly selected
`planning_failure_policy="skip_rebalance"` can skip that attempt while natural
owner processing continues. Existing protected-budget failures retain their
existing skip policy. Unsupported scope/evidence errors are not added to the
recoverable allowlist.

`summary["decision_policy"]["decisions"]` records proposed D decisions:
`action="partial_capital_rebalance"`, `excluded_capital_symbols`,
`no_order_symbols`, `decision_capital` and `capital_basis`.
The separate `summary["partial_capital"]` exists only for the new profile and
contains `basis`, `planned_rebalance_count`, `skipped_rebalance_count` and
`records`. Each actual entry record includes:

- `rebalance_date`, `entry_date`, and actual `excluded_quantities`;
- `capital`, `protected_current_value`, `protected_buy_obligations` (null if
  admission fails before a valid projection);
- `full_account_complete`, the existing entry coverage, without changing it;
- `actual_outcome`: `planned`, `skip_rebalance` or `rejected`, and `reason_code`.

`planned` means the order plan was admitted; it does not mean orders filled.
The existing planning-failure audit and optional position snapshots remain
separate. Old v1/v2 summaries gain no capital-audit key. The observation
dataclass gains optional `corporate_actions_present`: actual owner evidence for
this profile, otherwise `None`; field enumeration/asdict therefore has an
additive shape change. No serialized strategy selector is added to the product
wire contract.
