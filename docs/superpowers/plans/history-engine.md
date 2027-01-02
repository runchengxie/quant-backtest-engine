# Engine delivery and synthetic checks · Implementation history

[简体中文](#历史计划)

Use the workflow and fill plans to interpret the proposed acceptance tests.

These are historical proposals. Task marks record the plan at the time. Check the current code and test results before relying on a step. Each filename links to the original revision.

## 历史计划

[English](#engine-delivery-and-synthetic-checks--implementation-history)

引擎交付与合成数据测试。下方按日期收录当时的设想，勾选状态只反映原计划。展开后可通过文件名查看当时的完整版本。实际行为请以当前代码和测试为准。

<details>
<summary>2026-11-16 · Engine delivery acceptance · 交付验收</summary>

[2026-11-16-delivery-acceptance.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-11-16-delivery-acceptance.md)

# Engine delivery acceptance

Goal: close the existing reusable Engine delivery with reproducible installed
financial examples and verified deployed bytes. This resumes the approved reusable
product design and Tasks 19–20; it adds no financial model or consumer cutover.

Source baseline: `062a820de013d824686e6b5f6582843618929d27` (PR 26).

- ☐ Build independent SDK/core wheels; run isolated SDK 3.11 and core 3.12/3.13
  profiles from neutral directories. Execute the existing Rust account walkthrough,
  minute recovery, scenario callback, bounded-planning oracle and daily financial
  fixture. Preserve exact source, wheel, dependency and result identities externally.
- ☐ Add a standard-library deployed-site verifier with tests for stale revision,
  changed bytes and invalid receipt paths. Compare all receipt-listed files,
  including both renderers and evidence assets. Network failures and hash mismatches
  remain failures. Integrate its tests into the existing docs workflow.
- ☐ Update paired product entry documentation with the verified source combination,
  executable acceptance commands and explicit remaining gates. Keep original dated
  migration/checkpoint history. Do not imply PyPI publication, Runtime v9 readiness,
  empirical calibration or general nonconvex solver support.
- ☐ Run required Engine checks, review the whole diff once, deliver through an
  owner PR, verify current-target CI, merge, verify deployed exact-source bytes,
  and remove only this task's clean branch/worktree.

Review focus: never treat unavailable ledgers as zero; install wheels without
Platform/Runtime/Research; preserve source-specific legacy recovery; do not fetch
receipt paths outside the declared HTTPS site; do not retry a content mismatch into
success. Original task resources are preserved because they were not created by this
continuation. Generated evidence belongs under the configured Engine DATA_ROOT.

</details>

<details>
<summary>2026-11-18 · Event workflow · 事件处理流程</summary>

[2026-11-18-event-workflow.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-11-18-event-workflow.md)

# Event workflow implementation plan

> Execute inline using the executing-plans workflow.

**Goal:** Separate account feedback from book microstructure, animate the home workflow and close the missing explicit command/response latency replay primitive.

**Architecture:** Add a standalone, versioned, deterministic microstructure replay API around the existing Python matching owner. Preserve all native/product contracts and legacy traces. Generate a separately source-hashed synthetic queue demo from this API. Use it on the existing book route; add a feedback route projecting existing owner-produced scenario records. Share accessible step controls and visibility/reduced-motion lifecycle for the new conceptual and queue players.

**Spec:** User approved the preceding distinction between account feedback and exchange event replay, six distinct primary mechanism entries, more meaningful motion and an animated home workflow. The user also requested continuing unfinished backtest algorithms/processes. Repository inspection finds merged provider/consumer migration, while explicit network-command timing replay and Nautilus product L2 integration remain distinct gaps. Complete the timing primitive here, audit adapter and calibration gates explicitly, and preserve their individual evidence requirements.

## Constraints

- One matching owner; no new cash ledger or inferred real queue position.
- Exact integer nanoseconds, integer cents/shares; explicit arrival tie sequence. Validate the full request before mutation, reject duplicate order identities and unsupported commands.
- Supplied latency only, no fitted distribution or live venue claims. Separate exchange-effective events from response delivery order.
- New diagrams display stored values; browser animation never computes fills/accounting.
- Six distinct primary navigation destinations; all historical URLs/anchors survive.
- English default and paired Chinese catalogs. Direct Chinese prose.
- Fresh external task output directories; existing production/data aliases untouched.

## Tasks

- ☑ Hand-oracle and malformed-request tests for arrival/response timing, FIFO, cancel races, same-clock order and multi-level fills.
- ☑ Implement immutable snapshots and standalone timing replay with provenance digests, bounded inputs and explicit outcome statuses.
- ☑ Export and verify source-bound synthetic queue examples; validate installed wheel behavior.
- ☑ Add a distinct account-feedback presentation and route from the retained scenario evidence.
- ☑ Add queue/depth event animation and home conceptual flow with looping/manual/reduced-motion/offscreen controls.
- ☑ Align six mechanism entries and paired scope/acceptance docs; record remaining algorithm gates with concrete entry conditions.
- ☐ Run required native/core/ownership/site/browser checks, inspect mobile/dark visuals, merge and verify exact live revision.

</details>

<details>
<summary>2026-11-18 · Execution fidelity and mechanism presentation · 成交模拟与机制说明</summary>

[2026-11-18-execution-fidelity.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-11-18-execution-fidelity.md)

# Execution fidelity and mechanism presentation implementation plan

> For agentic workers: use superpowers:executing-plans, inline execution.

**Goal:** Make execution evidence and remaining production gates inspectable; present mechanisms with the standards site's restrained document and diagram vocabulary.

**Architecture:** Preserve the financial owners and pinned native wire contracts. Add an explicit full-depth snapshot reconstruction diagnostic alongside the historical best-quote diagnostic. Validate same-price FIFO, arrival timing and cancellation races against hand oracles; keep any external comparator isolated. Group the website by mechanisms, with implementation boundaries and reference links adjacent to demonstrations.

**Spec:** User-approved continuation of L2 reconstruction, execution assumptions and independent HftBacktest evaluation; website reference is quant-workspace-standards at e63f5d7. No claim of live execution calibration or production approval.

## Constraints

- Synthetic fixtures only in source; generated evidence outside source.
- Preserve existing replay behavior and request/result schemas.
- No silent fallback, second cash ledger, or union-of-backends capability claim.
- English default and paired Chinese catalogs/docs; preserve all old lesson URLs.
- Continuous loop, pause, previous/next, reduced-motion and keyboard behavior remain supported.
- No new production dependency on Backtrader or HftBacktest in this batch.

## Tasks

- ☑ Add a strict, explicitly scoped depth-reconstruction API with tests for initial depth, deeper-level mismatches, unknown cancellation, out-of-order input, and ambiguous snapshot boundaries. Missing evidence must remain unavailable.
- ☑ Add hand-oracle execution fidelity checks for queue priority and arrival/cancel races. Inspect pinned Nautilus queue/latency APIs and record adapter-specific gaps. Evaluate an external comparator in an isolated environment if its locked distribution is obtainable.
- ☑ Add paired execution acceptance and framework comparison documentation, with production gates and exact test commands.
- ☑ Replace eight equally weighted homepage experiments with mechanism groups; retain shared account and advanced diagnostics below. Use localized formal titles and nearby scope statements.
- ☑ Align page and diagram typography, strokes, markers and colors with the standards site. Preserve numerical/source identity and all interaction contracts.
- ☐ Run affected core tests, native required checks, strict site build, browser verification and prose review; deliver through PR and verified Pages publication.

</details>

<details>
<summary>2026-11-18 · Native depth execution and onboarding plan · 订单簿深度与使用入门</summary>

[2026-11-18-native-depth.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-11-18-native-depth.md)

# Native depth execution and onboarding plan

Execute inline. User approved advancing the remaining L2 product integration and account-feedback loop, then requested a plain-language README with technical material under docs and event-level support using available data.

## Design

Add a distinct versioned native depth request/result and opt-in product provider. Nautilus 0.66.0 remains the sole execution/accounting owner. Normalize ordered snapshots/price-level deltas into upstream L2 events; preserve event/available clocks and sequence. Supplied limit orders, cancels and bounded target-position decisions execute at declared eligible events. Target decisions read actual upstream holdings, cash and working orders. Keep all v1/v2 contracts and historical checkpoints unchanged.

Input explicitly declares event semantics and units. Market-by-price depth carries aggregate level quantities; historical order identities/queue calibration require separate evidence. Validate whole inputs, chronological order, identity, precision and snapshot initialization before engine mutation. End-of-run must include an explicit observation horizon so configured in-flight commands can be observed. New capability identifiers apply only to the new provider.

Inspect retained event-data inventory read-only. Produce a normalization/eligibility assessment in external task data, without publishing raw inputs or changing authoritative data aliases. Pair concise English/Chinese READMEs; move detailed capability and acceptance explanations into existing docs. README claims follow verified implementations.

## Tasks

- ☑ Implement native depth contracts, adapter and hand-oracle tests for multi-level fills, order/cancel delay, cash fees and account-feedback targets.
- ☑ Add strict SDK/profile validation, content-pinned client and opt-in product backend with actual raw-result evidence.
- ☑ Review retained owner inventory metadata and record admission gaps externally. Raw replay deferred because instrument units, canonical identity and cross-stream order remain uncertified.
- ☑ Rewrite paired READMEs for newcomers and align technical/acceptance docs.
- ☐ Validate regular wheels, required native/core/ownership/site gates, publish PR, merge, verify exact live revision and clean only this task.

## Execution evidence

Native depth tests cover multi-level fills, partial-fill targets, cancel races,
positive-delay arrivals between sparse observations, exact-cash rounding,
in-flight cash reservation and equal-clock ordering. SDK tests include real
binary calls, cancel-before-insert and independently corrupted evidence.
A bounded independent financial review reproduced the arrival and rounding
fixes and found no remaining blocker after the cancel-receipt regression fix.

The metadata review read existing owner summaries and semantic records only.
It read no new raw rows, rehashed no archives and changed no shared aliases.
Historical queue position and fifty-million capacity remain separate gates.

Language ruling: use Rust for new native execution and TS/Astro for the website.
Retain Python SDK/product boundaries and existing research/financial owners;
future financial transfers require arithmetic and checkpoint compatibility.

</details>

<details>
<summary>2026-11-18 · Native fill evidence and retirement · 成交证据与旧实现退出</summary>

[2026-11-18-native-fill-evidence.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-11-18-native-fill-evidence.md)

# Native fill evidence and retirement implementation plan

> Execute inline with superpowers:executing-plans. The owner approved archival, per-fill Rust parity and performance measurement on 2026-11-18.

**Goal:** Archive the historical tutorial branch and supply exact native per-fill matching evidence with measured migration priorities.

**Architecture:** Preserve `OrderBook.apply_order` and `replay` legacy tuple contracts. Add `apply_order_with_fills` returning the aggregate plus ordered individual fills from the same Rust matching pass. Python `MatchingEngine` converts these to existing `Trade`/`Fill` values. Python remains the independent oracle. No new account ledger, production switch or optimizer replacement.

**Tech stack:** Existing Rust/PyO3, Python 3.12/3.13; no new dependencies.

## Tasks

- ☑ Verify clean historical worktree, push annotated archive tag at 4820af3, verify remote target, retire only that branch/worktree.
- ☑ Write failing multi-price, FIFO, partial/cancel, sell and randomized parity tests; prove old wheel lacks detailed API.
- ☑ Add shared Rust fill capture, additive detailed API and typed stub. Adapt Python through explicit detailed method, preserve legacy aggregate/replay behavior; test immutable prior results.
- ☑ Add reproducible synthetic benchmarks for Python/Rust per-order matching, batch replay and repeated independent paths. Check equal outputs before timing, record revision/environment/workload and medians externally. Do not generalize synthetic timings to market capacity.
- ☑ Update paired scope docs, archive retirement record and ownership ledger. Preserve historical fixtures and checkpoint identity.
- ☐ Build/install fresh native/Core wheels externally, run installed microstructure and full core tests, type/lint/native/docs gates. Independent final review, exact-head CI, merge, publication verification and cleanup own task.

## Review focus

- Same-price FIFO and multi-level fills retain exact counterparties and execution prices.
- Legacy tuple callers and batch replay retain their outputs.
- No fills for no-trade/nonpositive input; partial remainder and cancellation match Python.
- A detailed result is a snapshot, unaffected by later order mutation.
- Native capability is explicit; missing old-wheel detailed support must not silently lose evidence.

## Validation ledger

RED: three new installed-old-wheel tests failed on absent detailed API/evidence. GREEN: 81 microstructure cases passed with a real native extension. Full installed Core: 1044 passed, seven skipped (native-absent profile cases and engine-dependent cases); the engine-dependent cases are validated separately with the real executable. Installed no-native profile: 51 passed, 30 optional native skips. Mypy: 112 files passed. Native and main Rust fmt/clippy/tests and README depth example passed. Ownership 17 passed. Strict site: 147 HTML, 206 artifact files, legacy anchors preserved. Independent read-only review approved; corrected its one stale docstring finding.

Measurement: 10,000 events, eight sequential independent paths, five repetitions; exact complete Python/native parity before timing and every sample. Initial local medians show a modest public-call gain in matching/replay and no gain in sorting. Keep NumPy/SciPy interfaces and Python orchestration; prioritize profiling allocations/boundaries over broad rewrites. Final committed-source measurement and delivery receipt remain external.

</details>

<details>
<summary>2026-11-18 · Synthetic assurance and native lot planning · 合成数据验证与交易单位</summary>

[2026-11-18-synthetic-assurance.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-11-18-synthetic-assurance.md)

# Synthetic assurance and native lot planning

Execute inline with executing-plans. The user requested every synthetic validation proposed in the conversation, further Rust migration and website polish. Website presentation is a subsequent independent task after this provider merges.

## Design and constraints

Use existing financial owners. Preserve Python planning/impact/session APIs and all historical wire/checkpoint contracts. Introduce an opt-in Rust buy-only finite lot oracle with canonical decimal strings, explicit precision/range/state budgets and deterministic lexicographic ties. This is planning arithmetic, not a new execution ledger. Retain Python Fraction enumeration as the independent migration reference. No new Rust dependency.

A bounded native domain (1–16 assets, at most 100,000 states, decimal scale at most four for inputs, bounded prices/targets/quantities) keeps exact decimal objective/fee products representable. Reject unsupported input; never silently round or fall back. Report request digest, exact spent/objective strings, candidate feasibility/gap and exhaustive scope. Wire execution through the content-pinned SDK.

Synthetic assurance must exercise independent expected economics, not mirror implementation internals. Cover finite optimizer gaps, native order/account invariants, partial-fill/cancel/replan decisions, impact splitting/decay/round trips, path isolation/reproducibility/PIT boundaries and capital/liquidity stress at CNY 20m/50m. Capital experiments are assumed-market stress, not market capacity estimates. Store retained outputs externally.

## Tasks

- ☑ Native oracle: red hand-oracle tests; exact bounded implementation, new `plan-lots` CLI and synthetic fixture; green native tests.
- ☑ SDK boundary: strict request/result evidence, regular installed acceptance and deterministic cross-language Fraction parity across generated small domains.
- ☑ Assurance: deterministic multi-seed account/latency and optimizer cases, independent impact properties, path state/PIT/seed tests and bounded stress report generator with provenance.
- ☑ Documentation: paired scope, reproduction commands, remaining calibration gates, ownership migration ledger and historical method-pages audit.
- ☐ Full required checks, one bounded independent whole-branch review, exact-target CI, merge, task cleanup.

## Review focus

- Decimal products, accumulated objective and tie selection remain exact at supported boundaries.
- Search budgets reject before expensive enumeration; invalid candidate cannot produce a gap.
- Pending orders reserve cash/shares and fill observations remain causal under repeated equal clocks.
- Synthetic stress claims remain separated from calibrated liquidity/impact/capacity.
- Historical Python owners/fixtures retain their source provenance and unchanged numerical contracts.

Review ruling: independently prove native optimality and lexicographic ties in the SDK using scale-eight integer enumeration. The bounded extra verification cost is explicit; direct Rust callers execute only native planning. Suboptimal and nonlexicographic forged results were observed failing before the fix and rejected afterward.

</details>

<details>
<summary>2026-11-18 · Workspace layout migration · 工作区迁移</summary>

[2026-11-18-workspace-layout.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-11-18-workspace-layout.md)

# Workspace layout migration

Execute inline. The user explicitly approved apps/packages/tests/scripts with each package owning src, and requested algorithm assurance, Rust migration and website polish. Algorithm provider PR39 must merge before source moves; visual polish is the next separately deliverable task.

## Approved layout

- apps/docs: current web Astro project.
- packages/engine: current Rust src, tests, examples/profile_sessions.rs and package Cargo.toml. Root Cargo.toml becomes a virtual workspace with this default member. Preserve root Cargo.lock. Exclude the separately built PyO3 crate.
- packages/core: current core; packages/python-sdk: current python; packages/microstructure-native: current core-native.
- tests/fixtures: current shared fixtures. Package-only golden fixtures stay with their package.
- tests/acceptance: current verify_installed_*.py and verify_period_leg_parity.py.
- scripts/build, scripts/verify, scripts/release: current project_tools by responsibility, including associated helper tests. Shared workspace path resolution lives under scripts.
- docs and required README/license/manifests stay at the root. Production/data roots and service pins remain unchanged.
- examples/product and examples/diagnostics belong to packages/core/examples. Rust profiling example belongs to packages/engine/examples.

## Historical evidence constraint

Do not rewrite historical source revisions, checkpoints, owner locks or published financial fixture values. Seven pinned method exporters (export_method_fixtures and six HELPERS) must retain exact bytes at their new physical paths. A checked legacy->current source-path mapping resolves their historical logical paths when validating source hashes. Reproduction of that historical exporter stages its unchanged files and fixture inputs in a task-specific external legacy layout, then runs the registered exact owners. This preserves exact fixture bytes and source proof; no new source tree financial imports are permitted. Other active CLI/documentation paths migrate normally. Add explicit migration tests for current paths, provenance resolution, malicious traversal, and unchanged pinned financial code/fixtures.

## Tasks

- ☑ Fast-forward task branch after PR39 merge. Snapshot source hashes of financial modules, pinned exporters and public fixtures.
- ☑ Add failing layout/path/staging tests, then move packages/apps/tests/tools. Preserve financial source bytes and adjust only repository/build/tooling references.
- ☑ Update Cargo workspace, UV path lock, Python tests/fixtures, native manifests, release packaging, CI and paired current docs.
- ☐ Run native, installed wheels/extras, ownership, tool/unit/source-projection, complete site/browser and release package tests. One bounded independent review.
- ☐ Validate current target, PR/merge, cleanup own task. Continue website polish and final exact live verification.

## Rulings

Pinned exporters remain immutable reproduction sources. Their new maintenance wrapper stages old logical paths externally; it never changes installed owner arithmetic or re-labels old evidence as a new experiment.

Review fixes: positional microstructure wheel paths and benchmark fixture roots were corrected. A real benchmark smoke and the existing installed-native CI checks cover these entrypoints. Checkpoint comparison preserves the complete numerical environment because dependency-file hashes can differ between otherwise same-version virtual environments.

</details>
