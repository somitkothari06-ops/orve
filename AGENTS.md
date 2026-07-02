# ORVE / ORACLE — Session Memory

## Project Overview
**ORVE** (Oracle Research & Valuation Engine) — a deterministic Indian equities research terminal. Backend: FastAPI + SQLite + yfinance. Frontend: React 19 + Vite 8 + Tailwind CSS 4 + Framer Motion + Recharts.

Two modes:
- **ORACLE** — Single-stock deep-dive (valuation, fundamentals, technicals, narrative)
- **VEDA** — Multi-stock research dashboard (universe, ranking, portfolio, catalysts, reports)

---
## Frontend Architecture

### Component Tree (App.jsx)
```
App.jsx (top nav + frosted dock + AnimatePresence)
├── SearchBar (ticker autocomplete → loadTicker)
├── MarketBanner (top bar with market data)
├── StockHeader (ticker, company name, price)
└── Workspace (conditional render via AnimatePresence)
    ├── loading → loading-state
    ├── error → error-state + retry
    ├── Snapshot (valuation spectrum, signals, cone, rationale, story, terminal feed)
    ├── Range/Overview (recharts cone chart, blended + dcf + multiples bars)
    ├── Fundamentals (metric cards grid + footer)
    ├── Workbench/Valuation (sliders, primary/cross-check cards, sensitivity tornado)
    ├── Tune/Weights (dcf/multiples weight sliders)
    ├── Trends/Technicals (SVG price chart, RSI, MACD, Bollinger, alerts)
    ├── Story/Narrative (LLM narrative generate button + markdown display)
    └── VEDA (multi-tab dashboard)
        ├── Ranking → AddToUniverse + AlertPanel + RankingTable + ValuationBands
        ├── Sector View → SectorView
        ├── Catalysts → CatalystLog
        ├── Portfolio → PortfolioSummary
        └── Reports → Reports
```

### All Components (frontend/src/components/)
- **Snapshot.jsx** — Executive summary: valuation spectrum bar, 3-signal board (Value, Quality, Risk), investment rationale, volatility cone SVG, story/guard display, signal terminal feed
- **Overview.jsx** — Recharts cone chart, valuation range bars (dcf, multiples, blended)
- **Fundamentals.jsx** — Metric cards grid (PE, EPS, book value, market cap, debt, cash, EBITDA), financial health bars, valuation context
- **Valuation.jsx** — Assumption sliders (WACC, terminal growth, revenue growth, operating margin), primary + cross-check method cards, cross-check comparison, margin of safety, sensitivity tornado bars
- **Weights.jsx** — DCF/multiples blend weight sliders with CountUp
- **Technicals.jsx** — SVG price chart with EMA 20/50, Bollinger bands, candlesticks, RSI panel, MACD panel, alerts sidebar
- **Narrative.jsx** — LLM narrative on-demand with loading skeleton, markdown rendering, guard badge
- **VEDA.jsx** — Tab shell: Ranking, Sector View, Catalysts, Portfolio, Reports
- **veda/AddToUniverse.jsx** — Autocomplete search to add stocks to VEDA universe
- **veda/RankingTable.jsx** — Hero metrics bar, ranking table (rank, ticker, gates, score, valuation band, YTD), CSV export, skew chart, heatmap
- **veda/SectorView.jsx** — Sector aggregation cards
- **veda/CatalystLog.jsx** — Catalyst event timeline
- **veda/PortfolioSummary.jsx** — Summary stats, position cards with bars, position sizing, sector exposure grid
- **veda/Reports.jsx** — EOD/EOW/Macro report generators

### UI Components (components/ui/)
- GlassCard, dock-tabs, gauge, oracle-shader (mesh gradient background), ambient-canvas (particles), spotlight, custom-cursor, parallax, text-reveal

---
## Design System (Obsidian Elite Dark Theme)

```css
/* Surfaces */
--bg: #141313           --bg-deep: #111010     --bg-elev: #1c1b1b
--panel: #1c1b1b        --panel-2: #232222     --panel-hover: #2a2929
--card-bg: #1c1b1b

/* Borders */
--line: rgba(255,255,255,0.05)       --line-soft: rgba(255,255,255,0.03)
--line-strong: rgba(255,255,255,0.12)

/* Text */
--ink: #e5e2e1          --ink-2: #a09c9a     --ink-3: #7a7776     --ink-4: #636565
--accent: #ffffff

/* Semantics */
--up: #47e266           --up-dim: rgba(71,226,102,0.08)
--down: #ffb4ab         --down-dim: rgba(255,180,171,0.08)
--flat: #636565         --silver: #8e9192    --silver-dim: rgba(142,145,146,0.12)
--warn: #e5c07b

/* Typography */
--serif: Newsreader     --mono: JetBrains Mono     --sans: Inter
```

---
## Navigation (Bottom Dock)
8 tabs: Snapshot, Range, Fundamentals, Workbench, Tune, Trends, Story, VEDA

---
## Backend API — Critical Data Shapes

### GET /valuation/{ticker} (Workbench)
Returns (from `build_workbench` in `orchestrate.py:263`):
```python
{
    "ticker": str,
    "company_name": str,
    "currency": str,
    "current_price": float | None,
    "confidence": float,
    "coverage": dict,       # data provenance report
    "router": dict,          # { archetype, primary_method, cross_check_method, gates, ... }
    "net_debt": dict,        # { with_leases: float }
    "primary": dict | None,  # MethodResult: { method, label, applicable, per_share: {bear,base,bull}, assumptions, detail }
    "cross_check": dict | None,  # same shape as primary, or None for reverse_dcf
    "cross_check_comparison": dict,  # { status: "agree"|"diverge"|..., note, gap_pct, ... }
    "margin_of_safety": dict | None,  # { discount_pct, flagged, threshold_pct, note }
    "sensitivity": dict | None,  # { base, rows: [{ param, low_output, high_output, swing, low_input, high_input }] }
    "reconciliations": list[dict],
    "dataset": dict,
    "manual_entries": dict,
}
```

**IMPORTANT**: No `dcf.fair_value`, no `multiples.pe_peer`. Primary method is always `primary.per_share.base`. Cross-check is `cross_check.per_share.base`. Method is determined by router (archetype-based).

### Assumptions Format (for POST /valuation)
Must be nested under method name:
```python
{ "dcf": { "wacc": 0.11, "terminal_growth_rate": 0.04, "revenue_growth_rate": 0.10, "operating_margin": 0.25 } }
```
NOT flat: `{ "wacc": 0.11, ... }` — those are ignored by the engine.

### POST /valuation (recompute)
Body: `{ "ticker": str, "assumptions": dict }` — assumptions must be nested.

### POST /valuation/{ticker}/assumptions (save)
Body: `ValuationRequest` — stores `assumptions` dict as-is.

### GET /search
Returns `{ "results": [{ symbol, name, exchange, type }] }` — max 8 entries.

### GET /analyze (ORACLE core — used by Snapshot, Overview, Fundamentals, Technicals)
Returns:
```python
{
    "ticker", "company_name", "currency", "current_price",
    "blended": { "base", "bear", "bull", "upside_pct_base", "margin_of_safety_pct", "margin_of_safety_flag" },
    "dcf": { "bear": { "intrinsic_value_per_share", ... }, "base": { ... }, "bull": { ... } },
    "multiples": { "pe_current", "pe_historical_avg", "ev_ebitda_current", "pb_current", "pb_historical_avg", "implied_value_per_share" },
    "signals": [{ "name", "value", "status" }],  # status: "green"|"neutral"|"red"
    "volatility_cone": { "annualized_volatility", "bands": [{ "horizon_days", "lower_1sigma", "upper_1sigma", "lower_2sigma", "upper_2sigma" }], "support_level", "resistance_level" },
    "fundamentals": { "trailing_pe", "trailing_eps", "book_value", "market_cap", "shares_outstanding", "total_debt", "total_cash", "ebitda" },
    "liquidity": { "avg_volume_30d", ... },
    "calibration": { "dcf_accuracy", "multiples_accuracy" }
}
```

### VEDA API
- GET `/veda/universe` → `{ stocks: [{ ticker, company_name, sector, notes }] }`
- POST `/veda/universe` → query params: `ticker`, `company_name`, `sector`, `notes`
- GET `/veda/ranking` → `{ stocks: [{ ticker, company_name, sector, screen_score, upside_pct, ytd_return, valuation_band, quality_gates }], run_id }`
- GET `/veda/portfolio` → `{ holdings: [{ ticker, shares, avg_cost, current_price, current_value, total_cost, unrealised_pnl, unrealised_pnl_pct, upside_pct, sector, signal_score }], total_value, total_cost, unrealised_pnl, sector_exposure }`
  - Note: uses BRITISH spelling `unrealised_pnl` (not `unrealized_pl`), key is `avg_cost` (not `avg_cost_per_share`)

---
## Bugs Fixed This Session

### Mock Data Removed
- Snapshot.jsx: 8 fake terminal feed entries, hardcoded Momentum signal chip
- Fundamentals.jsx: Entire fake Data Provenance sidebar (processing log, hash, integrity bar)

### Critical Backend-Data Mismatches
- Valuation.jsx was reading non-existent keys (`wb.dcf?.fair_value`, `wb.multiples?.pe_peer`). Rewrote to use `wb.primary.per_share.base`, `wb.cross_check.per_share.base`
- Valuation sliders sent FLAT assumptions → backend ignored them. Now nested under method name: `{ dcf: { wacc: ..., ... } }`
- Sensitivity tornado: backend returns `{ base, rows: [{ param, low_output, high_output, swing }] }` not `[{ label, positive_impact, negative_impact }]`
- Portfolio P&L: `unrealized_pl` vs `unrealised_pnl` (British spelling mismatch)
- Portfolio cost: `avg_cost_per_share` vs `avg_cost`
- `pct_of_portfolio` not returned by backend — computed in frontend

### VEDA Flow Fixes
- AddToUniverse was orphaned (never imported/rendered in VEDA.jsx) — added to ranking tab
- After adding to universe, RankingTable now re-mounts via `key={refreshKey}`
- VEDA tab was blocked by `data &&` guard in App.jsx — removed

### User Isolation for VEDA Universe
- **Backend**: Added `User` model (`orve_user` table) and composite PK `(user_id, ticker)` on `VedaUniverseStock`. All universe endpoints now accept `user_id` query param (default: `"default"`). Old single-PK table auto-migrated on startup (dropped + recreated).
- **Frontend**: UUID generated on first VEDA visit via `crypto.randomUUID()`, stored in `localStorage("orve_user_id")`. Passed through `VEDA.jsx` → `AddToUniverse` + `RankingTable` → `api.js` → all universe API calls.
- **Remove button**: Already existed in `RankingTable.jsx` (X icon per row, `handleRemoveFromUniverse`), now wired with `userId`.
- Each user starts with an empty universe — no shared state.

### Minor Fixes
- Export CSV button was no-op — now generates CSV
- Create Custom View button was no-op — removed
- System Status card was hardcoded — removed
- Save Assumptions silent failure — added catch block
- PortfolioSummary colors hardcoded — replaced with CSS vars
- Technicals confidence fallback 65 → null
- Narrative button #1a1305 → var(--ink)
- Technicals signal chip colors: `signal.direction` → `signal.status` (backend field name mismatch, all chips were stuck gray)

### LLM Narrative Improvements
- System prompt rewritten: "financial writing assistant" → "senior equity research analyst at a top-tier firm"
- Better structure: Business & Economics, Competitive Position, Risk & Reward, What to Watch
- Temperature 0.2 → 0.3 for more natural prose
- Max tokens 1200 → 1500
- `buildNumbers()` expanded from 7 fields to 26 fields (financials, signals, volatility, support/resistance, multiples, etc.)

---
## Build & Run
- Frontend dev: `npm run dev` in `oracle/frontend/` (port 3000)
- Backend: `uvicorn app.main:app --reload` in `oracle/backend/` (port 8000)
- Vite proxies `/api` → `:8000` (vite.config.js)
- Tests: `pytest` in `oracle/backend/`
- Build: `npm run build` in `oracle/frontend/`

### Bugs Fixed (Claude Code session 2026-06-30)
- Snapshot cone caption: `?? 0` fallback for null annualized_volatility → showed "0%". Fixed to show "N/A" when null
- Snapshot terminal feed: fake computed timestamps ("09:15", "09:32"...) → replaced with sequential row numbers (#01, #02...)
- PortfolioSummary: bare `₹` in JSX text (not inside `{}`) showed literal `₹` string → replaced with `₹` literal
- Reports.jsx: `₹{value || "—"}` showed `₹—` when no data → fixed to `{value != null ? \`₹${value}\` : "—"}`
- VEDA sector aggregation crash: `sector_aggregation()` called `get_ranking()` directly, so `min_upside` defaulted to FastAPI `Query(None)` FieldInfo object instead of `None` → now passes explicit `min_upside=None`
- Deleted dead files: `Term.jsx`, `ValueMeter.jsx` (not imported anywhere)
- `--warn` CSS token was `#c61818` (red) → fixed to `#e8b258` (amber)
- `onOpenChange` metric-pill fade lost in OpenCode rewrite → re-applied
- `annualized_volatility` NaN → null (SafeJSONResponse) crash in MarketBanner → null guard
- `current_price` null crash in StockHeader `.toLocaleString()` → null guard
- `sqlite3.IntegrityError: NOT NULL` in cone_observation insert → NaN guard in calibration.py

---
### Landing Page Bug Fixes (Current Session)
- NewCoin centering: bounding box computed BEFORE rotation — geometry center shifted after `rotation.x = -PI/2`. Fixed by applying scale + rotation first, then recomputing bounding box and centering
- Fountain timer scroll-desync: `fountainTimeRef` delta-accumulated regardless of scroll position → coin/camera didn't respond to scroll. Fixed: use `fountainT * T_FINALE` (scroll-based) when `lastUserScroll` was recent (<200ms), delta-time otherwise
- Fountain camera absolute positions (soar/wind-up): camera used hardcoded [x,y,z] instead of following `coinPos`. Fixed: all fountain sub-phase cameras now relative to `coinPos`, spring-smoothed
- Stop pauses triggered on manual scroll: when auto-scroll resumed after user scroll to a stop position, `stopEnterTime` caused 2.8s pause. Fixed: added `stopAutoReached` flag — only set true when auto-scroll (`autoActive.current`) naturally enters a stop; reset on user scroll; pause only when `stopAutoReached`
- Hook return changed from `ref` to `{ progress, lastUserScroll, autoActive }` — Landing.jsx and LiveScene updated
- Splash/reveal state triggers rewritten: splash active based on timer threshold (follower not one-shot); reveal one-shot via `revealedRef` (sign-in stays visible once triggered)
- Coin ground height: added `GROUND_Y = 0.06` (path surface height). All `coinY = COIN_RADIUS` replaced with `COIN_RADIUS + GROUND_Y` — fixes coin clipping 6cm into path surface
- Drop camera: removed slow `easeInOut(dropT)` interpolation — now directly targets follow position behind coin with stiffer spring (10/6). Camera stays with coin through the entire fall
- Stop pause skip on auto-resume: added `autoResumeTime` + 500ms grace window. When auto-scroll resumes after user scroll, stop pauses are skipped for 500ms — allows smooth passage through any stop zone the user scrolled to. Only pauses on naturally-encountered stops during sustained auto-scroll
- Fountain exclusion: all 10 object exclusion zones (trees, rocks, lamps, benches, bushes, flowers, small fountains) referenced old fountain center `[0,0,-48]` → updated to `[0,0,-56]`

---
## Landing Page Architecture (ovre-landing/)

### Stack
- **Vite 8** + React 19 + Three.js + @react-three/fiber + @react-three/drei
- **No Tailwind on landing page** — plain CSS + inline styles
- Built in a git worktree: `.claude/worktrees/intelligent-neumann-14e3ce/ovre-landing/`

### Key File Map
```
src/
├── pages/Landing.jsx            — Top-level: Canvas, Nav, ChapterOverlay, scroll spacer
├── hooks/useScrollProgress.js   — Auto/manual scroll loop, stop pauses, RAF management
├── three/
│   ├── CinematicScene.jsx       — Main scene: coin position, camera, fountain finale, splash, sign-in
│   ├── Coin.jsx                 — Procedural 10-rupee coin (bimetallic, canvas textures)
│   ├── NewCoin.jsx              — GLTF coin loader (falls back to Coin on error)
│   ├── PathSystem.js            — WAYPOINTS, pathCurve, getScrollState(), COIN_RADIUS
│   ├── ParkEnvironment.jsx      — Ground, path, trees, rocks, benches, gazebo, grass, flowers
│   ├── GrassSystem.jsx          — Animated grass blades with path/fountain exclusions
│   ├── FountainModel.jsx        — FBX fountain loader (falls back to procedural)
│   ├── SplashSystem.jsx         — Water burst+drip particles on coin entry
│   ├── CloudSystem.jsx          — Scrolling clouds
│   ├── BirdSystem.jsx           — Animated bird flocks
│   └── FireflySystem.jsx        — Glowing fireflies
├── components/ChapterOverlay.jsx — Text cards overlaid at each stop
└── public/models/
    ├── coin/model.gltf          — GLTF coin model (6 flat card faces, bimetallic texture)
    └── fountain/fontana.fbx     — FBX fountain model + texture
```

### Scroll System (useScrollProgress.js)
- Single `useEffect` with `window.addEventListener('scroll', onScroll, { passive: true })`
- `onScroll`: sets `progress.current = window.scrollY / (docHeight - winHeight)`, records `lastUserScroll.current`, restarts RAF if stopped
- `tick()`: RAF loop that advances `progress.current += 0.0012` when user isn't scrolling
- 200ms guard: `now - lastUserScroll.current < 200` → skip auto-advance
- **Stop pauses**: When auto-scroll naturally enters a stop zone (autoActive.current && just entered), pause for 2800ms. Skip if user recently scrolled there (autoResumeTime + 500ms grace window)
- Exports `{ progress, lastUserScroll, autoActive }` as refs — consumed by CinematicScene for fountain scroll-decoupled timing

### Path & Progress Mapping (PathSystem.js)
- `PATH_WAYPOINTS`: 14 CatmullRom3 points defining the park path
- `pathCurve`: CatmullRomCurve3 with tension 0.5
- `getScrollState(p)`: Maps progress `p` (0→1) to phases:
  - 0.00–0.08: opening (coin hovers at [0,22,10])
  - 0.08–0.25: drop (coin falls from sky)
  - 0.25–0.34: rolling → Feature 1
  - 0.34–0.42: stop ch1
  - 0.42–0.50: rolling → Feature 2
  - ... (5 stops total)
  - 0.95–0.97: rolling → fountain
  - 0.97–1.00: fountain (12s cinematic finale)
- Returns `{ phase, pathT, dropT, fountainT }`
- `FEATURE_STOPS`: 5 stops at specific pathT values (0.22, 0.36, 0.50, 0.64, 0.88)
- `COIN_RADIUS = 0.65` (visual radius after parent group scale)
- `buildPathGeometry()`: Generates a 3.6-unit-wide path ribbon at y=0.06

### Coin (CinematicScene.jsx)
- **Group hierarchy**: `<group ref={coinGroupRef} rotation={[0,0,PI/2]} scale={COIN_RADIUS}>` → `<NewCoin />` + `<pointLight>`
- **Position**: `coinGroupRef.position.set(coinX, coinY, coinZ)` every frame via useFrame
- **Default ground**: `coinY = COIN_RADIUS + GROUND_Y` (0.65 + 0.06 = 0.71) — sits atop path surface
- **Rolling physics**: Path-curvature banking (max 8°), terrain micro-bumps, roll via quaternion slerp
- **Drop**: `OPEN_HEIGHT * (1 - easeInCubic(dropT))`, clamped at `COIN_RADIUS + GROUND_Y`
- **Fountain**: 6 sub-phases — ascend, soar, wind-up, dive, sink, dissolve
- **Rotation**: Quaternion-based rolling (opening/drop use Euler `.rotation.set`)

### Camera (CinematicScene.jsx useFrame)
- **Spring physics**: `vecSpring()` with per-phase stiffness/damping (opening: 10/6.3, drop: 10/6, rolling: 6/5, stop: 6/5)
- Two spring systems: `camSpringPos` (camera position) and `lookSpringPos` (look-at target)
- **Opening**: Fixed [0, 22.4, 12.8], looking at [0, 22, 10]
- **Drop**: Directly follows `coinPos + [1.5, 6, 12]` — no slow interpolation (was bug: slow easeInOut caused camera to lag, fixed by removing interpolation and using stiffer spring)
- **Rolling/stop**: Camera behind coin (`tangent.negate() * camBack + [1.5, camY, 0]`), looks at coin slightly above center
- **Fountain**: Camera follows coin in ascend/dive; relative offsets in soar/wind-up (was bug: absolute positions didn't track coin during scroll); fixed position at splash (shows water surface)

### Fountain Finale (CinematicScene.jsx)
- Timeline (12 seconds, `T_FINALE`):
  - 0–2s: ascend from path end to apex [0,14,-49]
  - 2–3.5s: soar (hover with gentle bob)
  - 3.5–4.5s: wind-up (tremble)
  - 4.5–6s: dive to water at [0,10.5,-56]
  - 6–6.45s: dissolve (opacity 1→0)
  - 6.45–7.5s: splash
  - 7.5–9.5s: drip
  - 9.5+ : reveal sign-in panel
- **Timer**: Hybrid scroll/time — when `lastUserScroll` is recent (<200ms), uses `fountainT * T_FINALE` (scroll-driven); otherwise delta-accumulated (real-time). This lets user scrub the fountain timeline via scroll while keeping cinematic timing during auto-play
- **Splash**: `active={splashActive}` computed from timer threshold — SplashSystem runs its own internal timer (3.5s burst+drip cycle)
- **Reveal**: One-shot — onReveal fires once via `revealedRef`, sign-in persists
- **Sign-in panel**: `<Html position={[0, 10.5+1.5, -56]}>` — 3D-positioned HTML overlay with two white buttons (Sign In, Free Demo)

### Park Environment (ParkEnvironment.jsx)
- **Ground**: 140×140 plane at y=0
- **Path**: Ribbon at y=0.06, width 3.6, concrete texture
- **Trees**: 60 field trees + boundary trees (110 around perimeter at z=±69). 7 color variants (forest green, emerald, lime, red, orange, gold, sakura pink). Tree exclusion: `nearPath(x,z,4.5)` + circle at `[0,0,-56]` radius 7 (was at `[0,0,-48]` before fountain move)
- **Grass**: GrassField with blade height 0.72, random scale 0.70–1.55, exclusion at `[0,0,-56] radius 10`
- **All object exclusion zones**: Centered at `[0,0,-56]` with varying radii (trees 7, boundary trees 10, lamps 5, benches 5, bushes 4.5, flowers 4.5, small fountains 6)
- **Main fountain**: FBX model at `[0,0,-56]`, auto-scaled to ~4.5x, water surface at ~85% height (ENTRY_HEIGHT=10.5)
- **Small fountains**: 7 scattered park fountains (scale 0.3–0.5), connected to path via branch curves (grass cleared along them)
- **Other objects**: 40 rocks, 12 hedges, 14 lamps, 6 benches, 1 gazebo at chapter 3, picnic sets, flower patches, fireflies

### ParkEnvironment Data Flow
1. Module-level IIFEs generate object arrays at import time (TREES, ROCKS, etc.)
2. React component renders them declaratively
3. Everything is deterministic per session (Math.random at import) — objects are fixed once generated
4. GrassField uses branch curves + exclusion circles to avoid growing on paths/in fountains

### Critical Lessons Learned
1. **Fountain timer must be hybrid**: Pure delta-accumulated timer ignores scroll position → coin doesn't respond to scroll. Pure scroll-driven makes cinematic finale play at 30x speed. Solution: scroll-based when `lastUserScroll < 200ms`, delta-time otherwise.
2. **Camera must follow coin, not absolute positions**: All fountain sub-phase camera positions must be relative to `coinPos`. Absolute camera positions cause jarring jumps when scroll desyncs the timer.
3. **Stop pauses need auto-resume grace window**: When auto-scroll resumes after a user scroll into a stop zone, `stopAutoReached` immediately re-sets → 2.8s pause wrongly triggers. Solution: skip pauses for 500ms after auto-resume.
4. **Coin center must account for path surface**: `COIN_RADIUS` alone puts coin bottom at y=0, but path is at y=0.06 → 6cm clipping. Always add `GROUND_Y`.
5. **Object exclusion zones must track object moves**: If you move a large object (fountain), ALL exclusion zones in the generation functions must be updated — trees, rocks, lamps, benches, bushes, flowers, small fountains, grass.
6. **GLTF centering order**: Scale and rotate FIRST, THEN compute bounding box and center. Centering before rotation leaves the geometry center misaligned because the rotation transforms coordinate axes.
7. **Spring camera parameters**: Stiff 10/damping 6 for fast-following (drop phase); softer 6/5 for smooth cinematic tracking (rolling/fountain). Weak springs cause camera to lose the coin during fast movement.
8. **Auto-scroll RAF loop management**: Loop stops at p>=1 (`autoRAF.current = null`). Must restart on any scroll event (`if (!autoRAF.current) autoRAF.current = requestAnimationFrame(tick)`) or the page freezes when scrolling back from end.
9. **Material opacity across phases**: Coin opacity set to transparent during fountain dissolve. Must reset on phase exit or coin stays invisible after scroll-back. Use `children.forEach(child => { child.material.transparent = false; child.material.opacity = 1 })` on rolling/stop phase entry.

---
## Bugs Fixed (Session 2026-07-02 — Indian Investor Audit Sprint)

### P0 Gaps
- **Market cap on Snapshot**: Raw `₹87,23,45,67,890` → `₹87,234 Cr` via `fmtCrore()` in `Snapshot.jsx:55`

### P1 UX Fixes
- **ShareholdingPattern moved up**: Promoter/FII/DII section now renders right after Financial Health in `Fundamentals.jsx` (was 600 lines deep)
- **Tab reorder**: Dock order → Snapshot, Range, Fundamentals, Trends, Story, Workbench, Blend, VEDA (retail-facing tabs first)
- **Tune → Blend**: Renamed cryptic "Tune" to "Blend" in `App.jsx:33` (key + render switch updated)
- **Sigma labels removed**: `+2σ`/`+1σ` → `+95%`/`+68%` in Snapshot cone SVG; `(1σ)`/`(2σ)` removed from Overview tooltips and legend
- **"parkinson" → "Parkinson"**: Capitalized estimator label in `Overview.jsx:137`
- **Search placeholder**: `"Search company or ticker..."` → `"Search NSE/BSE stocks..."` in `App.jsx:90`
- **WACC sliders default-collapsed**: Assumptions panel starts collapsed with toggle chevron; shows hint text when closed
- **Tooltip ⓘ icons**: Added `title` hints on WACC, Terminal Growth, Revenue Growth, Operating Margin sliders

### P2 Backend Fix
- **EV/EBITDA sanity clamp**: Added `0-200` range clamp in both `multiples.py:53` (for `/analyze` endpoint) and `orchestrate.py:55` (for valuation workbench). Also clamped P/E > 500 and negative P/B to None. Fixes the INFY 947x bug.

### P1 Metric Additions (real data from yfinance, no hallucination)
- **ROE** in `/analyze` response: `stock.info.get("returnOnEquity")` — yfinance already fetched it, just wasn't returned. Added to `fundamentals` dict.
- **D/E ratio** in `/analyze` response: `stock.info.get("debtToEquity")` — same, available but unread.
- **Earnings growth** in `/analyze` response: `stock.info.get("earningsGrowth")` — yfinance provides a forward-looking estimate.
- **Revenue CAGR (3yr)** in `/analyze` response: Computed from `stock.financials` DataFrame using `_cagr()` helper — reads "Total Revenue" row, oldest vs newest value, annualised.
- **Earnings CAGR (3yr)** in `/analyze` response: Same `_cagr()` helper on "Net Income" row.
- **All five shown in Fundamentals tab**: Added metric cards for ROE, D/E, Revenue CAGR, Earnings CAGR in the grid.

### P2 Holiday Calendar Fix
- **18 real NSE holidays for 2026** in `nse_calendar.py`: Replaced 4 fixed dates + unused months with actual dates for Holi, Good Friday, Ram Navami, Ganesh Chaturthi, Dussehra, Diwali (2 days), Bakri Id, Guru Nanak Jayanti, etc. Removed the dead `_MOVABLE_HOLIDAY_MONTHS` constant.

---
## Known Issues
1. Backend yfinance data may fail for some tickers (no data, delisted, etc.) — error state shown
2. LLM narrative requires LLM provider configured (OpenAI key) — falls back gracefully
3. Batch analysis in VEDA polls progress — long-running for many stocks
4. No loading state for stock search autocomplete (AddToUniverse shows "…" on the Add button)
5. Portfolio form (add holding) has no validation feedback
6. VEDA Alerts panel calls backend but no polling/refresh mechanism
7. ValuationBands component may show empty state if no bands data
8. SectorView shows aggregation but no drill-down to individual stocks
