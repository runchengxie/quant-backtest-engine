# Optional disposal settlement: proposed owner acceptance

[简体中文](optional-disposal.zh-CN.md)

**Design proposal; no disposal capability is implemented or admitted by this document.**
The current daily request supports distributions and caller-sourced integer stock
awards, but no account-bound voluntary disposal. A missing quote, delisting
notice, expired right or negative dividend must never remove underlying shares.

## Approach and scope

Extend the existing daily financial owner after its contract and precision gates
pass. Do not create a research-side cash ledger, disguise disposal as a dividend,
or add an independent simulator. A separate event-validation stage is useful,
but cannot claim cash or position settlement until the owner consumes it.

The first proposed execution profile is raw-share, long-only, one account and one
currency, with explicit supported session-opening cutoffs. Preserve UTC nanosecond
instants in inputs; reject intraday/off-calendar legs rather than rounding them
onto daily bars. Minute/native adapters are not implicitly included. Default empty
inputs retain old request/wire behavior and old checkpoints retain their runtime.

## Evidence and event identity

Use stable event/account/security identities and source digests. Label each input
as an account-observed receipt or a declared analytical scenario; an issuer notice
alone is neither account evidence nor an election. Preserve allocated rights,
recorded ownership, restrictions, eligible quantity, decision, submission,
acceptance, expiry, stock debit and cash credit independently. Unknown eligibility
cannot authorize disposal. Accepted quantity cannot exceed rights or available
ownership. Actual fractional-share allocation remains an independent source gate.

Each fact/leg has an effective UTC ns instant and an availability instant. The
first causal profile requires availability by its supported effective cutoff;
late-arriving corrections remain unsupported and must reject or preserve unknown
intervals, never backfill a supposedly known balance. A supplied future receipt
cannot influence earlier decisions. Actual/scenario classification is retained
in every output, not merged into a historical-cash claim.

## State and order interaction

1. Terms/recorded ownership create potential eligibility, not cash or disposal.
2. Submitted and accepted quantities retain their own status and times. A sourced
   freeze reserves accepted shares; absent freeze evidence cannot be invented.
   The implementation must validate availability again at debit and must not let
   the same shares be spent, sold or pledged twice. Corporate-action adjustments
   to rights/reservations require explicit rules or rejection.
3. Stock debit removes only the evidenced accepted quantity and recognizes the
   corresponding gross receivable and any evidenced fee payable. A pending claim
   is not spendable cash. Reconcile sellable inventory, T+1 state, reservations
   and open orders at this same owner boundary; conflicting orders cannot fill
   against disposed or frozen shares.
4. Cash credit clears the receivable/payable and credits net cash once. Until
   credit, buys use existing spendable cash only. Credit without a supported
   preceding entitlement/debit cannot fabricate proceeds in this first profile.
5. No election, rejection or expiry leaves underlying shares intact. Failure
   before debit has no disposal effect; failure after debit remains an unsettled
   claim with explicit uncertainty. Restoration needs an evidenced reversal and
   is not an automatic rollback. Residual security mapping does not create value.

## Precision and valuation gate

New monetary contracts require decimal strings/Decimal and explicit currency and
rounding rules. Current `_AdjustedNavLedger.cash`, dividend rights and daily
financial outputs are floats. Do not silently convert the new amounts and claim
exact decimal reconciliation. Before execution implementation, choose and test
an owner-wide Decimal or minor-unit path for this profile, including order fees,
NAV and serialization. A parallel exact-money ledger beside the real owner is
not an acceptable workaround. This is an implementation blocker, not solved here.

Distinguish gross receivable, fee payable and net claim. If a fee is already an
unconditional evidenced obligation at debit, recognize it there; a conditional fee
needs an explicit condition and recognition time. Avoid recognizing the same fee
again on payment. A known cash claim does not value unknown residual equity.
Missing held marks continue to make relevant interval return unknown, even when
cash arithmetic reconciles. Estimate/scenario marks cannot become executable
prices, and adjusted-price carry-forward remains a separate existing profile.

## Neutral synthetic acceptance family

The full fixture starts cash-only, buys 100 generic shares at 10 with zero trading
fees, and then has cash 0 and holdings 100. No historical security is used.
An independently sourced record allocates 80 exercisable units; 60 are accepted.
Every price is in one arbitrary currency; fixtures use explicit UTC ns cutoffs.

| Checkpoint | Held shares | Reserved | Gross receivable | Fee payable | Spendable cash |
| --- | ---: | ---: | ---: | ---: | ---: |
| Before sourced freeze | 100 | 0 | 0 | 0 | 0 |
| Accepted and sourced freeze | 100 | 60 | 0 | 0 | 0 |
| Debit 60 at 10; unconditional fee 2 recognized | 40 | 0 | 600 | 2 | 0 |
| Later net cash credit | 40 | 0 | 0 | 0 | 598 |

At a declared mark of 10, known assets net of that payable are 998 after debit
and after payment; payment is not a second loss. With an unknown residual mark,
full NAV and interval return remain unknown. This oracle is a proposed test, not
an executed financial result. The earlier shorthand "receivable 600" must not
hide the fee liability or defer an unconditional fee without a stated policy.

Required independent cases: full/partial/no election; submitted but rejected;
expiry; excess rights/ownership; cross-account misuse; duplicate event/leg;
separate debit/credit days; attempted purchase before credit; conflicting sell
and reservation; failure before/after debit; evidenced reversal; missing residual
mark; unsupported late evidence/off-cutoff legs; precision and serialization.
No-election, rejection, expiry and failure-before-debit cases must not remove
shares. Failure after debit must retain reduced holdings, the unsettled claim and
its uncertainty until an evidenced reversal; it must not restore shares silently.
Conservation tests also include ordinary
fills, fees and distributions so interaction is tested through the actual owner.

## Concrete integration and gates

- Request/SDK boundary: daily `contracts.py` and its SDK serializer; retain empty
  legacy wire shape, account binding and supported capability declarations.
- Existing owner: `daily/execution_sim/adjusted_nav.py`, `models.py`,
  `corporate_actions.py` and order/state helpers. Reuse the one authoritative cash,
  shares, reservations and receivables; do not add a replacement financial loop.
- Valuation/output: `valuation.py`, daily completeness certificates, holdings,
  action/settlement receipts, fees and attribution. An unsupported interval remains
  unavailable; gross/net, obligation/receipt and actual/scenario stay distinct.
- Accept provider-only synthetic request, direct SDK/wire parity and negative
  cases at immutable revisions, including precision resolution, before a platform
  pass-through. Then test the exact provider/consumer pair and only one declared
  research scenario. No historical family replay follows automatically.

Historical election, integer allocation, transfer registration and residual marks
need their own account evidence. This design cannot supply those facts or certify
any strategy return. Generic stale-price filling is not part of this work.
