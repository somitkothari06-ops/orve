# ORVE Data Independence Spec — Own the Pipeline, Kill the API-Key Problem

> **Executor:** an AI coding agent (may be a smaller model — every task is deliberately small, explicit, and independently testable. Do tasks IN ORDER. Never skip acceptance checks.)
> **Goal:** ORVE's data comes from our own nightly ingestion of primary public sources (NSE/BSE official files + regulatory filings), stored locally, served from our own DB. No third-party API keys, no scraping fragile website-internal endpoints on the hot path. yfinance/screener become optional fallbacks, then disappear.
> **Non-goal:** real-time intraday data. ORVE is an end-of-day valuation product. Do not build websockets, tick data, or anything real-time.

---

## 0. Architecture principle: ONE choke point

Today 13 files import yfinance directly (`api/quote.py`, `api/routes.py`, `peers/*`, `veda/*`, `earnings/tracker.py`, `macro/context.py`, `data/fetch.py`, `data/ticker_search.py`...). **Phase 1 fixes that before any pipeline work**: every data need goes through a new module `app/data/store.py` (the Data Store API). Callers never know where data came from. The store tries, in order:

1. Local DB (our ingested data) — fresh enough? serve it.
2. Fallback provider chain (existing yfinance/jugaad/screener code, wrapped) — on success, WRITE-THROUGH to local DB so the same fetch never happens twice.
3. Honest failure: return a typed `DataUnavailable(reason, source_tried, as_of_last_known)` — never a silent zero, never `None` without a reason. (This matches the existing `contract.py` philosophy — reuse its `Source`/`Verification` enums, do not invent new ones.)

This means the app works IDENTICALLY on day one of the migration, gets faster as the DB fills, and every subsequent phase only changes what's inside the store.

---

## Phase 1 — The Data Store choke point (do this first, it de-risks everything)

**Task 1.1** Create `app/data/store.py` exposing exactly these functions (match current call-site needs — inspect callers before writing signatures):
- `get_price_history(ticker, period) -> pd.DataFrame` (same columns yfinance.history() returns: Open/High/Low/Close/Volume, DatetimeIndex, tz-aware IST)
- `get_quote(ticker) -> Quote` (last close, prev close, day change; includes `as_of` and `is_delayed=True` flag)
- `get_company_info(ticker) -> CompanyInfo` (name, sector, industry, shares outstanding, market cap)
- `get_fundamentals(ticker) -> Fundamentals` (the fields `valuation/build.py` and `Fundamentals.jsx` actually consume — enumerate them by reading those files first, list them in a docstring)
- Every return carries `as_of: date` and `source: Source`.

**Task 1.2** SQLite schema (separate DB file `market_data.db`, NOT the app DB — corruption/rebuild of market data must never touch user data):
```sql
-- prices: one row per instrument per day. ISIN is the canonical key, NOT the symbol (symbols change; ISINs don't).
CREATE TABLE eod_prices (
  isin TEXT NOT NULL, trade_date TEXT NOT NULL,
  symbol TEXT NOT NULL, series TEXT NOT NULL,          -- EQ, BE, BZ, SM...
  open REAL, high REAL, low REAL, close REAL, prev_close REAL,
  volume INTEGER, turnover REAL,
  delivery_qty INTEGER, delivery_pct REAL,             -- the metric yfinance never had
  source TEXT NOT NULL, ingested_at TEXT NOT NULL,
  PRIMARY KEY (isin, trade_date)
);
CREATE TABLE symbol_map (                              -- symbol↔ISIN over time (symbols get renamed)
  symbol TEXT NOT NULL, isin TEXT NOT NULL,
  valid_from TEXT NOT NULL, valid_to TEXT,             -- NULL = current
  company_name TEXT, PRIMARY KEY (symbol, valid_from)
);
CREATE TABLE corporate_actions (                       -- needed to adjust raw prices
  isin TEXT NOT NULL, ex_date TEXT NOT NULL,
  action_type TEXT NOT NULL,                           -- SPLIT, BONUS, DIVIDEND, RIGHTS
  ratio_num REAL, ratio_den REAL, amount REAL,
  raw_text TEXT, source TEXT, PRIMARY KEY (isin, ex_date, action_type)
);
CREATE TABLE ingest_log (                              -- idempotency + observability
  job TEXT NOT NULL, target_date TEXT NOT NULL,
  status TEXT NOT NULL,                                -- SUCCESS, FAILED, EMPTY(holiday)
  rows INTEGER, error TEXT, ran_at TEXT NOT NULL,
  PRIMARY KEY (job, target_date, ran_at)
);
```

**Task 1.3** Migrate ALL 13 yfinance call sites to `store.*` calls, ONE FILE PER COMMIT, running the pytest suite after each. The store internally calls the existing `fetch.py` logic for now (pure refactor — zero behavior change). Acceptance: `grep -rln "import yfinance\|yf\.Ticker" app/ | grep -v fetch.py` returns nothing; all previously-passing tests still pass.

---

## Phase 2 — Bhavcopy ingestion (own the price layer)

**Task 2.1** Nightly ingest job `app/data/ingest/bhavcopy.py`, runnable as `python -m app.data.ingest.bhavcopy --date 2026-07-04`:
- Download NSE's official EOD file. **CRITICAL format knowledge:** NSE migrated to the **UDiFF common bhavcopy** (`BhavCopy_NSE_CM_0_0_0_YYYYMMDD_F_0000.csv.zip` from `nsearchives.nseindia.com`) in July 2024; the old `cmDDMMMYYYYbhav.csv.zip` format covers history before that. The ingester MUST support both formats (column names differ — UDiFF uses `TckrSymb`, `ISIN`, `ClsPric` etc.). Write one parser per format, normalize to the schema above.
- Also fetch the **delivery data**: in UDiFF it's in the bhavcopy (`DelvQty`/`DelvPer`); for pre-2024 history it's the separate `MTO_DDMMYYYY.DAT` file. If delivery is missing for a day, store NULL — never 0.
- Filter to series `EQ`, `BE`, and `SM`/`ST` (SME) — configurable allowlist. Ignore derivatives/other series.
- **Idempotent:** re-running for the same date replaces rows (INSERT OR REPLACE) and appends to ingest_log. Safe to run twice.
- **Holiday handling:** use the existing `nse_calendar.py`. A missing file on a known holiday → log EMPTY, exit 0. Missing on a trading day → retry 3× with backoff (30s/2m/10m), then log FAILED and exit 1. **Muhurat trading** (Diwali evening session) produces a real bhavcopy on an otherwise-holiday date — trust the file's existence over the calendar; ingest whatever exists.
- Politeness/robustness: send a browser User-Agent, timeout 60s, verify the ZIP actually contains a CSV with >1000 rows before committing the transaction (a 200-OK HTML error page inside a .zip response is a classic NSE failure mode — validate content, not status code).

**Task 2.2** BSE bhavcopy as the redundancy twin (`bsebhavcopy.py`): BSE publishes an equivalent EOD file. Ingest it into the same tables with `source='BSE'` for BSE-only listings, and use it as cross-check for dual-listed stocks: if NSE close and BSE close for the same ISIN differ by >2%, flag in ingest_log (data error or genuine arbitrage — a human looks). This is the answer to "what if NSE blocks us / changes format" — one exchange breaking doesn't blind us.

**Task 2.3** Historical backfill `--from 2018-01-01 --to today`: loop the daily ingester over the archive URLs, 1 request/2s throttle, resumable (skip dates already SUCCESS/EMPTY in ingest_log). Expect ~1,500 trading days ≈ a few hours run time and ~2–4 GB DB. Run in chunks.

**Task 2.4** Corporate-actions ingestion: NSE/BSE publish corporate-action disclosures (ex-date, purpose string like "BONUS 1:1" or "FACE VALUE SPLIT FROM RS 10 TO RS 2"). Parse `purpose` with regexes into typed actions; **anything unparseable goes into the table with `action_type='UNKNOWN'` and the raw text kept** — never silently dropped, because a missed split corrupts every chart and every technical indicator downstream.

**Task 2.5** Price adjustment layer — **the single most bug-prone piece, be paranoid:**
- Bhavcopy prices are UNADJUSTED. yfinance's `auto_adjust=True` was silently doing split/bonus adjustment for us; we must replicate it or every post-split chart shows a fake 80% crash.
- Implement `adjusted_history(isin, period)` in the store: walk corporate_actions backwards, apply cumulative factors (split ratio, bonus ratio; dividends do NOT adjust price for our purposes — match yfinance auto_adjust behavior for splits/bonuses).
- **Golden tests required:** pick 3 stocks with known recent splits/bonuses; assert the adjusted series has no single-day move >30% at the ex-date and that pre-split adjusted close ≈ post-split close × ratio. These tests are the pipeline's immune system.

**Task 2.6** Flip the store: `get_price_history`/`get_quote` now serve from local DB first (staleness threshold: last trading day per nse_calendar). Fallback chain stays wired but should log every activation — a fallback firing is now a monitoring event, not business as usual.

**Acceptance for Phase 2:** for 10 diverse tickers (large cap, small cap, recently split, recently listed, BSE-only, SME, illiquid), `store.get_price_history()` output matches yfinance within 1% on adjusted closes for the overlapping period, AND includes delivery_pct which yfinance lacks. Run the app's full technicals suite against store data — RSI/MACD values must match the QA_REPORT baselines within rounding.

---

## Phase 3 — Fundamentals from primary sources (the long game)

Scope control: **only the curated universe** (start: current VEDA universe + a config file `universe.txt` of ≤300 small/mid caps). Do NOT attempt all 5,000 listed companies.

**Task 3.1** Filings index ingester: both exchanges publish quarterly financial results as structured XBRL and PDF announcements. Nightly job pulls the announcements feed for universe companies, stores metadata (company, period, filing type, URL) in a `filings` table.

**Task 3.2** XBRL results parser, one statement type at a time, in this order: (1) quarterly P&L (revenue, EBITDA, PAT, EPS), (2) balance-sheet items from annual filings (debt, cash, equity, book value), (3) shareholding pattern filings (promoter/FII/DII % — replaces the current scrape). Each parsed number becomes a `contract.py` `Datum` with `Source.REGULATORY_FILING`, `as_of` = filing date, and the filing URL as provenance.
- **Consolidated vs standalone:** filings contain both. Store both, tag them, and default to consolidated when it exists. Getting this wrong silently halves a conglomerate's revenue — add a unit test with a known conglomerate.
- **Banks/NBFCs/insurers file a different XBRL taxonomy** (no "revenue"/"EBITDA" in the industrial sense). Detect via sector; either map their schema properly or mark the company `UNSUPPORTED_SCHEMA` and keep serving fallback data for it. Never force-fit bank numbers into industrial fields.
- **Restatements/revisions:** filings get refiled. Keep every version (period + filing_date as key); serve the latest; never UPDATE-in-place.
- Unparseable filing → `filings.status='PARSE_FAILED'` + raw file kept on disk. The existing `manual_entry.py` is the human escape hatch — surface PARSE_FAILED companies in a simple report so a human can key in the 4 numbers that matter.

**Task 3.3** Derived-metrics computer (runs after ingest): TTM aggregation from quarters (needs 4 consecutive quarters — if a quarter is missing, TTM is `None` with reason, NOT a 3-quarter sum), ROCE/ROE/D-E, revenue & profit CAGR (3y/5y), dividend yield. All tagged `Source.COMPUTED` with input lineage. This closes the audit's P1 missing-metrics list from our own pipeline.

**Task 3.4** Company master: build from exchange security lists (ISIN, symbol, name, sector/industry classification, face value, listing date). Nightly refresh; symbol changes append to symbol_map. This also replaces yfinance-based `ticker_search.py` — search our own master (fixes the `.NS`-suffix UX bug at the root: users search "TATAMOTORS", we match on our own symbols, no suffix needed).

**Acceptance for Phase 3:** for 10 universe companies, our revenue/PAT/promoter-holding match Screener.in's displayed values (manual spot check) — where they differ, the FILING is the arbiter, and a difference where we're right is a win worth noting.

---

## Phase 4 — Kill the dependencies

- Remove screener.in scraping entirely (legal exposure + competitor dependency).
- Demote yfinance to dev-only convenience or delete; remove the "Yahoo Finance" strings from UI error copy either way.
- FX rates (fetch.py uses yf for USD/INR): replace with RBI's published daily reference rate — official, free, one small ingester.
- Macro indices (Nifty etc. in `macro/context.py`): index EOD values come in the same NSE files — extend Phase 2 ingest rather than keeping a yf call.
- Ship an ops doc: how to run backfill, how to re-run a failed day, how to add a corporate action manually, where the golden tests live.

---

## Scheduling & ops (simple by design)

- One cron entry (or launchd on mac / Render cron in prod): `ingest_all --date today` at 19:30 IST (files are reliably up by ~19:00; UDiFF often earlier). A second run at 22:00 IST retries anything FAILED.
- The FastAPI app NEVER ingests inline on user requests — reads only. (Exception: write-through caching of fallback fetches.)
- `/health` extended with data freshness: `last_ingested_trade_date` — the frontend can show "Data as of 4 Jul close" globally. Provenance made visible.
- Alerting: if ingest FAILED and it's a trading day, or if last_ingested lags >1 trading day, log loudly (and later: email/telegram ping).

---

## Edge cases the executor MUST handle (checklist — each one is a test)

**Prices:** dual-format bhavcopy (pre/post July 2024) · muhurat sessions · special/half trading days · symbol renamed mid-history (join via ISIN) · relisted after suspension (price gap is REAL, don't "fix" it) · new listing (short history — technicals must degrade gracefully, already a product requirement) · SME stocks with periodic call auctions (sparse rows) · zero-volume days for illiquid names (row exists, volume 0 — legitimate) · stock hits circuit all day (O=H=L=C — legitimate) · delisted stock (stop expecting rows; don't fail the whole ingest) · corrupted/partial ZIP download (validate before commit) · NSE serving an HTML error page with HTTP 200 · date present in file ≠ date requested (validate file content date).

**Corporate actions:** split AND bonus on the same ex-date (compound the factors) · rights issues (price-relevant but ratio math differs — v1: store, flag, DON'T auto-adjust, surface a warning chip on affected charts) · buybacks (no price adjustment; ignore for adjustment purposes) · unparseable purpose strings (keep raw, mark UNKNOWN, weekly human review report) · action announced then cancelled (keep both records, latest wins).

**Fundamentals:** consolidated vs standalone · bank/NBFC taxonomy · March fiscal-year-end vs the few December-ending companies (fiscal labels via existing `canonical.py` helpers) · negative equity (ROE meaningless — None with reason, not a huge negative number) · restatements · a company that IPO'd mid-period (no 5y CAGR possible — None with reason) · numbers filed in lakhs vs crores vs rupees (XBRL declares units — TRUST THE DECLARED UNIT, convert via canonical.py, add a sanity bound: any company with parsed revenue >₹50 lakh crore or <0 is a parse bug, quarantine it).

**Sanity gates (run after every ingest, quarantine violations):** close>0 · high≥low · high≥open,close≥low · |close/prev_close − 1| > 25% without a same-day corporate action → flag · row count within 20% of previous trading day · delivery_pct ∈ [0,100].

---

## The honest section: problems we STILL have at 100% execution

You asked what goes wrong even if we do everything right. This:

1. **No real-time quotes, ever, on this path.** Live/delayed intraday data is licensed by exchanges; every legit provider pays. Our product shows last close during market hours. For a valuation tool that's philosophically fine — but users WILL ask, and the answer is either "by design" (free) or a broker API key later (~₹2k/mo — one key, for one cosmetic feature, is a very different dependency than today's).
2. **Corporate-action adjustment will bite us at least once.** Some weird rights issue or scheme of arrangement won't parse, a chart will look broken, a user will notice before we do. Mitigations above shrink the window; nothing eliminates it. Vendors are better here only because they've eaten 15 years of these bites.
3. **XBRL parsing is a permanent maintenance job, not a project.** Taxonomies get revised (new SEBI formats every few years), companies file creatively, banks are their own world. Budget: a few hours/month forever, spiking each results season. The ≤300-company universe cap is what makes this survivable — resist expanding it before the parser is battle-tested.
4. **Exchange website/format changes.** NSE has changed bhavcopy location/format multiple times (most recently the 2024 UDiFF migration) and aggressively blocks datacenter IPs on its *website* endpoints (archives are calmer but not guaranteed). One morning the download will 403 or the columns will be renamed. BSE redundancy + loud freshness alerting means we notice in hours and fix in a day — but that morning will come. This is the residual "someone else's problem" we can't remove: the data ORIGINATES with the exchanges. We've just moved from depending on 3 fragile middlemen to depending on 2 primary sources with a fallback between them — strictly better, not absolute.
5. **History quality before our backfill window.** Pre-2016 archives get spotty, old corporate actions are hard to reconstruct, delisted companies vanish (survivorship bias if we ever backtest). Scope answer: 2018+ is enough for a valuation product; don't fight this war.
6. **No estimates/consensus data.** Analyst forecasts, concall transcripts beyond what companies publish, forward P/E consensus — genuinely proprietary vendor territory. ORVE's answer is on-brand: we don't do consensus, the USER's assumptions are the forecast. But know it's a real gap vs Tickertape.
7. **Server-side scheduling on free-tier hosting.** Render free tier sleeps; a cron that must run at 19:30 IST daily needs either a paid instance, GitHub Actions cron hitting an ingest endpoint (with a shared-secret header), or ingest running on your Mac pushing the SQLite file up. Decide before Phase 2 deploys — an ingest pipeline that silently doesn't run is worse than no pipeline, because the app keeps serving confidently stale data. (The freshness banner is the backstop: staleness must be VISIBLE.)
8. **Storage/ops growth.** 2–4 GB now, growing daily, on hosts with ephemeral disks. SQLite file needs a persistent volume or nightly upload to object storage. Small problem, but unhandled it erases the whole DB on every redeploy.

Net assessment: at 100% execution you get a price/technicals layer that is genuinely AS GOOD AS paid vendors (same primary source, plus delivery %), a fundamentals layer that reaches ~90% of Screener's coverage on YOUR universe with better provenance, zero API keys, zero scrape-of-competitor risk — at the cost of ~2–4 weeks of build and a permanent few-hours-a-month gardening duty. The 10% you never get: real-time, consensus estimates, and immunity from the exchanges themselves changing things.

---

## Execution order for the agent

Phase 1 (choke point) → Phase 2.1–2.2 (daily ingest both exchanges) → 2.5 golden tests BEFORE 2.3 backfill → 2.3–2.4 → 2.6 flip → validate acceptance → Phase 3 one sub-task at a time → Phase 4 last. Commit per task, run `pytest` per commit, never combine phases in one commit. If a task is ambiguous, STOP and leave a `## Questions` note at the bottom of this file rather than guessing.
## Notes — Phase 1 completion (2026-07-06, executed by Opus)

**Status: Phase 1 (choke point) DONE. Phases 2–4 NOT started (separate batch, per runbook).**

What shipped:
- `app/data/store.py` — the single Data Store choke point. All 12 former yfinance
  call sites now import `store`; none reach the vendor directly.
- `app/data/fetch.py` — remains the sole holder of the yfinance package. Gained
  thin, session-faithful primitives: `ticker_info`, `price_history`,
  `price_and_statements`, `ticker_financials`, `ticker_balance_sheet`,
  `earnings_dates`, `analyst_data`, `actions_with_info`, `search_quotes`.
- `market_data.db` (separate from `oracle.db`) with the Task 1.2 schema
  (`eod_prices`, `symbol_map`, `corporate_actions`, `ingest_log`) plus a
  `quote_cache` used for the Phase-1 write-through demonstration.

Migration was one file per commit, `pytest` green after each (197/197 throughout).
Every replacement preserved the original call's **session choice** (curl_cffi
Chrome session vs yfinance default) via an explicit `use_session` flag, so
behaviour is a pure relocation, not a rewrite. Screener/NSE fallback logic was
left untouched in each caller (it is not the vendor and does not belong to the
choke point yet).

Gate evidence:
- **Gate 3.1** `grep -rln "import yfinance\|yf.Ticker" app/ | grep -v fetch.py` → empty. ✅
- **Gate 3.2** pytest 197/197. ✅  *(Live byte-comparison of API responses to
  Baseline v2 was NOT run here — it needs a running backend with network access
  to Yahoo, which this offline environment lacks. Numeric identity is guaranteed
  by construction: code was relocated, not changed, and the test suite is green.
  The owner should run the Baseline-v2 curl comparison once on a networked host
  before relying on this for downstream gates.)*
- **Gate 3.3** `market_data.db` schema created; write-through demonstrated —
  `store.get_quote()` on first call fetches live + writes through, on second call
  serves from the DB with an INFO log line, identical output both times. ✅

Handoff to Batch 2: Phases 2.1→2.6 (bhavcopy ingestion, corporate actions, price
adjustment, DB-first flip). The store's internals are the only thing those phases
change — no caller touches yfinance again.

## Questions
(none — Phase 1 tasks were unambiguous against the observed code.)
