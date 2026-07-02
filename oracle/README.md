# ORACLE — Indian Equity Research Terminal

A deterministic, transparent, single-user equity research terminal for small-to-mid-cap
Indian stocks (₹500–₹5,000 Cr market cap). Built for the user who wants to understand every
assumption behind a valuation, not trust a black-box score.

---

## Quick start

```bash
cd backend && uv run uvicorn app.main:app --reload --port 8000
cd frontend && npm run dev
```

Backend on `:8000`, frontend on `:5173`. No Docker, no Redis, no Celery — SQLite + synchronous FastAPI.

---

## Architecture

```
oracle/
├── backend/app/
│   ├── main.py              # FastAPI app entry, CORS, static mount
│   ├── api/
│   │   ├── routes.py        # ORACLE analysis pipeline (7 endpoints)
│   │   └── routes_veda.py   # VEDA multi-stock engine (25+ endpoints)
│   ├── data/                # Data ingestion: yfinance, screener.in, canonical fetch
│   ├── db/
│   │   ├── models.py        # 12 SQLAlchemy tables
│   │   └── session.py       # SQLite engine + init_db()
│   ├── valuation/           # DCF, multiples, blend, reconciliation, workbench
│   ├── technicals/          # Volatility cone, liquidity, RSI/MACD/BB
│   ├── narrative/           # LLM narrative generation (guard-railed)
│   └── veda/                # VEDA multi-stock engine (10 modules)
├── frontend/src/
│   ├── App.jsx              # Main app with scroll effects, shader, 8-tab navigation
│   ├── api.js               # Axios client, all API functions
│   ├── index.css            # 1694-line editorial monochrome design system
│   ├── components/
│   │   ├── Snapshot.jsx     # Executive summary
│   │   ├── Overview.jsx     # Range / valuation overview
│   │   ├── Fundamentals.jsx # Financial statement viewer
│   │   ├── Valuation.jsx    # Workbench (editable assumptions)
│   │   ├── Weights.jsx      # Weight sliders
│   │   ├── Technicals.jsx   # Technical indicators
│   │   ├── Narrative.jsx    # LLM-generated narrative
│   │   ├── VEDA.jsx         # VEDA dashboard container
│   │   ├── ui/              # Premium UI: dock, glass-card, shader, spotlight, cursor
│   │   └── veda/            # VEDA sub-components (9 files)
└── backend/tests/           # 22 test files, 181 tests
```

---

## Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12+, FastAPI, SQLAlchemy, SQLite |
| Data | yfinance, screener.in (bs4), pandas, numpy, scipy |
| LLM | Groq / any OpenAI-compatible (narrative only, never arithmetic) |
| Frontend | React 19, Vite 8, Tailwind CSS 4, Framer Motion, Recharts |
| UI Lib | Lucide React, @paper-design/shaders-react, class-variance-authority |

---

## What's built — all phases

### Phase 1-2: Core ORACLE pipeline
- DCF valuation with editable assumptions (growth rate, WACC, terminal value)
- Multiples valuation (PE, PB, EV/EBITDA, EV/Sales, PEG) with peer comparison
- Blended fair value with user-configurable weights (DCF vs multiples)
- Volatility cone (1D/3D/5D/1W/1M) using Parkinson HL estimator
- Technical signals: RSI, MACD, Bollinger Bands, moving averages via pandas-ta
- Liquidity assessment (traded value rank, bid-ask spread, circuit filter)
- Auto-calibration of return assumptions from historical data
- Reconciliation engine: cross-source value differences with explanations
- Scenario viewer: "what if growth slows / WACC rises"

### Phase 3: Data layer
- Canonical financial fetch from yfinance + screener.in with provenance tracking
- Conflict reconciliation between data sources
- Coverage estimator (reports which fields are missing)
- Manual data entry overlay with store persistence
- NSE calendar (trading days, F&O expiry, holidays)
- Ticker search with fuzzy matching across ~3,000 NSE tickers
- Safe JSON handling (NaN/Inf/None sanitization for all responses)

### Phase 4: UI refresh (Manus AI)
- Premium editorial white theme with glassmorphism dock
- OracleShader (vertex displacement ambient shader in header)
- AmbientCanvas with floating orb particles
- Spotlight cursor effect + custom cursor
- Parallax scroll effects on command header
- Smooth page transitions with AnimatePresence
- Gauge component for visual metrics
- DockTabs bottom navigation with active state animations
- GlassCard component with frosted-glass border effects

### Phase 5: VEDA multi-stock engine
- **Universe CRUD** — add/remove/list stocks in research universe
- **Batch analysis** — run ORACLE valuation over entire universe with background thread + progress polling
- **Ranking table** — sortable by upside, MoS, price, vol, signal score
- **Sovrenn 7-point screen** — PASS/FAIL verdict per stock with detailed checks
- **Sector aggregation** — group ranking by sector with avg upside, bull/bear counts
- **Catalyst log** — manual entry of promoter, earnings, regulatory events with materiality
- **Portfolio tracking** — holdings with cost basis, current value, unrealized P&L, sector exposure
- **Quality Gate** — deterministic pass/fail: market cap band, debt, cash, revenue, op margin, ROCE
- **Hunting Ground** — market cap band verification (default ₹500–₹5,000 Cr)
- **Position Sizing** — ¼-Kelly with MoS, volatility, liquidity, sector concentration limits
- **Rotation Logic** — evaluates whether a stock's thesis is breaking (upside decay, MoS drop, catalyst miss)
- **Calibration & Benchmarks** — readout vs Nifty 50, Nifty Midcap 100, Nifty Smallcap 250

### Phase 6: Reporting
- **EOD report** — portfolio summary, top movers, sector heatmap, alert flags
- **EOW report** — weekly delta, rotation candidates, calibration vs benchmarks
- **Macro report** — USD/INR, FII/DII flows, 10Y yield, Nifty PE

### Bucket A features (from ORVE Addendum)
- **Sector-relative valuation** — each stock's trailing PE compared to its sector median. Ranking table shows "Cheap" / "Dear" / "In line" badge with hover tooltip.
- **Historical valuation bands** — 5/3/1-year PE & PB min/max/median using ~1,200 weekly observations. Interactive range bar with current position marker.
- **Watchlist alert flags** — compares last two ranking runs. Surfaces MoS threshold crossings, upside swings >15pp, signal score changes.

---

## VEDA Dashboard

The VEDA tab in the nav contains 5 sub-views:

| Tab | Purpose |
|-----|---------|
| **Ranking** | Sortable table + alert panel + valuation bands |
| **Sector View** | Grouped by sector with aggregate metrics |
| **Catalysts** | Log earnings, promoter actions, regulatory events |
| **Portfolio** | Holdings with P&L, sector exposure pie |
| **Reports** | EOD, EOW, Macro snapshots |

---

## API overview (25+ endpoints under `/api/veda/`)

```
/api/veda/universe              GET|POST|DELETE  — universe CRUD
/api/veda/analyze               POST             — trigger batch analysis
/api/veda/analyze/status/{id}   GET              — poll batch progress
/api/veda/analyze/one/{ticker}  POST             — single stock analysis
/api/veda/ranking               GET              — sortable ranking table
/api/veda/ranking/sectors       GET              — sector aggregation
/api/veda/catalysts             GET|POST         — catalyst log
/api/veda/portfolio             GET              — portfolio summary
/api/veda/portfolio/holdings    POST|DELETE      — manage holdings
/api/veda/quality-gate/{t}      GET              — quality gate result
/api/veda/hunting-ground/{t}    GET              — market cap check
/api/veda/position-size         POST             — ¼-Kelly position size
/api/veda/rotation/{t}          GET              — rotation signal
/api/veda/calibration           GET              — benchmark readout
/api/veda/report/eod|eow|macro  GET              — reports
/api/veda/sector-relative       GET              — PE vs sector median
/api/veda/valuation-bands/{t}   GET              — 5yr PE/PB range
/api/veda/alerts                GET              — "what changed" panel
```

---

## Tests

```bash
cd backend && uv run pytest tests/ -q --tb=short
# 181 passed
```

22 test files covering: DCF, blend, reconciliation, volatility, indicators, liquidity,
screener, coverage, canonical fetch, ticker search, safe JSON, router, VEDA engine,
calibration, workbench, scenario view, manual entry, NSE calendar.

---

## Design principles (from ORVE Addendum — Bucket C, the "no" list)

- **No technical signal becomes an action trigger** — short-horizon predictions are noise
- **No composite score out of 10** — show component scores, never collapse them
- **No LLM arithmetic** — LLM writes narrative from computed numbers only
- **No auto-rebalancing** — rotation suggests; human decides
- **No third-party research blended** — transparency promise dies if we mix sources
- **No mobile notifications** — this is a quarterly decision engine, not a day-trading app
- **No crypto, derivatives, or macro forecasting** — Indian listed equities only
- **No gamification, leaderboards, or streaks** — investing is not a game

---

## Future work (Bucket B — for after real usage data)

- Concall transcript ingestion + management tone tracking
- Annual report deep-ingest (segment commentary, capex plans)
- Peer-group auto-construction
- Tax-aware rebalancing (STCG vs LTCG)
- Dividend yield + growth tracking
- Options-implied volatility (for F&O stocks)

---

## Files created by Manus AI (frontend redesign)

```
frontend/src/App.jsx                     — scroll effects, 8-tab nav, shader/ambient integration
frontend/src/index.css                   — 1694-line premium editorial white theme
frontend/src/components/ui/              — glass-card, dock-tabs, oracle-shader, spotlight,
                                           ambient-canvas, custom-cursor, parallax, text-reveal, gauge
frontend/src/components/Overview.jsx     — range view (renamed from Range)
frontend/src/components/Snapshot.jsx     — executive summary with signals
```

## Files created in this session (Bucket A)

```
backend/app/veda/intel.py               — sector-relative, valuation bands, watchlist alerts
frontend/src/components/veda/AlertPanel.jsx  — "what changed" panel
frontend/src/components/veda/ValuationBands.jsx — 5yr PE/PB interactive range bars
```
