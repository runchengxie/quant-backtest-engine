# Site and mechanism diagrams · Implementation history

[简体中文](#历史计划)

Trace the site design through diagrams and motion studies.

These are historical proposals. Task marks record the plan at the time. Check the current code and test results before relying on a step. Each filename links to the original revision.

## 历史计划

[English](#site-and-mechanism-diagrams--implementation-history)

站点与机制图解。下方按日期收录当时的设想，勾选状态只反映原计划。展开后可通过文件名查看当时的完整版本。实际行为请以当前代码和测试为准。

<details>
<summary>2026-11-17 · Astro-only documentation and method learning plan · 文档站与方法学习</summary>

[2026-11-17-astro-full.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-11-17-astro-full.md)

# Astro-only documentation and method learning plan

**User decision:** Fully migrate to Astro; retain legacy links and English/Chinese. Reuse existing eight scenes,21 presets, replay state and public synthetic fixtures. This is a renderer/content change, not a financial-backend migration.

**Goal:** One Astro-owned published site for reference docs and richer interactive explanations of how prediction, planning, execution, partial fills, opportunity costs, impact and replanning connect.

**Architecture:** Preserve canonical docs Markdown, locale catalogs, exact owner-generated data and existing state reducer. Add direct reference rendering and same-source receipts; remove MkDocs from active build/deploy. Preserve all historical routes and fragment IDs with meaningful aliases, search,404, asset/download links, locale persistence, reduced-motion and no-JS tables. Public examples remain synthetic. No private market data or claims to know an unpublished proprietary algorithm.

## Independent file ownership

- Renderer worker: Astro reference renderer/preparation and routes, build configuration/workflow, assembly/identity/check tooling and direct tests. Do not alter existing replay components, their catalogs, styles, or financial fixtures.
- Teaching worker: scene-specific visuals and narrative flow; owns replay enhancement components, explanatory content, their own locale catalogs and component styles/tests. Do not alter shared SiteLayout, reference compiler/build tools/workflow or existing bound numerical fixtures.
- Parent: synthesis/docs, any additional bound synthetic opportunity-cost/joint-planning evidence, final cross-component integration and verification. Coordinate shared files explicitly.

## Acceptance tasks

- ☑ Direct reference Markdown rendering without running MkDocs; port used tables, details/admonitions, IDs, fences, links and legacy replay placeholders.
- ☑ Preserve legacy routes/anchors, assets/search, English default and reciprocal Chinese routes; one complete artifact with byte/source receipts.
- ☑ Improve shared event-linked visuals for book depth, impact and finite feasible grids; connect forecast→portfolio→orders→fills→account→replan, making unknown/missing evidence visible.
- ☑ Explain opportunity cost without charging missed gains twice; deterministic scenarios are not probabilities; permanent impact parameters are assumed; nonconvex finite search is not a global HJB certificate.
- ☑ Verify ownership, locked Astro/type/unit/browser tests, method/export fixtures, link/anchor/locale/no-JS/reduced-motion behavior; run required Rust and CLI checks.
- ☐ Independently review, deliver via user-owned PR, confirm live deployment, archive verified output/source and clean only this task.

## External references

Official Astro content collections support direct Markdown rendering. Starlight demonstrates standard documentation navigation and custom pages. Distill's momentum article and Seeing Theory inform explanation patterns only; do not copy their code/design assets without an explicit compatible license review. Existing financial owner provenance and licenses remain authoritative.

## Implementation verification

The completed local build has 139 Astro HTML routes. Exact legacy route/fragment admission and source identity passed. Ownership/reference/assembly/opportunity tests passed (59), frontend units passed (8), existing method checks passed (12, one optional installed-owner check skipped), legacy replay/DOM checks passed (5/4), and the required Rust formatting, clippy, tests and synthetic roundtrip CLI passed. Local frontend audit found no vulnerabilities. The local Node patch is 26.13.1; CI retains the pinned 26.13.0. Desktop/mobile acceptance includes both languages, no-JavaScript tables, reduced motion, synthetic opportunities, SVG hydration and system theme toggling. Final source acceptance and publication are recorded by the task PR and its exact CI/deployment revisions.

</details>

<details>
<summary>2026-11-18 · Editorial typography and recorded path geometry · 排版与轨迹图</summary>

[2026-11-18-editorial-polish.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-11-18-editorial-polish.md)

# Editorial typography and recorded path geometry

Execute inline after workspace-layout PR40 merges. User approved continued synthetic assurance/Rust migration, complete package layout and standards-like visual polish. The earlier PR39 delivers native exact lot planning and synthetic assurance; PR40 delivers layout. This task changes presentation only.

## Design

Retain Astro/TS, six primary mechanism entries, all eight legacy diagrams, historical financial fixtures, source pointers and replay lifecycle. Use the local quant-workspace-standards site as the visual reference (paper/ink/warm accent, restrained typography, thin rules). No fonts, artwork or runtime dependencies are downloaded. Consolidate duplicate root/theme declarations into one token foundation, improve chapter/diagram type hierarchy and consistent chart/transport spacing, and give reference tables quiet row rules.

For paths, project the stored whole-share holdings into a shared vertical scale. Select each recorded event with the existing controls and point buttons. A faint full-record line gives context; the emphasized prefix corresponds to the aligned observation. Plot only when all paths share quantity units, explicit clock/stage correspondence and bounded exact integer quantities. Missing/unsafe/incomparable values fall back to the existing record diagram without invented points. Currency/cash/holdings labels remain source values, never interpolated. Explicitly label the common share scale and full-record scope in EN/ZH catalogs. Scenario occurrence probabilities remain unassigned.

## Tasks

- ☑ Fast-forward the task branch after PR40. Inspect before screenshots and current layout instructions.
- ☑ Add failing shared-axis/unsafe/missing/currency/clock unit tests, implement a pure geometry helper and source-bound SVG trajectories with existing selection semantics.
- ☑ Consolidate theme roots and refine typography, plot/control spacing and reference tables. Preserve narrow/mobile sticky transport, reduced motion, manual/offscreen pause, keyboard and no-JS records.
- ☑ Validate TS/unit/all browser gates, EN/ZH source/link integrity and desktop/mobile/dark screenshots. Required native/ownership gates; no repeated full Core test unless financial source changes.
- ☐ One bounded independent review, exact-target PR checks, merge/deploy, verify every public byte against the exact merge revision and cleanup own task.

## Validation and review

Astro check: 69 files, zero diagnostics. Unit runner: 17 test files passed. Browser: 138 desktop/mobile EN/ZH checks passed. Inspected light, dark and mobile screenshots in the external task data directory. Independent read-only review approved geometry, fallback, accessibility and CSS with no blockers. Financial source and fixture files remain unchanged. Rust formatting, clippy, locked tests, roundtrip/depth CLI examples and 17 ownership tests passed. Strict site validation and all 21 learning traces passed.

</details>

<details>
<summary>2026-11-18 · Mechanism diagrams and navigation · 机制图解与导航</summary>

[2026-11-18-mechanism-diagrams.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-11-18-mechanism-diagrams.md)

# Mechanism diagrams and navigation implementation plan

> For agentic workers: use superpowers:executing-plans, inline execution.

**Goal:** Rework all eight source-bound illustrations into clear mechanism diagrams with the restrained language of quant-workspace-standards, and remove the obsolete eight-question navigation label.

**Architecture:** Retain React/SVG and the exact owner-produced fixtures. Share record formatting and visual primitives, use a dedicated aligned-path component, and add an atomic cross-path event selection action. Financial state is displayed from records only. All explanatory text lives in paired locale catalogs.

**Spec:** The user requested standards-like diagrams, open-source references, clearer complete path comparisons and equivalent attention to every other illustration. Visual references are quant-workspace-standards e63f5d7, Observable Plot's axes/small multiples and Motion Canvas's step sequencing. These references do not add runtime dependencies.

## Design

- Use a neutral document surface, thin aligned rules, a warm active accent and direct labels. Use outlines/dashes as well as color.
- Keep controls and plot bounds stable as records change. Show one source-bound causal explanation per step, with exact previous/current values where useful.
- Account: a connected execution rail and recorded account changes.
- Book: order blocks, explicit unfilled/reported states and an event rail with recorded clocks.
- Costs: gross amount with included-impact annotation and separate cash fees; never add impact twice.
- Impact: two directly labeled observed series, event-order axis and actual clock labels; no invented continuous trajectory.
- Lots: labeled A/B candidate lattice, feasibility, selected finite candidate and accessible cell details.
- Paths: aligned event rail across four independent scenario rows; show each mapped account at the selected point. Missing mappings/clock mismatches remain unavailable. Scenario/event selection is atomic and pauses playback. These supplied cases have no probability weights.
- Selection: signed scores against a common zero, separate current inspection and selected result.
- Risk: paired forecast/observed marks with common units, visible unknowns, and record cards for account presets.
- Replace the eight-question count and sequence breadcrumb with mechanism overview and semantic demonstration categories. Keep all eight URLs and previous/next example links.

## Constraints

- Preserve trace files, financial arithmetic, source pointers and all existing URLs/anchors.
- Preserve continuous loops, manual transport, reduced motion, offscreen pause and complete no-JavaScript tables.
- English default, paired Chinese catalogs, natural prose and Chinese punctuation.
- Never infer probability, learned market response, calibrated queue position or unsupported optimization guarantees.
- Outputs/caches remain in a task-specific external data directory; no production state changes.

## Tasks

- ☑ Add tests for comparison alignment, missing evidence, cross-preset selection and precise clock handling.
- ☑ Implement shared source-record formatting and atomic path event selection.
- ☑ Rebuild all eight illustrations with stable geometry, direct labels and accessible controls.
- ☑ Update semantic navigation in both locales and test absence of stale count labels.
- ☑ Inspect all diagrams at desktop/mobile sizes and in both themes; review prose and source limitations.
- ☑ Audit all 53 published Chinese reference pages and website catalogs for reversal framing; rewrite 41 reference pages with scope stated directly. Preserve code blocks, formulas, headings and financial limitations.
- ☐ Run targeted frontend and complete browser validation, strict site assembly, required repository checks; merge and verify publication.

</details>

<details>
<summary>2026-11-18 · Plain language and event-linked motion · 事件联动动画与文字说明</summary>

[2026-11-18-plain-motion.md](https://github.com/runchengxie/quant-backtest-engine/blob/58652563ff61e4735a3efac395464b192adada84/docs/superpowers/plans/2026-11-18-plain-motion.md)

# Plain language and event-linked motion

**Goal** Make the existing eight synthetic lessons easier to follow through short event explanations, restrained motion and direct Chinese prose.

**Architecture** Keep all owner-generated trace bytes, replay event IDs and accounting unchanged. Add presentation-only transitions and event-linked captions. Existing controls own timing and selection. English remains the default, with aligned Chinese text in locale catalogs. Use human-writing for the Chinese tutorial copy and keep assumptions visible.

**Design decision** Build on the current warm-paper layout. One main illustration stays visible in each lesson. A short current-step caption names the observed action, followed by exact recorded values. Motion illustrates transitions between records. The user selected continuous automatic looping. It starts when the chart first enters view after hydration. Manual actions and hidden/offscreen transitions pause it until explicit Play. Reduced motion remains manual. Short transitions connect exact recorded states. Keep complete tables and provenance available.

- ☑ Rewrite EN/ZH lesson copy and presentation catalogs. Chinese prose uses direct statements and Chinese punctuation, with no rhetorical reversal, colons, em dashes, quotation marks or semicolons.
- ☑ Add a coherent event-linked motion layer for all eight scenes. Keep simple visuals for fills and account changes, and use clear highlighting for finite portfolio choices and separate scenario accounts.
- ☑ Verify exact replay state, unknown values, keyboard use, pause/reset, reduced motion and no-JS tables. Inspect actual desktop/mobile screenshots and motion in a browser.
- ☐ Run affected security, ownership, site and required repository checks. Independently review, deliver through an owned PR, deploy, verify live source/hashes/interactions and retire only this task worktree.

**File ownership** The writing worker owns learn Markdown, editorial locale JSON and teaching-catalog wording. The parent owns components, CSS, replay controls, new motion catalogs, integration and tests. Coordinate shared catalog keys before editing. All Git writes belong to the parent.

**Visual references** Study the diagram/control coupling in Red Blob Games A* explanations, the restrained labels and pause controls in Bartosz Ciechanowski Mechanical Watch, and Distill article reading width. Borrow explanatory patterns, no source artwork or code. Match the owner standards project previous/play/next/restart controls. Chinese typography uses an explicit CJK sans stack with comfortable line height and tabular figures.

</details>
