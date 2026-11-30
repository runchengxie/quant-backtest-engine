# Sourced Stock Allocation Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Admit sourced integer daily awards through the existing financial owner.

**Architecture:** Daily-only immutable evidence binds an account and action. The
existing ledger recognizes the actual award at ex-date and releases it once.

**Tech Stack:** Python Core and standard-library SDK; existing Rust unchanged.

**Spec:** [Approved design](../specs/2026-11-30-stock-allocation-design.md).

## Implementation

- [ ] Write failing synthetic award, mismatch, causal and wire tests; capture RED.
- [ ] Add `daily/stock_allocations.py`, request and simulator optional inputs,
  ledger binding/receipts, SDK optional tape and adapter conversion. Keep minute
  types and default ratio path unchanged; reject unsupported evidence.
- [ ] Run focused tests, full Python checks, Rust required checks, synthetic CLI,
  ownership and external documentation validation. Preserve failed attempts.
- [ ] Update linked EN/ZH daily contract and ownership record; record immutable
  source and lock identities in retained task reproduction evidence.
- [ ] Commit, obtain independent root review, push authorized fork branch and
  open PR. Do not merge before root acceptance.
