# ORVE Intelligence v2 — Build Spec (self-contained handoff)

> **Read this whole file before writing any code.** It describes four features to
> add to an existing, working app. Every path, function name, model, and endpoint
> below is real and current — do not invent new ones where an existing one is
> named. Match the surrounding code style. Do **not** refactor unrelated code.
> Do **not** change scoring weights, valuation logic, or the DB schema of existing
> tables. Additive changes only.

---

## 0. What ORVE is (context you need)

ORVE is a stock-analysis app for Indian equities. A FastAPI backend (Python) serves
a React (Vite) frontend from one origin. The user analyses a ticker; the backend
returns a big `analysis` dict that already contains an `intelligence` payload — the
**ORVE Score** (0–100 across 5 pillars: Value/Quality/Moat/Safety/Growth), a
verdict (BUY/WATCH/AVOID), a 9-point financial-health check, and red/green flags.

The intelligence engine already exists and works. **You are adding four things on
top of it.** Nothing here requires touching the pillar math.

### Key files (all paths relative to repo root)

| Area | File |
|---|---|
| Scoring engine | `oracle/backend/app/intelligence/score.py` |
| Forward tracking | `oracle/backend/app/intelligence/tracking.py` |
| DB models (SQLAlchemy 2.0 `Mapped[...]`) | `oracle/backend/app/db/models.py` |
| DB session helper | `oracle/backend/app/db/session.py` (`get_session()`) |
| Main analyze route + intelligence endpoints | `oracle/backend/app/api/routes.py` |
| VEDA/screener/portfolio routes | `oracle/backend/app/api/routes_veda.py` (prefix `/api/veda`) |
| Background scheduler (APScheduler) | `oracle/backend/app/alerts/scheduler.py` |
| App startup (scheduler is started here) | `oracle/backend/app/main.py` |
| Quote fetch | `oracle/backend/app/api/quote.py` (`get_quote(ticker) -> dict` with `price`, `fetch_failed`) |
| Frontend API client | `oracle/frontend/src/api.js` |
| Intelligence tab UI | `oracle/frontend/src/components/Intelligence.jsx` |
| Snapshot tab (has ORVE badge) | `oracle/frontend/src/components/Snapshot.jsx` |
| Portfolio tab | `oracle/frontend/src/components/Portfolio.jsx` |
| Price alerts tab + bell/toast | `oracle/frontend/src/components/PriceAlerts.jsx` |
| Tab registry + routing | `oracle/frontend/src/TerminalView.jsx` |

### Conventions you MUST follow

- **Backend routes** use `from app.db.session import get_session`, then
  `session = get_session()` / `try: ... finally: session.close()`. Endpoints in
  `routes.py` hang off `router = APIRouter()` and are mounted under `/api`.
  Endpoints in `routes_veda.py` are under `/api/veda`.
- **Money units**: screener financials are in **crore (Cr)**. `CR = 1e7`. Prices
  are raw rupees. `current_price` and `price_at_snapshot` are raw rupees.
- **Never break the analyze response.** Any new computation added into the analyze
  path must be wrapped so failure returns a neutral/empty value — copy the
  pattern in `_compute_intelligence()` (`routes.py:316`) and
  `record_score_snapshot()` (`tracking.py:27`), both of which swallow all errors.
- **Frontend HTTP**: add functions to `oracle/frontend/src/api.js`. The shared
  `client` (axios) already prefixes `/api` and handles retries. Follow the exact
  style of `getTrackRecord()` / `getScoreHistory()` already in that file.
- **Frontend styling**: components use inline styles + CSS variables like
  `var(--ink)`, `var(--ink-3)`, `var(--panel-2)`, `var(--up)` (green),
  `var(--down)` (red), `var(--warn)` if present. Section headers use
  `<div className="eyebrow">`. Animations use `motion/react` (imported locally as
  `"./motion"` in some components, `"motion/react"` in others — match the file you
  edit). Look at `Intelligence.jsx` and copy its idioms; do not introduce a UI lib.
- **Verdict values** are exactly the strings `"BUY"`, `"WATCH"`, `"AVOID"`.
- **Signal objects** everywhere look like `{"label": str, "type": "green"|"neutral"|"warn"|"red"}`.

---

## Feature 1 — Thesis drivers & invalidation triggers

**Goal:** turn the score from a number into a decision the user can hold. For each
analysed stock, surface (a) the 2–4 factors the thesis *rests on* and (b) the
specific, measurable conditions that would *break* it ("what would change my mind").

### 1a. Backend — new function in `score.py`

Add a pure function `_thesis_and_triggers(analysis, fin, pillars, verdict) -> dict`
near the other private helpers, and call it inside `compute_orve_score()` (end of
`score.py`, where the return dict is built). Add the result under a new key
`"thesis"` in the returned payload. **Do not remove or rename any existing key.**

Derive drivers/triggers from data already computed — do **not** re-fetch anything.
You have access to:
- `pillars` = dict of `{value, quality, moat, safety, growth}` each `{"score", "signals", ...}`.
- `analysis["blended"]` → `upside_pct_base`, `margin_of_safety_pct`.
- `analysis["fundamentals"]` → `return_on_equity`, `debt_to_equity`, `trailing_pe`.
- `analysis["_screener_fundamentals_raw"]` → `roce_pct`, `pledged_pct`.
- `fin` (from screener) → `cfo_series`, `profit_series`, `sales_series`, `opm_series`,
  `borrowings_series` (all newest-first lists, in Cr).
- Reuse the existing helpers `_safe`, `_cagr`, `_yoy_pct`, `_mean`, `_stdev`. Reuse
  the normalisation rules already in the file (ROE: `*100` if `abs<5`; D/E: `/100`
  if `>5`).

Return shape:

```python
{
  "summary": str,          # one sentence, e.g. "A high-ROCE compounder trading below fair value; thesis hinges on margins and low leverage holding."
  "drivers": [             # 2-4, strongest first — the load-bearing strengths
    {"label": "ROCE 28% signals a durable moat", "metric": "ROCE", "current": "28%"},
    ...
  ],
  "triggers": [            # 2-4 — measurable conditions that would invalidate/weaken the thesis
    {"label": "ROCE falls below 18%", "watch": "ROCE", "threshold": "< 18%", "severity": "high"},
    {"label": "Promoter pledge rises above 5%", "watch": "pledge", "threshold": "> 5%", "severity": "high"},
    {"label": "CFO/PAT drops below 0.7 (earnings stop converting to cash)", "watch": "CFO/PAT", "threshold": "< 0.7", "severity": "medium"},
    ...
  ]
}
```

**Rules for choosing drivers** (pick the true, strong ones — don't fabricate):
- A pillar scoring ≥ 75 contributes its top green signal as a driver.
- Concrete anchors to prefer as drivers when present & strong: high ROCE (≥20),
  net-cash balance sheet / low D/E (≤0.5), strong upside (`upside_pct_base` ≥ 25),
  stable operating margins (low CV — you can recompute CV from `opm_series` the
  same way `_moat_pillar` does), revenue that never declines, ROE ≥ 18,
  CFO/PAT ≥ 1.

**Rules for triggers** — mirror each driver into the condition that would break it,
plus universal governance/health triggers regardless of verdict:
- If ROCE is a driver → trigger "ROCE falls below `max(15, round(roce*0.65))`%".
- If low leverage is a driver → trigger "D/E rises above 1.0".
- If upside is a driver → trigger "price rises to within 10% of fair value" (thesis
  becomes fully priced-in).
- Always include (when the underlying data exists): pledge trigger
  (`> current_pledge + 5%`, or `> 5%` if currently ~0), CFO/PAT trigger (`< 0.7`),
  and "two consecutive quarters/years of revenue decline" if revenue durability is
  part of the story.
- `severity` ∈ `"high" | "medium" | "low"`. Governance (pledge), cash-burn, and
  leverage triggers are `"high"`.

If data is too thin to produce anything, return
`{"summary": "", "drivers": [], "triggers": []}` — the frontend hides the block when
both lists are empty. **Never raise.**

### 1b. Frontend — new block in `Intelligence.jsx`

Add a `ThesisBlock({ thesis })` component and render it in the default export
`Intelligence({ data, ticker })`, placed **right after the pillar signal grid and
before the financial-health section** (look for where `health` is rendered around
`Intelligence.jsx:300+`). Read the data as `const thesis = intel.thesis || {}`.

- If `!thesis.drivers?.length && !thesis.triggers?.length` → render nothing.
- Layout: two columns on desktop, stacked on mobile. Left = "What this rests on"
  (drivers), right = "What would change the thesis" (triggers).
- Drivers: green accent (`var(--up)`), a `✓`-style marker (match `SignalList` icon
  style already in the file). Triggers: amber/red accent by `severity`
  (`high`→`var(--down)`, `medium`→`var(--warn)` if defined else amber, `low`→muted),
  a `△`/`⚠` marker.
- `thesis.summary` renders as one muted italic line above the two columns.
- Use the existing `eyebrow` header style and the file's motion stagger idiom.

No new API call — `thesis` already arrives inside the analyze response's
`intelligence` payload.

---

## Feature 2 — ORVE score-change alerts (regime-change detection)

**Goal:** notify the user when a stock's verdict flips (e.g. BUY→WATCH) or its ORVE
score moves materially between two snapshots. The snapshot table
(`OrveScoreSnapshot`) already records score + verdict + pillars per (ticker, day),
and the APScheduler infra already exists — you're adding a detector and a surfacing
UI, reusing both.

### 2a. Backend — new model `OrveScoreAlert` in `models.py`

Append a new table (do **not** alter `OrveScoreSnapshot` or `PriceAlert`). Follow
the exact column style of `PriceAlert` (`models.py:295`).

```python
class OrveScoreAlert(Base):
    """Fires when a tracked stock's ORVE verdict flips or its score moves
    materially between two snapshots. Generated by the scheduler from
    OrveScoreSnapshot history; surfaced in the UI like price alerts."""
    __tablename__ = "orve_score_alert"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String, nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String, nullable=True)
    kind: Mapped[str] = mapped_column(String, nullable=False)  # "verdict_flip" | "score_move"
    old_score: Mapped[float] = mapped_column(Float, nullable=True)
    new_score: Mapped[float] = mapped_column(Float, nullable=True)
    old_verdict: Mapped[str] = mapped_column(String, nullable=True)
    new_verdict: Mapped[str] = mapped_column(String, nullable=True)
    detail: Mapped[str] = mapped_column(Text, nullable=True)  # human sentence + which pillar moved most
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now(timezone.utc))
    seen: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
```

> The app uses SQLAlchemy `create_all` on startup (check `main.py` / `db/session.py`
> to confirm and rely on that mechanism — do not write a migration unless the repo
> already uses Alembic; it does not appear to). New tables are created automatically.

### 2b. Backend — detection function

Add to `oracle/backend/app/intelligence/tracking.py` a function
`detect_score_changes(session) -> int` (returns number of alerts created). Logic:

1. For each distinct ticker in `OrveScoreSnapshot`, load its two most-recent
   snapshots by `snapshot_date` (need ≥2; skip otherwise).
2. Skip if both snapshots are the **same** `snapshot_date` (no change yet).
3. **Verdict flip**: if `old.verdict != new.verdict` and both non-null → create an
   alert `kind="verdict_flip"`. `detail` e.g.
   `"Reliance moved from BUY to WATCH — Safety pillar fell 22 pts."` Determine the
   biggest pillar mover by diffing the `pillars` JSON dicts (`{name: score}`) stored
   on each snapshot; name the pillar with the largest absolute drop.
4. **Score move** (only if no verdict flip for that ticker): if
   `abs(new.orve_score - old.orve_score) >= 8` → create `kind="score_move"` with a
   detail sentence and the biggest pillar mover.
5. **Idempotency**: before inserting, check there is no existing `OrveScoreAlert`
   for that `(ticker, new_verdict, new_score)` created for the same transition —
   simplest: skip if an unseen alert already exists for that ticker with the same
   `kind` and `new_score`. Do not spam duplicates on every scheduler tick.
6. Wrap everything so a failure logs a warning and returns 0 (copy the try/except
   style already in this file). Commit once at the end.

### 2c. Backend — wire into the scheduler

In `oracle/backend/app/alerts/scheduler.py`, inside `start_scheduler()`, add one job:

```python
_scheduler.add_job(_check_score_alerts, "interval", minutes=30,
                   id="orve_score_alerts", max_instances=1)
```

Add the `_check_score_alerts()` wrapper next to `_check_alerts()`:

```python
def _check_score_alerts() -> None:
    session = get_session()
    try:
        from app.intelligence.tracking import detect_score_changes
        n = detect_score_changes(session)
        if n:
            logger.info("ORVE score alerts created: %d", n)
    except Exception as exc:
        logger.warning("Score alert check error: %s", exc)
    finally:
        session.close()
```

Import `OrveScoreAlert` where needed. 30-minute interval is deliberate — scores only
change when a stock is re-analysed, so tight polling is wasteful.

### 2d. Backend — REST endpoints

Add to `routes.py` (under `/api`), mirroring the existing `/alerts` GET/PATCH shape
used by `PriceAlerts.jsx` (inspect that component + existing alert routes to match
field names and the "mark seen" verb it already calls):

- `GET /intelligence/alerts` → returns
  `{"alerts": [ {id, ticker, company_name, kind, old_score, new_score, old_verdict, new_verdict, detail, created_at, seen}, ... ]}`
  ordered newest-first, limited ~50.
- `POST /intelligence/alerts/{id}/seen` (or `PATCH` — match whatever the price-alert
  code already does) → sets `seen=True`.
- Optional `DELETE /intelligence/alerts/{id}`.

### 2e. Frontend

1. In `api.js` add: `getScoreAlerts()`, `markScoreAlertSeen(id)` — copy the style of
   the existing alert calls.
2. Surface unseen alerts in the **existing bell** UI. `PriceAlerts.jsx` already
   exports `AlertBell` and `AlertToast`, and `TerminalView.jsx` already renders a
   bell + fetches `/alerts` (see `TerminalView.jsx:364`). Extend that so the bell
   badge count = unseen price alerts **plus** unseen score alerts, and the dropdown
   lists both types (label score alerts with a Brain icon to distinguish). Prefer
   extending the existing bell over adding a second bell.
3. Score-alert rows show `detail` and a colored chip for the transition
   (e.g. `BUY → WATCH`, green→amber). Clicking a row should load that ticker and
   switch to the Intelligence tab. The app already has an `orve:switch-tab` custom
   window event and a ticker-load path — reuse them (grep `orve:switch-tab`).
4. Mark alerts seen when the dropdown is opened (same behavior price alerts use).

---

## Feature 3 — Portfolio intelligence (enhance existing Portfolio)

**Goal:** the user already has a paper portfolio (`VedaPortfolioHolding`, and a
`Portfolio.jsx` tab backed by `GET /api/veda/portfolio`). Add **portfolio-level ORVE
insight** on top of the existing value/P&L view: aggregate quality/risk, sector
concentration warnings, and which holdings are the weak links.

### 3a. Backend — extend `GET /api/veda/portfolio` (in `routes_veda.py:354`)

Do **not** break the existing response keys (`holdings`, `top_holdings`,
`total_value`, `total_cost`, `unrealised_pnl`, `sector_exposure`). **Add** a new key
`"intelligence"` to the returned dict:

```python
"intelligence": {
  "weighted_orve_score": float|None,     # value-weighted mean ORVE score across holdings that have one
  "verdict_mix": {"BUY": n, "WATCH": n, "AVOID": n},   # count of holdings by current verdict
  "concentration": [                      # holdings > 25% of portfolio value
     {"ticker","weight_pct","company_name"} ...
  ],
  "sector_concentration": [               # sectors > 35% of value
     {"sector","weight_pct","tickers":[...]} ...
  ],
  "weak_links": [                         # holdings with verdict AVOID or score < 50, worst first
     {"ticker","company_name","orve_score","verdict","weight_pct","top_red_flag"} ...
  ],
  "aggregate_risk_flags": [ str, ... ]    # e.g. "42% of portfolio in one stock", "3 holdings carry promoter pledge > 15%"
}
```

**Where to get each holding's ORVE score/verdict/flags:** the latest VEDA run stores
per-stock analysis in `VedaRankingSnapshot.raw_analysis`, and the intelligence
payload lives at `raw_analysis["intelligence"]` (this is exactly what the
`/api/veda/screener` endpoint already reads — copy that access pattern). Join
holdings→rankings by ticker on the latest `run_id` (the endpoint already loads the
latest run; reuse it). If a holding isn't in the latest run, it simply has no ORVE
data — exclude it from weighted score, keep it in the value totals.

- `weight_pct` = holding current value / total portfolio value * 100. Use the same
  current-price source the existing endpoint already uses.
- `weighted_orve_score` weights each holding's `orve_score` by its value weight
  (renormalise over only the holdings that have a score).
- `top_red_flag` = first entry of that holding's `intelligence.red_flags`.
- Compute `aggregate_risk_flags` from the concentration lists + counting holdings
  whose `intelligence` shows pledge/leverage red flags.
- Wrap the whole intelligence block in try/except → on error set
  `"intelligence": None` so the base portfolio still returns.

### 3b. Frontend — new panel in `Portfolio.jsx`

Add a "Portfolio Intelligence" card above or below the existing allocation donut.
Read `data.intelligence` from the portfolio response (guard `if (!intel) return null`).

- A headline row: value-weighted ORVE score (reuse a small ring or number chip,
  color by band: ≥70 green, 50–70 amber, <50 red) + the verdict-mix as three small
  chips (`4 BUY · 2 WATCH · 1 AVOID`).
- **Concentration warnings**: red/amber callout rows for each entry in
  `concentration` and `sector_concentration` (e.g. "⚠ 42% in RELIANCE",
  "⚠ 61% in Financials").
- **Weak links** list: each with ticker, score, verdict chip, weight, and its
  `top_red_flag`. Clicking loads that ticker (reuse the existing ticker-load path).
- `aggregate_risk_flags` render as a bulleted list under the header.
- Match the card/inline-style idiom already in `Portfolio.jsx` (it defines
  `fmtINR`, `AllocationDonut`, etc.).

No new endpoint — it's the enriched existing `/portfolio` response. Add nothing to
`api.js` unless the component doesn't already fetch portfolio (it does, via
`API_BASE + "/veda/portfolio"` — confirm and reuse).

---

## Feature 4 — Data-confidence badge

**Goal:** a score computed on 4 of 9 inputs is shakier than one on 9 of 9. Surface
that honestly so the user calibrates trust. Cheap to build — the health check
already knows how many checks were skipped.

### 4a. Backend — add confidence to the intelligence payload (`score.py`)

In `compute_orve_score()`, after building `health` and the pillars, compute a small
confidence summary and add it under a new key `"data_confidence"` in the returned
dict:

```python
{
  "level": "high" | "medium" | "low",
  "inputs_used": int,       # how many of the tracked inputs were present
  "inputs_total": int,      # total tracked inputs
  "missing": [ str, ... ]   # human labels of what's missing, e.g. ["Cash balance", "Sector peers (<3)", "Multi-year cash flow"]
}
```

Base it on signals already available — **do not fetch anything**:
- Count presence of: fair-value/upside (`blended.upside_pct_base`), P/E, ROCE
  (`_screener_fundamentals_raw.roce_pct`), ROE, multi-year `fin` series
  (`sales_series`/`profit_series`/`cfo_series` each len ≥ 3), promoter/pledge data,
  sector medians (`analysis["_sector_medians"]` with `n >= 3`), operating-margin
  series for the moat. Define `inputs_total` = the number of these you check.
- Also reuse `health["max"]` (the count of non-skipped health checks) as a signal —
  a low `max` means thin data.
- `level`: `high` if `inputs_used/inputs_total >= 0.8`, `medium` if `>= 0.5`, else
  `low`. `missing` lists the human labels for the absent ones.
- Wrap so it never raises; on failure omit the key (frontend treats absent as
  unknown → shows nothing).

### 4b. Frontend — badge in two places

Add a small `ConfidenceBadge({ confidence })` component (put it in
`Intelligence.jsx` and export it so `Snapshot.jsx` can import it, or duplicate the
tiny bit of markup — match how the file already shares small components).

- Reads `intel.data_confidence`. If absent → render nothing.
- Pill next to the ORVE score/verdict: dot + text like `High confidence · 9/9 inputs`.
  Color: high→`var(--up)`, medium→amber/`var(--warn)`, low→`var(--down)` muted.
- On hover/expand (or a small `ⓘ`), show the `missing` list:
  "Scored without: Cash balance, Sector peers". Keep it subtle — this is a caveat,
  not an alarm.
- Render it (1) in the Intelligence hero card near the `ScoreRing`, and (2) in the
  ORVE badge already present in `Snapshot.jsx` (find the block gated on
  `data.intelligence?.orve_score != null`).

---

## Build order & testing

1. **Feature 4** first (smallest, no schema, no scheduler) — good warm-up, proves
   you can add a payload key + a badge without breaking analyze.
2. **Feature 1** (thesis) — payload key + one frontend block.
3. **Feature 3** (portfolio) — one endpoint enrichment + one panel.
4. **Feature 2** (alerts) last — it's the only one touching the DB schema and the
   scheduler, so do it when you're comfortable with the codebase.

### After each feature
- Backend: `cd oracle/backend && python -c "from app.api.routes import router"` (and
  the same for `routes_veda`, `intelligence.score`, `intelligence.tracking`,
  `alerts.scheduler`) to catch import/syntax errors. If the repo has a run script or
  `uvicorn app.main:app`, boot it once and hit the touched endpoint.
- Frontend: `cd oracle/frontend && npm run build` (or `npx vite build`) must pass.
- **Verify the analyze response still returns** for a normal ticker after backend
  changes — the golden rule is that intelligence/tracking/confidence code can fail
  silently but must never 500 the analyze route.

### If you have no browser / preview tools (important)

You are not expected to visually verify the UI. Do **not** attempt to open a
browser, take screenshots, or run a preview server — none of the tasks here need
it. Your verification is **static only**, and that is sufficient if you follow the
rules below. Visual sign-off is the human's job (see "Human review checklist").

To maximize the chance the UI renders correctly the first time without ever seeing
it:

1. **Copy an existing, working component's structure verbatim.** Every new frontend
   piece has a near-twin already in the repo — clone its JSX skeleton, prop
   handling, and styling, then change only the data/labels:
   - Thesis block & confidence badge → clone the `SignalList` / `FlagRow` /
     `PillarBar` patterns inside `Intelligence.jsx`.
   - Portfolio panel → clone a card already in `Portfolio.jsx`.
   - Alert rows/bell → clone the existing rows in `PriceAlerts.jsx`.
2. **Guard every field access** with `?.` and provide fallbacks (`|| []`, `|| {}`,
   `?? "—"`). The #1 way a no-browser agent ships a white screen is a
   `Cannot read properties of undefined` on a missing key. Assume every new payload
   key can be absent and render nothing in that case.
3. **Never touch top-level app structure** (routing, providers, the tab registry in
   `TerminalView.jsx` beyond adding your render line). A syntax slip there blanks
   the whole app; a slip inside a leaf component only blanks that component.
4. **Run the static gates and treat any warning as a failure:**
   - `cd oracle/frontend && npm run build` — must exit 0. A React/JSX error here is
     a real bug; fix it, don't ignore it.
   - `cd oracle/frontend && npx eslint src/components/<FileYouChanged>.jsx` if eslint
     is configured — fix unused vars / undefined identifiers.
   - Backend: `cd oracle/backend && python -c "import app.main"` must succeed.
5. **Prove data shape without a browser.** For each new/changed endpoint, add a
   one-off check you can run headless and then delete:
   - Start the API (`uvicorn app.main:app --port 8000`) in the background, then
     `curl -s localhost:8000/api/analyze -X POST -H 'content-type: application/json' -d '{"ticker":"RELIANCE"}' | python -m json.tool | grep -A5 '"thesis"'`
     (and similarly grep for `data_confidence`, `/api/veda/portfolio` →
     `"intelligence"`). Confirm the JSON keys exist and have the documented shape.
   - This verifies the contract the UI depends on **without rendering anything** —
     if the JSON is right and you cloned a working component, the render is almost
     certainly right.
6. **Leave the visual check to the human.** After each feature, output a short note:
   "Built X. Static gates pass. Please eyeball: <tab name> for a stock like RELIANCE
   / a portfolio with 2+ holdings / after re-analyzing a stock whose verdict
   changed." Do not claim the UI "looks correct" — you can't see it; say the build
   passes and the JSON contract is verified.

### Human review checklist (for the person running the agent — not the agent)

The agent can't see pixels; you can. After it reports each feature done, glance at:
- **Feature 4:** analyze `RELIANCE` → Intelligence tab shows a confidence pill; the
  Snapshot ORVE card shows it too.
- **Feature 1:** same stock → a "thesis" block with drivers + triggers appears.
- **Feature 3:** add 2+ holdings, open Portfolio → weighted score, verdict mix, and
  concentration/weak-link warnings appear above/below the existing donut.
- **Feature 2:** analyze a stock, wait for the score to change on a later analyze
  (or manually), then within ~30 min the bell shows a score-change alert that clicks
  through to that stock.
If any block is blank but the build passed, it's almost always a payload-key
mismatch — tell the agent the exact key it emitted vs. the key the component reads.

### Hard don'ts
- ❌ Don't change pillar weights, verdict thresholds, or valuation math.
- ❌ Don't alter existing DB columns or existing response keys — **add** keys only.
- ❌ Don't add new Python or JS dependencies. Everything here uses what's installed
  (FastAPI, SQLAlchemy, APScheduler, axios, motion/react, lucide-react).
- ❌ Don't introduce personalized *investment advice* copy ("you should buy"). Keep
  language descriptive/analytical (the app is explicit about not being an advisor).
- ❌ Don't reformat or "clean up" files you're only adding to.

### Definition of done
- Analyzing a stock shows: a Thesis (drivers + triggers) block and a
  data-confidence badge in the Intelligence tab, and the badge in the Snapshot
  ORVE card.
- Re-analyzing a stock whose verdict changed later produces a score-change alert
  visible in the bell dropdown, clickable through to that stock.
- The Portfolio tab shows weighted ORVE score, verdict mix, concentration warnings,
  and weak links, in addition to the existing value/P&L view.
- Backend imports clean; frontend builds clean; the analyze route still works when
  intelligence sub-computations are fed thin/missing data.
```

