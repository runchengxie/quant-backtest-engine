# Daily position snapshots

[简体中文](daily-position-snapshots.zh-CN.md)

Use `run_daily(request, retain_daily_positions=True)` to retain completed,
per-symbol positions from the existing adjusted owner. The default is false;
`position_snapshots` is then `None`. Ideal, capacity and sequenced replay do not
support this option and reject it before execution. The lower-level adjusted
simulator accepts the same boolean keyword.

The optional `result.position_snapshots` table reads the owner's live quantities
after that session's native events and execution. It does not reconstruct
quantities from fills or maintain another ledger. Existing daily cash, NAV,
orders, fills, fees, strict valuation and raw corporate-action `holdings` remain
unchanged. An empty account or empty run returns an empty table with the same
columns, without synthetic zero-quantity positions.

| Columns | Meaning |
| --- | --- |
| `trade_date`, `symbol`, `shares` | Completed session and native held quantity. |
| `sellable_shares` | Null: the owner has no separately certified completed-session T+1 balance. Its intraday sell allowance is not presented as one. |
| `stock_receivable_shares`, `cash_receivable` | Existing native corporate-action rights; no inferred entitlement. |
| `current_mark` | Valid current execution mark, otherwise null. |
| `strict_mark`, `strict_held_value`, `strict_stock_receivable_value` | Current mark or an explicitly admitted existing valuation-policy mark and corresponding values; null for unknown marks. These are symbol marks, not certification of the whole account. |
| `numeric_mark`, `numeric_held_value`, `numeric_stock_receivable_value` | Current-or-owner-cache values underlying the existing numeric path. Cache alone never establishes completeness. |
| `mark_status` | `current`, `policy_valued`, or `unknown`. Only the existing explicit bounded suspension policy can qualify a stale mark. |
| `numeric_quote_date`, `numeric_quote_age_sessions` | Actual quote date observed for the native cache and age on the supplied full session calendar. Never inferred from future quotes. |
| `endpoint_complete`, `valuation_policy` | Existing whole-account endpoint coverage and selected policy, unchanged. |
| `price_field`, `quantity_basis`, `price_basis`, `currency` | Request layout metadata. Lower-level calls without layout metadata leave unavailable units/currency null rather than guessing. |

Cash remains in `daily`; it is not repeated for each symbol. Snapshot values can
be reconciled with that owner's numeric invested value and receivable fields.
They cannot repair missing quotes or turn the cached numeric path into complete
performance. A missing quote does not imply delisting. Listing status controls
execution; it does not extinguish shares, create cash recovery or authorize a
write-off. Existing raw dividend/stock distributions retain their supported
semantics; there is no delisting settlement contract in this option.

The result dataclass gains an optional field. `dataclasses.asdict` and field
enumeration therefore include `position_snapshots=None` even with the default
option. Existing financial tables and summaries are preserved; serialized result
objects are not promised to be byte-identical. Raw stock rights still require
valid raw marks under the existing fail-closed corporate-action validation.
