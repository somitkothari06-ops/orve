# ORVE MASTER TEST PROTOCOL

> **Who runs this:** An AI agent (e.g. Claude Sonnet) with shell + browser-preview access.
> **Mission:** Find every bug, broken flow, math error, and UX failure in ORVE — backend, frontend, and everything between.
> **Prime directive: DO NOT MODIFY ANY SOURCE CODE.** You are an auditor, not a fixer. Your only deliverable is the bug report described in §9. You may create files ONLY inside a scratch directory (`/tmp` or the session scratchpad) and the final `QA_REPORT.md`.

---

## 0. Ground Rules

1. **Read-only on the repo.** Never `Edit`/`Write` inside `oracle/`. If a test needs a config tweak, note it as a finding instead.
2. **Evidence for every claim.** Each bug must include: file:line (if code-level), reproduction steps, expected vs. actual, and severity.
3. **Don't trust labels — verify math.** If a card says "Margin of Safety 23%", recompute it from the API payload and check.
4. **Test like a hostile user AND like a first-time user.** Both mindsets, every screen.
5. **Log as you go.** Append findings to `QA_REPORT.md` immediately; don't batch at the end (you may run out of context).
6. Work through phases in order (1→8), but if the environment blocks a phase (e.g. no network for yfinance), record the blockage and move on — never stall.

---

## 1. Environment Setup (Phase 1)

```bash
# Backend
cd oracle/backend
uv run uvicorn app.main:app --port 8000 &   # or: pip install -r requirements.txt && uvicorn app.main:app --port 8000
curl -s localhost:8000/health                # must return healthy JSON

# Frontend
cd oracle/frontend
npm install
npm run dev &                                # serves on :5173, proxies /api → :8000
```

Checks:
- [ ] `/health` returns 200 with a sane body.
- [ ] Frontend loads at `http://localhost:5173/app` with no console errors on boot.
- [ ] Note any startup warnings/deprecations from either server — those are findings too.
- [ ] `npm run lint` (oxlint) — record every warning/error as a code-quality finding.
- [ ] `cd oracle/backend && uv run pytest tests/ -x -q` — the existing suite (24 test files) must pass. Every failure is a P1 finding. Then rerun without `-x` to get the full failure list.

**Test tickers to use throughout** (Indian small/mid caps the app targets): `TATAMOTORS`, `RELIANCE`, `INFY`, plus one obscure small-cap and one garbage ticker (`ZZZFAKE`) for failure paths. If live yfinance data is unavailable, use whatever fixtures exist in `oracle/backend/tests/fixtures/` and note the limitation.

---

## 2. Backend API Contract Audit (Phase 2)

The API surface lives in `oracle/backend/app/api/routes.py` (~80 ORACLE endpoints) and `routes_veda.py` (VEDA, mounted at root; ORACLE router at `/api`). **First, enumerate every route** with:

```bash
grep -n '@router\.\(get\|post\|put\|delete\)' oracle/backend/app/api/routes.py oracle/backend/app/api/routes_veda.py
```

For **every single endpoint**, run this 5-probe matrix and record anything unexpected:

| Probe | What to send | Pass criteria |
|---|---|---|
| Happy path | Valid ticker/payload | 200, schema-consistent JSON, no `NaN`/`Infinity`/`null` where a number is promised |
| Garbage input | `ZZZFAKE`, empty strings, wrong types | 4xx with a helpful message — NOT a 500, NOT a 200 with broken data |
| Boundary values | 0, negative numbers, huge numbers (WACC=0, growth=-1, qty=1e12), empty arrays | Graceful handling, no crash, no absurd output silently accepted |
| Injection/encoding | `'; DROP TABLE--`, `<script>`, unicode, `%00`, path traversal in path params (`../../etc/passwd`) | Sanitized, 4xx or safe echo |
| Idempotency/state | POST twice, DELETE nonexistent id, GET after DELETE | Consistent state, correct status codes, no duplicate rows |

Specific high-value targets:
- `POST /api/valuation` — fuzz the assumptions body: WACC ≤ terminal growth (DCF math explodes — division by ~zero in Gordon growth), negative margins, zero shares outstanding.
- `POST /api/analyze` + `GET /api/analyze` — race: call analyze twice concurrently for the same ticker.
- `/veda`-side `POST /analyze` + `GET /analyze/status/{run_id}` — poll a fake `run_id`; poll a real one to completion; kill mid-run and check status doesn't hang forever.
- All `DELETE .../{id}` routes — nonexistent id, id of another entity type, negative id.
- `POST /quotes` (bulk) — empty list, 500-ticker list, duplicated tickers.
- `GET /api/search?q=` — empty query, 1-char, emoji, SQL chars.
- `safe_json.py` — verify NaN/Inf actually get scrubbed: find a ticker/state that produces them and confirm the wire format.
- CORS + `/{full_path:path}` catch-all in `main.py` — does the SPA catch-all shadow any API route? Request `/api/nonexistent` and a random path; check what comes back.
- Alerts/journal/watchlist/portfolio persistence — restart the backend mid-audit and confirm SQLite state survives.

**Cross-check the frontend's API client** (`oracle/frontend/src/api.js`) against actual routes: any endpoint the frontend calls that doesn't exist (or vice versa) is a bug. Grep every `api.get(`/`api.post(` in `src/` and diff against the route list.

---

## 3. Financial Logic Verification (Phase 3) — the most important phase

This is a valuation engine; wrong math is worse than a crash. For one well-known ticker, pull the full analyze payload and **independently recompute**:

1. **DCF** (`app/valuation/`): project FCFs from the stated revenue growth/margin assumptions, discount at WACC, terminal value via Gordon growth, divide by share count. Your number should match the API's within rounding. Check: is net debt subtracted? Is the terminal value discounted? (Classic bug: TV discounted one period off.)
2. **Blend**: `blended = w_dcf × dcf + w_mult × multiples`. Verify weights sum to 1, verify changing weights via `/api/settings/{ticker}` actually changes the blend, verify the Workbench slider values round-trip through `POST /api/valuation/{ticker}/assumptions`.
3. **Margin of safety**: `(fair − price) / price` or `/fair`? Check which the UI claims vs. what's computed — sign conventions on overvalued stocks are a classic bug.
4. **Technicals** (`app/technicals/`): recompute RSI(14), EMA(20/50), MACD(12,26,9), Bollinger(20,2σ) from the raw price series in the payload using pandas in a scratch script. Compare to the API's values. Off-by-one in warm-up windows is the classic failure.
5. **VEDA ranking/score**: for 3 universe stocks, recompute the composite score from its stated pillar components/weights. Verify rank ordering matches score ordering. Verify quality-gate pass/fail matches the gate thresholds in `app/veda/quality_gate.py`.
6. **Position sizing** (`position_sizing.py` — note there are TWO endpoints: `/position-size` on VEDA and `/api/position-sizing` on ORACLE — do they agree?): verify Kelly/fixed-fraction math, and that a 0-volatility or 0-price input doesn't return an infinite position.
7. **Volatility cone / calibration**: sanity-check percentile ordering (p10 < p50 < p90 always).
8. **Currency/units**: market cap in Cr vs. raw, ₹ formatting in `format.js` — feed a payload through and check for the lakh/crore vs. million/billion mixups.
9. **Sensitivity tornado**: perturb one assumption via the API by the stated ± delta and confirm the output moves by the bar's claimed amount.

Write your recompute scripts in the scratchpad, never in the repo.

---

## 4. Frontend Functional E2E (Phase 4)

Use the Playwright config already present (`oracle/frontend/playwright.config.js`, existing spec in `e2e/app.spec.js` — run it first: `npm test`). Then drive the app manually via browser tooling. **Visit every one of the 19 tabs** (from `TerminalView.jsx` NAV): Snapshot, Intelligence, Range, Fundamentals, Trends, Story, Workbench, Blend, VEDA, Macro, Peers, Earnings, Options, Alerts, Discover, TrackRecord, Journal, Watchlist, Portfolio.

For **every tab**, run this checklist:
- [ ] Loads with data for a valid ticker — no blank panels, no `undefined`, `NaN`, `null`, `[object Object]`, or `₹NaN` rendered anywhere (grep the DOM text for these literally).
- [ ] Loads gracefully with NO ticker selected (fresh session, deep-link `?tab=X` with no `?ticker=`).
- [ ] Loads gracefully for a ticker with sparse data (the obscure small-cap).
- [ ] Every button/toggle/slider on the tab does something and doesn't throw (watch console after each interaction).
- [ ] Console: zero errors, zero React key warnings, zero failed network requests during normal use.
- [ ] Rapid tab-switching (click through all 19 fast) — no crash, no stale data from the previous ticker bleeding in.
- [ ] Change ticker while a tab is mid-load — old request's data must not overwrite the new ticker's (race condition check).

Tab-specific deep checks:
- **Search bar**: type fast, arrow keys + Enter, Escape, click-outside, search for garbage, search while previous search pending.
- **Workbench**: drag every slider to min and max; verify cards update; verify Log Decision sticky button works and persists; reload page — do saved assumptions come back?
- **Blend**: set weights to 0/100 and 100/0; verify they persist per-ticker via settings API.
- **Story/Narrative**: click generate twice fast; check loading skeleton; check markdown renders (no raw `**`); if LLM key is missing, is the error state humane?
- **VEDA**: add a stock to universe, run analyze, poll to completion, check ranking table, export CSV and open it (columns aligned? numbers formatted?), delete from universe. Add a duplicate. Add garbage.
- **Alerts**: create an alert, trigger condition edge (price exactly at threshold), mark seen, delete.
- **Journal**: create entry, review it, delete, check assumption-outcomes view with zero entries.
- **Portfolio/Watchlist**: add, delete, add duplicate, verify totals recompute.
- **URL state**: deep-link `?ticker=INFY&tab=Workbench` cold — does it restore fully? Browser back/forward through tabs.
- **Landing + auth** (`/`, `/signin`): load without Supabase creds configured — does it crash? Does `/app` work unauthenticated (is that intended)? Note the hardcoded Render backend URL + 4-min health ping in `App.jsx` — verify it doesn't spam errors offline.

---

## 5. UI/UX Heuristic Audit (Phase 5)

Evaluate every screen against **Nielsen's 10 heuristics**, and record each violation with a screenshot reference and severity:

1. **Visibility of system status** — every async action (analyze, narrative, quote refresh) must show a loading state within 100ms and a completion/failure signal. Find any silent spinner-forever states (kill the backend mid-load to force them).
2. **Match with the real world** — finance terms used correctly? WACC/terminal growth explained or tooltipped? ₹ crore conventions consistent?
3. **User control & freedom** — can every action be undone/escaped? Can you cancel a running analyze? Close every modal with Esc?
4. **Consistency** — same metric formatted the same everywhere (P/E on Snapshot vs Fundamentals vs VEDA table); button styles, empty-state copy, date formats consistent across tabs.
5. **Error prevention** — can you submit a journal entry with no text? A position with negative quantity? Sliders that allow economically impossible combos (terminal growth > WACC) — does the UI warn?
6. **Recognition over recall** — after switching tabs, is context (ticker, price) always visible? Do sliders show current AND default values?
7. **Flexibility** — keyboard navigation through the whole app (Tab order sane? Search focusable via shortcut?).
8. **Aesthetic & minimalist** — overlapping elements, truncated text at long company names ("Hindustan Aeronautics Limited"), z-index fights between the dock/modals/tooltips.
9. **Error recognition & recovery** — kill the backend, click everything: are errors human-readable with a retry, or raw axios stack traces?
10. **Help** — first-run empty state: does a brand-new user know what to do?

Plus:
- **Responsive**: test at 1440×900, 1280×800, 768×1024, 375×812. Record every layout break, horizontal scrollbar, and unusable-on-mobile control (sliders especially).
- **Dark-theme contrast**: sample text/background pairs on each tab; flag anything below WCAG AA (4.5:1 body, 3:1 large). Muted-gray-on-dark is the likely offender.
- **Accessibility**: run an axe scan (or manual pass): missing alt/aria on icon-only buttons, focus indicators visible, charts have text alternatives, no keyboard traps.
- **Performance**: time first load, tab-switch, and analyze round-trip; flag anything >3s without progressive feedback. Check for animation jank with 20+ universe stocks in VEDA. Watch for the Framer Motion AnimatePresence double-render classic.

---

## 6. Data Integrity & Edge-Case Torture (Phase 6)

- Stock with **negative earnings** (P/E meaningless) — how do Fundamentals, valuation, and VEDA gates render?
- Stock with **no options chain** / no peers / no shareholding data / no concall.
- Recently listed stock (< 1yr price history) — technicals need 200 bars; what happens?
- Ticker with a **corporate action** (split/bonus) — is the price history adjusted consistently between chart and valuation?
- Very large numbers (RELIANCE market cap) and very small (micro-cap) — formatting overflow in cards/tables.
- **Timezone/market hours**: is "market open/closed" logic IST-correct? NSE calendar (`test_nse_calendar.py` hints this exists) — check a known holiday.
- **Restart resilience**: restart backend with frontend open — does the app recover on next action or require a manual refresh with no hint?
- **Concurrent mutation**: two browser tabs open, add/delete the same watchlist item in each.
- SQLite DB: inspect schema (`oracle/backend/app/db/`); look for missing indexes on hot query paths, missing uniqueness constraints (can you insert the same holding twice via API?).

---

## 7. Static Code Sweep (Phase 7)

Read-only reviews, prioritized by blast radius:
- `routes.py` / `routes_veda.py`: unhandled exceptions, bare `except`, blocking calls (yfinance network I/O) inside sync FastAPI handlers that will freeze the event pool, SQL string concatenation.
- `valuation/`, `veda/engine.py`, `intelligence/score.py`: division-by-zero guards, None propagation, hardcoded magic numbers contradicting UI labels.
- Frontend: `useEffect` deps warnings, unaborted fetches on unmount (memory leaks / setState-after-unmount), `api.js` error handling (does every call have a `.catch`?), hardcoded URLs/secrets (the Supabase keys, the Render URL), dead components (Discover/Earnings/etc. — all reachable?).
- `oracle/simulation/` — appears to be a near-duplicate of `backend/app` (same module names + `groq_agent.py`). Determine if it's dead code, a drifted copy, or actually used; drift between the two is a finding.
- Dependency check: `npm audit` and `pip check`/known-CVE scan of `requirements.txt` — report highs+.

---

## 8. Regression Baseline (Phase 8)

Compute and record in the report (so future runs can diff):
- Full valuation payload for `TATAMOTORS` and `INFY` (fair value, blend, MoS, score) — snapshot the JSON to the report appendix.
- Existing pytest pass/fail count, oxlint warning count, Playwright pass count, console-error count per tab, Lighthouse-style load timing.

---

## 9. Deliverable — `QA_REPORT.md`

Create `QA_REPORT.md` at the repo root (this is the ONE file you may write). Structure:

```markdown
# ORVE QA Report — <date>
## Executive Summary
<3–5 sentences: overall health, count of P0/P1/P2/P3, the single scariest bug>

## Scorecard
| Area | Tested | P0 | P1 | P2 | P3 | Notes |
(rows: Backend API, Financial math, each of 19 tabs, Landing/Auth, UX heuristics, A11y, Perf, Code quality)

## Findings
### BUG-001 [P0] <one-line title>
- **Where:** file:line / tab / endpoint
- **Repro:** numbered steps or exact curl
- **Expected / Actual:**
- **Evidence:** payload snippet / DOM text / screenshot ref
- **Suggested root cause:** (hypothesis only — do not fix)
...

## UX Findings (heuristic, severity-rated, same format)
## Not Tested / Blocked (and why)
## Regression Baseline (appendix JSON snapshots + metric counts)
```

Severity: **P0** = wrong money math, data loss, crash on happy path. **P1** = broken feature, 500 on plausible input, misleading data display. **P2** = degraded UX, error-handling gap, a11y failure. **P3** = polish, inconsistency, code smell.

**Definition of done:** every endpoint probed with the 5-probe matrix, every tab through the checklist, all 9 math verifications attempted, all 10 heuristics assessed, report written. If context runs low, prioritize: Phase 3 (math) > Phase 2 (API) > Phase 4 (E2E) > rest.
