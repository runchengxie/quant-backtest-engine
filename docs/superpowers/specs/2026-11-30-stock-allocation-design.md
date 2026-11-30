# Sourced daily stock awards

[简体中文](2026-11-30-stock-allocation-design.zh-CN.md)

The existing daily financial owner accepts an optional account-specific integer
award linked to a caller-normalized stock action. A separate daily record avoids
changing the shared minute `CorporateAction` contract. A second ledger and inferred
rounding were rejected because the caller must supply the actual award.

The approved narrow contract requires request/allocation account identity, event
and symbol identity, integer record holdings matching the captured close, integer
award within the exact decimal floor/ceiling of theoretical entitlement, source
reference/hash, and an ex-date-effective award known before that session opens.
Later evidence is rejected; no retrospective valuation, source authentication,
historical actual-award admission, minute support or cash in lieu is claimed.
Ratio behavior remains the default. Existing release, sell-lot and T+1 rules own
settlement and execution. Receipts retain actual and theoretical quantities and
source/account identities. Acceptance uses synthetic 101-share holdings and a .45
ratio with explicit 45/46-share awards and a later legal complete odd-lot sale.
