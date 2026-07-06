# ORVE Execution Runbook — read this BEFORE any spec

> **Executor:** AI coding agent (Sonnet or similar). This file governs HOW the three specs are executed. The specs say *what*; this says *in what order, on what branches, with what proof*. If this file and a spec conflict, this file wins.

The three specs, in mandatory order:

| # | Spec | Scope in this batch |
|---|------|--------------------|
| 1 | `QA_REPORT.md` findings (protocol: `MASTER_TEST_PROTOCOL.md`) | Fix the bug list per §2 below |
| 2 | `TAB_CONSOLIDATION_SPEC.md` | Full spec |
| 3 | `DATA_INDEPENDENCE_SPEC.md` | **Phase 1 ONLY** (choke point). Phases 2–4 are a later batch — do NOT start them. |

Do not begin a spec until the previous one's exit gate (§5) passes.

---

## 1. Branch & commit discipline

- One branch per spec, cut from the latest main: `fix/qa-batch-1`, `feat/nav-consolidation`, `refactor/data-store`.
- Merge (or PR) each branch before starting the next — spec 2 builds on spec 1's fixes, spec 3 on both.
- Small commits, one logical change each. Every commit must leave `pytest` (backend) and `npm run lint` (frontend) no worse than the previous commit.
- Never force-push, never rebase published history, never commit directly to main.

## 2. Spec 1 scope — exactly which QA findings to fix (numbering per QA_REPORT.md dated 2026-07-05, 34 findings)

**Tier A — engine correctness (do first):**
- **BUG-025** valuation 500 when WACC−TGR spread ≤ 0.025: clamp the bull/bear scenario perturbation so scenario TGR < scenario WACC always, AND make `run_dcf` failures inside `run_dcf_scenarios` degrade to an N/A `MethodResult` instead of raising. Also: `GET /api/valuation/{ticker}` must never 500 on saved assumptions — sanitize/guard on read too. Add regression tests for spreads 0.02/0.025/0.03 and for the save-then-load path.
- **BUG-031** Terminal Growth slider no-op: unify the key to `terminal_growth_rate` end-to-end (fix the frontend slider key; accept BOTH keys backend-side for saved-assumption backward compat). Add a test asserting the DCF value CHANGES when terminal growth changes.
- **BUG-029** frontend fabricates fair value when backend returns `blended_base: null`: Snapshot (and any other consumer) must render "Valuation not meaningful for this company" instead of derived ₹1 / negative-range / −953% figures. Never display a negative fair-value bound.
- **BUG-002** MoS label per Decision D2 below.
- **BUG-003** all 7 pytest failures (Sub-bug C per Decision D3 below).

**Tier B — navigation integrity (minimal surgical fixes; the full rewrite happens in Spec 2):**
- **BUG-015/016** add `"Discover"`, `"TrackRecord"`, `"Journal"` to the exclusion list on the generic PageTransition block in `TerminalView.jsx` (~line 703) so the duplicate-key collision disappears.
- **BUG-024** cache-hit deadlock: on the synchronous cache-hit path in `loadTicker()`, do not mount the `key="loading"` child at all (e.g. initialize `loading` false when cache is hit, or defer `setLoading(false)` a frame). Acceptance: hard-reload with cached ticker renders content; rapid tab clicks during animation do not wedge navigation.
- Keep these fixes MINIMAL — Spec 2 restructures this whole block; don't refactor it here.

**Tier C — hygiene:**
- **BUG-004** bare-ticker `.NS` resolution fallback (search + analyze).
- **BUG-014** map backend method/status enums (`PRIMARY_NA`, `peer_pe`, `sotp`) to display labels in one shared helper; fixes "CROSS-CHECK PRIMARY_NA", "Peer Pe", "Sotp".
- **BUG-018** Story error: show a friendly "narrative generation unavailable" message; log the raw provider error to console only.
- **BUG-022** replace the dev shell-command error copy with user-appropriate wording.
- **BUG-013** stop leaking `interactive`/`tiltAmount` props to the DOM in `TiltCard`.
- **BUG-007** `datetime.utcnow` → `datetime.now(timezone.utc)`; **BUG-008/BUG-010** useCallback deps; **BUG-011** unused imports (verify BUG-001's `Brain` state while there — report says fixed in running code but lint still flags source); **BUG-027** run `npm install` / add missing `@playwright/test` install step so `npm test` works, then actually run the e2e suite once and record the result.
- Update user-facing error copy that says "Yahoo Finance" to source-neutral wording.

**Do NOT fix in this batch:**
- **BUG-030** (missing `user_id` on portfolio/alerts/journal tables) — REAL and serious, but it's a schema migration touching auth design; it gets its own spec (see §7 Batch 4) and MUST land before any multi-user launch. Do not attempt it as a drive-by.
- **BUG-020/BUG-021** (dock overflow, touch targets) — Spec 2's 19→9 consolidation changes the dock anyway; fix responsiveness there, not twice.
- BUG-005 (Supabase key → owner RLS check first), BUG-006 (env-var deploy pass later), BUG-009 (=D3), BUG-012, BUG-023/BUG-032 (a11y pass belongs in the batch-4 UI round), BUG-017 (loading skeletons — Spec 2 territory), BUG-019 (portfolio null-cost — needs a design decision on quote fallback), BUG-026 (position-sizing duplication — needs an owner decision on which algorithm is authoritative), BUG-028 (simulation/ stays untouched per §4), BUG-033/BUG-034 (latent/minor).

## 3. Owner decisions (filled in — do not re-litigate, implement as stated)

**D1 — Front door (Snapshot vs Intelligence).**
`DECISION: ___________________________`
- If left blank: execute TAB_CONSOLIDATION_SPEC.md exactly as written (both tabs kept, Snapshot first in NAV). Do not merge or remove either tab on your own judgment.
- If filled "Intelligence is the front door": additionally move Intelligence to position 1 in NAV, Snapshot to position 2. Do NOT merge their contents in this batch even if this is filled — that's a separate future spec.

**D2 — Margin of Safety label (QA BUG-002).**
`DECISION: ___________________________`
- If left blank, apply the recommended default: KEEP the existing `(fair−price)/fair` math unchanged; RENAME the metric everywhere it's user-visible from "Margin of Safety" to **"Discount to Fair Value"**; ADD the conventional upside figure `(fair−price)/price` displayed alongside, labeled **"Upside to Fair Value"**; add a tooltip on each stating its formula. Backend response keys stay unchanged (renaming JSON keys is out of scope); only labels/UI and any doc strings change.

**D3 — IT-services archetype (QA BUG-003 Sub-bug C / BUG-009).**
`DECISION: ___________________________`
- If left blank, apply the recommended default: the CODE is correct (IT services → FRANCHISE / peer-P/E primary); update `test_router.py::test_single_business_it_routes_to_dcf` to assert FRANCHISE and rename it accordingly, with a comment noting the product rationale (mature, comparable-rich sector priced on P/E).

## 4. Scope fence — applies to ALL specs

- Do not upgrade, add, or remove any dependency unless a spec explicitly says to.
- Do not refactor code you merely pass through. No drive-by cleanups outside the spec's file list (BUG-011's named unused imports are the one sanctioned cleanup).
- Do not touch `oracle/simulation/` at all.
- Do not modify the design system, auth code, or deployment configs.
- Do not create documentation files beyond those the specs mandate. Notes go in the spec's own `## Notes` section.
- Do not "improve" prompts, LLM code, or narrative generation.
- If a spec instruction is ambiguous or contradicts observed code, STOP that task, record the question under `## Questions` in the relevant spec file, and move to the next independent task. Never guess on ambiguity; never invent requirements.

## 5. Exit gates — proof required before moving on

**Gate after Spec 1:**
1. `cd oracle/backend && python -m pytest tests/ -q` → **197/197 pass** (0 failures).
2. `cd oracle/frontend && npm run lint` → 0 errors; warnings ≤ 10 (from 30; the sanctioned cleanups should get most).
3. `curl "localhost:8000/api/search?q=TATAMOTORS"` returns the `.NS` result; `GET /api/analyze?ticker=TATAMOTORS` succeeds.
3a. `POST /api/valuation` with WACC 0.11 / terminal growth 0.09 returns 200 with a non-crashing DCF result (BUG-025); changing terminal growth 0.02→0.07 changes the DCF value (BUG-031); `?ticker=IDEA.NS` Snapshot shows a "not meaningful" state, no negative fair value (BUG-029).
3b. In a browser: hard-reload with a cached ticker renders content (BUG-024); Discover, Journal, Track Record tabs render and navigating away from them still works (BUG-015/016).
4. **Re-baseline:** re-run the QA regression snapshots (per MASTER_TEST_PROTOCOL.md §8) using `INFY.NS` and `TATAMOTORS.NS` — NOT bare `INFY`, whose old baseline in QA_REPORT.md is the US ADR in USD and is hereby retired. Append the new snapshots to QA_REPORT.md under "## Regression Baseline v2 (post-fix, canonical)". These v2 numbers are the reference for all later gates. Note: valuation figures may legitimately differ from v1 if D2/D3 changed labels or routing — flag any change in a NUMBER (not a label) that D2/D3 doesn't explain.

**Gate after Spec 2:**
1. All acceptance checkboxes in TAB_CONSOLIDATION_SPEC.md §5 verified, in a real browser, with evidence noted (what was clicked, what happened) appended to that spec's `## Notes`.
2. Pytest still 197/197; lint no worse than Gate 1.
3. Valuation numbers for `INFY.NS` unchanged vs Baseline v2 (navigation must not change math).

**Gate after Spec 3 (Phase 1 only):**
1. `grep -rln "import yfinance\|yf\.Ticker" oracle/backend/app/ | grep -v fetch.py` → empty.
2. Pytest 197/197. API responses for the baseline tickers byte-comparable to Baseline v2 (this phase is a pure refactor — ANY numeric change is a bug in the refactor).
3. `market_data.db` created with the §Task 1.2 schema; write-through cache demonstrably populates it (fetch a ticker twice, show the second serve hits the DB via log line).

## 6. Final deliverable

When all three gates pass, write a short `BATCH_1_SUMMARY.md`: what merged, gate evidence, open `## Questions` collected from the specs, and anything deferred. That file + the updated QA_REPORT.md baselines is the handoff back to the owner.

## 7. Roadmap — what comes after this batch (for the owner and the next agent)

End `BATCH_1_SUMMARY.md` with this handoff text so the next session knows where it is:

- **Batch 2:** `DATA_INDEPENDENCE_SPEC.md` Phases 2–4 (bhavcopy ingestion + backfill, corporate actions, XBRL fundamentals, kill yfinance/screener). Recommend a stronger model (Opus-class) — messy real-world parsing, judgment-heavy. Exit: the spec's Phase 2/3 acceptance checks.
- **Batch 3:** `BACKTEST_SPEC.md` — HARD-GATED on Batch 2 being complete. Strongest available model. Do not let any agent start it early; a backtest without point-in-time data is invalid by construction.
- **Batch 4 (owner decisions pending, no spec yet):** front-door merge (Snapshot ↔ Intelligence, decision D1), visible provenance chips (surfacing `contract.py` source/verification in the UI), default VEDA starter universe, concall promise-tracking as first flagship paid feature.
- **Standing rule for every batch:** re-run `MASTER_TEST_PROTOCOL.md` regression baselines (v2, `.NS` tickers) at the end and append results to `QA_REPORT.md`.
