# ORVE — Remaining Build Log
_Hand this to opencode / any agent when context runs out. Self-contained._

## Context
ORVE is a live Indian equity research terminal at orve-five.vercel.app.
Backend: FastAPI + SQLAlchemy + PostgreSQL on Render.
Frontend: React + Vite on Vercel.
Data source: Screener.in scraper (screener.py) + yfinance shim.

Key existing systems:
- ORVE Score (0–100, pillars: Value 25 / Quality 22 / Moat 20 / Safety 20 / Growth 13), verdict BUY/WATCH/AVOID
- Valuation Workbench: DCF, EV/EBITDA, PB/RoE, Peer PE, DDM, SoTP
- OrveScoreSnapshot table: (ticker, snapshot_date, orve_score, verdict, price_at_snapshot, pillars JSON)
- OrveScoreAlert table: verdict_flip / score_move alerts
- DecisionLog table: (ticker, action, price, score, verdict, fair_value, mos_pct, drivers[], triggers[], pillars, notes, reviewed_at)
- Track Record tab: surfaces forward cohort returns by verdict
- Journal tab: log decisions, review at 30/90/180d milestones
- Workbench assumption sliders: method-aware, live-recompute on drag

All routes are in oracle/backend/app/api/routes.py.
All models in oracle/backend/app/db/models.py.
Frontend components in oracle/frontend/src/components/.
Main nav wiring in oracle/frontend/src/TerminalView.jsx.

---

## COMPLETED IN THIS SESSION
- [x] Track Record tab (TrackRecord.jsx) — BUY/WATCH/AVOID cohort returns at 30/90/180/365d
- [x] Decision Journal (Journal.jsx + LogModal) — log decision, review nudge at milestones
- [x] Journal backend — DecisionLog model, GET/POST/DELETE /journal, POST /journal/{id}/review
- [x] Workbench method-aware sliders — EV/EBITDA shows Target Multiple, EBITDA Growth, Discount Rate, Horizon
- [x] Workbench live slider updates — stale closure fix via wbRef, no refresh needed
- [x] Workbench INR→₹ currency fix
- [x] VEDA score card — now shows actual ORVE verdict (BUY/WATCH/AVOID) not hardcoded isUp BUY/HOLD
- [x] Score alert seen/dedupe fixes
- [x] Workbench EV/EBITDA forward defaults (sector WACC + growth, 3yr horizon)
- [x] Assumptions placeholder banner

---

## REMAINING BUILDS — TIER 1 (existing data, no new sources needed)

### 1. Price-Implied Expectations Panel
**What:** Invert the reverse-DCF. Instead of "what is this worth?", show "what growth is the market pricing in?"
**Why:** Reframes valuation from prediction to comparison vs history. Most powerful single feature left.

**Backend:** Add to `oracle/backend/app/valuation/methods.py` or `orchestrate.py`
- Function `implied_growth_rate(current_price, ebitda, net_debt, shares, wacc, horizon, target_multiple) -> float`
- Solve: `current_price = (ebitda * (1+g)^horizon * multiple - net_debt) / shares / (1+wacc)^horizon` for g
- Use scipy.optimize.brentq or binary search
- Add to `build_workbench()` return dict as `"implied_expectations": {"implied_growth_rate": g, "vs_historical_growth": ...}`
- Historical growth: last 3yr EBITDA CAGR already available in dataset

**Frontend:** Add a panel in Valuation.jsx between the method card and cross-check
- "Market is pricing **14.2% EBITDA growth** over 3 years"
- "Historical 3yr EBITDA CAGR: 9.1%"
- Color: green if implied < historical (market being conservative), red if implied > historical

---

### 2. Position Sizing Panel
**What:** Given ORVE score + MoS + portfolio concentration, suggest position size.
**Why:** The decision everyone fumbles. Inputs exist, no new data needed.

**Backend:** Add `GET /position-sizing/{ticker}` or add to workbench response
```python
def position_sizing(orve_score, margin_of_safety_pct, sector_concentration_pct, portfolio_value):
    conviction = orve_score / 100  # 0–1
    edge = max(0, margin_of_safety_pct / 100)  # 0–1
    raw_pct = conviction * edge * 2  # Kelly-lite: max ~40% at perfect score+MoS
    sector_cap = max(0, 0.30 - sector_concentration_pct / 100)  # cap at 30% sector
    suggested_pct = min(raw_pct, sector_cap, 0.10)  # never more than 10% single stock
    return {"suggested_pct": round(suggested_pct * 100, 1), "reasoning": "..."}
```

**Frontend:** Panel at bottom of Workbench (below Sensitivity Analysis)
- Input: "My portfolio value (₹)" — stored in localStorage
- Output: "Suggested allocation: ₹X (N% of portfolio)"
- Warning if sector already at/over 30%

---

### 3. Score Archaeology — Verdict Change Diffs
**What:** When a score alert fires (verdict flip / score move), show decomposed WHY — which pillars changed and by how much.
**Why:** Alert says "something changed"; archaeology says what to think about it.

**Backend:** In `oracle/backend/app/intelligence/tracking.py`, `detect_score_changes()`
- Already computes `_biggest_pillar_mover(old_pillars, new_pillars)`
- Extend: compute ALL pillar deltas, not just biggest
- Store in `OrveScoreAlert.detail` JSON: `{"pillar_deltas": {"value": -3, "safety": -9, ...}, "biggest_mover": "safety"}`

**Frontend:** In `PriceAlerts.jsx` ScoreAlertRow
- Expand to show pillar delta bars: Safety -9pts (was 16, now 7)
- Color red/green per direction

---

### 4. Anti-Portfolio
**What:** Stocks you analysed but didn't log a decision for — tracked anyway, shown as "what you passed on."
**Why:** Teaches whether your rejection instinct is good. Brutal and unique.

**Backend:**
- `OrveScoreSnapshot` already records every analysed stock
- `DecisionLog` records what you actually logged
- New endpoint `GET /anti-portfolio`: tickers in snapshots but NOT in decision_log, with returns
- Compute return since first snapshot date

**Frontend:** New section in Journal.jsx or separate tab
- "Stocks you analysed but didn't buy" — return since you looked
- Sort by return desc (the painful list)

---

### 5. Sell-Thesis Prompts in Journal
**What:** When a journal entry's stock is up 30%+, prompt "your MoS is now negative — what's your reason for holding?"
**Why:** Everyone builds buy discipline; sell discipline is where retail bleeds.

**Backend:** Add to `GET /journal` response — compute `current_return_pct` using latest snapshot price
- Flag `holding_review_needed: true` when `current_return_pct > 30` AND original action was BUY

**Frontend:** In Journal.jsx EntryCard — second type of amber banner:
- "Up 34% since you bought. Your original margin of safety no longer exists. What's your reason for holding?"
- Button: "Log sell thesis" → opens LogModal pre-filled with SELL action

Needs: journal list endpoint to fetch current price per ticker (use existing quote endpoint or snapshot price).

---

### 6. Regime Overlay
**What:** Where is Nifty 50 vs its own historical PE? Context for every verdict.
**Why:** BUY at Nifty PE 28 and BUY at Nifty PE 17 are different risks.

**Data source:** NSE India publishes Nifty PE/PB/Div Yield as a CSV updated daily.
URL: `https://www1.nseindia.com/products/dynaContent/equities/indices/historical_pepb.json` (or scrape nseindia.com/market-data)
Alternative: yfinance `^NSEI` gives price; PE requires separate NSE source.

**Backend:** New file `oracle/backend/app/data/market_regime.py`
- `get_nifty_pe() -> dict`: fetch + cache 24h
- Compute percentile vs 5yr history (store in a small DB table or flat cache)
- Return: `{"current_pe": 22.4, "percentile_5yr": 68, "label": "moderately expensive"}`
- New route: `GET /macro/regime`

**Frontend:** Small banner on Intelligence tab (above the ORVE score card)
- "Market regime: Nifty PE 22.4 — 68th percentile (5yr). Factor this into your margin of safety."
- Green <40th pct, amber 40–70th, red >70th

---

### 7. Assumption Honesty Tracking
**What:** Compare user's saved Workbench assumptions vs what actually happened. "You assumed 15% EBITDA growth for Reliance; actual was 7%."
**Why:** The only coaching tool that improves judgment over time.

**Backend:** 
- `ValuationSettings` table already stores saved assumptions per ticker
- New table `AssumptionOutcome (id, ticker, saved_at, assumption_key, assumed_value, actual_value, measured_at)`
- Scheduler job (quarterly): for tickers with saved assumptions > 1yr old, fetch latest financials, compare
- New route: `GET /journal/assumption-outcomes`

**Frontend:** Section in Journal tab or new "My Accuracy" panel
- "For Reliance, you assumed EBITDA growth 15% — actual was 7.1% (overestimated by 7.9%)"
- Aggregate: "Across 8 stocks, you overestimate growth by avg 4.2%"

---

## REMAINING BUILDS — TIER 2 (new data sources needed)

### 8. Weight Backtesting (time-gated)
**Blocked by:** Cohorts need to mature. Can't backtest until 6–12mo of data.
**When ready:** Grid-search pillar weights against realized cohort returns. Show user "evidence says Safety deserves 25% not 20%."
**Implementation:** scipy.optimize on the cohort data in OrveScoreSnapshot + return data.

---

### 9. Earnings-Event Re-scoring
**What:** Results released → auto re-score that ticker → diff thesis vs triggers.
**Data needed:** NSE earnings calendar. Public API: `https://www.nseindia.com/api/event-calendar`
**Backend:** 
- New scheduler job: `GET` NSE event calendar daily, check for result announcements
- When results found for a tracked ticker: re-run `_run_analysis(ticker)`, compare to last snapshot
- Fire alert if any thesis trigger violated: "Q3 results: OPM dropped to 8% (your trigger was OPM declining)"

---

### 10. Concall Transcript Digestion
**What:** Summarize management commentary deltas between consecutive quarters. "Management stopped mentioning capex discipline."
**Data needed:** BSE/NSE filing feeds or a transcripts API (Screener.in has some).
**Implementation:** 
- Fetch concall transcripts via BSE XBRL or Screener filing links
- LLM call (use existing narrative infrastructure in routes.py) to diff consecutive quarters
- Store in a `ConcallSummary` table, surface in Story tab

---

### 11. Promoter/Insider Transaction Feeds
**What:** Show promoter buying/selling overlaid on ORVE score history.
**Data source:** NSE bulk deals + SAST disclosures. Public: `https://www.nseindia.com/api/bulk-deals`
**Backend:** Fetch + store in `InsiderTransaction` table. Surface in Intelligence tab as timeline.

---

### 12. Corporate Actions Awareness
**What:** Splits, bonuses, demergers silently corrupt cohort return calculations.
**Data source:** NSE corporate actions API.
**Fix:** Adjust `price_at_snapshot` retroactively for splits/bonuses when computing cohort returns.
**Priority:** Data integrity fix, not a feature. Do this before track record numbers are trusted publicly.

---

## FILE MAP (for opencode)
```
oracle/backend/app/
  api/routes.py          — all API endpoints
  db/models.py           — SQLAlchemy models
  intelligence/
    score.py             — compute_orve_score(), _thesis_and_triggers(), _data_confidence()
    tracking.py          — record_score_snapshot(), detect_score_changes(), compute_track_record()
  valuation/
    orchestrate.py       — build_workbench(), _ev_ebitda_inputs(), _defaults()
    methods.py           — value_dcf(), value_ev_ebitda(), etc.
    workbench.py         — margin_of_safety(), sensitivity_tornado()
    smart_defaults.py    — get_smart_defaults(sector, industry) → WACC + growth
  alerts/scheduler.py    — APScheduler jobs (price alerts + score alerts)
  data/
    screener.py          — parse_financials_raw(), build_yfinance_info_from_screener()

oracle/frontend/src/
  TerminalView.jsx       — nav tabs, state, renders all tabs
  api.js                 — all API calls
  components/
    Snapshot.jsx         — VEDA score card (now shows real verdict)
    Intelligence.jsx     — ORVE score, thesis, drivers/triggers
    Valuation.jsx        — Workbench, assumption sliders (method-aware, live)
    TrackRecord.jsx      — forward cohort returns tab
    Journal.jsx          — decision log + LogModal
    PriceAlerts.jsx      — price + score alerts bell
```

---

## BUILD ORDER RECOMMENDATION
1. Price-implied expectations (#1) — highest insight/effort ratio
2. Position sizing (#2) — inputs exist, clear user value
3. Score archaeology (#3) — small add to existing alert system
4. Anti-portfolio (#4) — query only, no new data
5. Sell-thesis prompts (#5) — small Journal.jsx addition
6. Regime overlay (#6) — needs NSE PE data fetch, otherwise small
7. Assumption honesty (#7) — needs new DB table + scheduler job
8. Corporate actions (#12) — data integrity fix, do before going public
9. Earnings re-scoring (#9) — NSE calendar API
10. Promoter feeds (#11) — NSE bulk deals API
11. Concall digestion (#10) — most complex, LLM + filing fetch
12. Weight backtesting (#8) — wait for cohort maturity
