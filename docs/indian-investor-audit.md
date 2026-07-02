# ORVE — Indian Investor Lens Audit

> Filed 2026-07-02 · Based on exhaustive codebase review of every backend and frontend file

---

## How This Audit Works

Three Indian investor segments evaluated:

| Segment | Portfolio | Mental Model | Key Decision Heuristic |
|---------|-----------|--------------|----------------------|
| **Small Retail** | ₹10K–₹5L | Brand trust + upside% + dividend + FII trend | "Safe hai kya? Kitna upar jayega?" |
| **HNI** | ₹5L–₹50L | PEG, ROCE, ROE, D/E, delivery volume, PCR, sector rotation | "P/E vs sector? QoQ growth? Promoter pledge?" |
| **UHNI / Family Office** | ₹50L+ | DCF assumptions, sensitivity, scenario analysis, margin of safety, tax-adjusted returns | "Moat? 10-year hold? Capital preservation?" |

---

## What Already Exists (verified from code)

| Feature | Where | Segment |
|---------|-------|---------|
| Dividend history (amounts, dates, bonus/split labels) | Fundamentals → CorporateActions | All |
| Shareholding pattern (Promoters, FII, DII, Public, Others) | Fundamentals → ShareholdingPattern | All |
| Promoter holding % with QoQ change and sparkline | ShareholdingPattern | All |
| FII/DII QoQ trend with ▲/▼ indicators | ShareholdingPattern | All |
| Market cap in crores via `fmtMoney()` | Fundamentals | All |
| Large money in lakh-crore/crore via `fmtBigMoney()` | Narrative | All |
| 52-week range bar | Watchlist → QuoteRow | Retail |
| Indian comma format (en-IN locale) | Everywhere via `fmtNum()` | All |
| P/E vs historical avg with animated bar | Fundamentals → Valuation Context | HNI+ |
| Full peer comparison table (9 metrics) | Peers.jsx | HNI+ |
| Earnings tracker (dates, beat rate, streak, analyst) | Earnings.jsx | All |
| Options chain (NSE F&O, OI, PCR, Max Pain) | Options.jsx | HNI |
| Bulk deals (NSE, client, side, quantity, price) | Fundamentals → BulkDeals | HNI |
| Quality gates with inline explanations | RankingTable | HNI+ |
| Sector vs Nifty index pulse | MacroContext | HNI+ |
| Price alerts with polling and toast | PriceAlerts.jsx | All |
| Portfolio tracker with P&L and allocation donut | Portfolio.jsx | All |
| VEDA ranking, sectors, catalysts, reports | VEDA subsystem | All |
| Technicals (RSI, MACD, Bollinger, EMA candlestick) | Technicals.jsx | HNI |
| Valuation workbench (DCF sliders, method cards, sensitivity) | Valuation.jsx | HNI+ |
| Volatility cone with probability bands | Overview.jsx | HNI+ |
| LLM narrative generation | Narrative.jsx, MacroContext.jsx | All |
| Macro indicators (NSE indices, RBI rate, commodities) | MacroContext.jsx | All |

---

## P0 — Critical Gaps

| # | Missing Feature | Where It Should Be | Current Location (if exists) |
|---|----------------|--------------------|------------------------------|
| 1 | **52-week high/low on Snapshot** | Snapshot top section | Only in Watchlist — not accessible from single-stock view (retail's #1 reference point) |
| 2 | **Promoter holding on Snapshot** | Snapshot signal board or sidebar | Buried 600 lines into Fundamentals → ShareholdingPattern (retail's #3 question) |
| 3 | **Dividend yield %** | Fundamentals metrics | Raw history exists in CorporateActions, but yield = annual dividend / price not computed |
| 4 | **Currency "INR" → "₹" in Snapshot** | Snapshot.jsx | Shows "INR 1,500" instead of "₹1,500" — 12 places to fix |
| 5 | **Market cap raw in Snapshot** | Snapshot `buildNumbers` | Shows raw number `87,23,456` instead of `₹87,234 Cr` |

---

## P1 — Missing Metrics (not shown anywhere)

| # | Metric | Why It Matters | Segment |
|---|--------|---------------|---------|
| 6 | ROCE / ROE | HNI's first screen. Backend doesn't return either. | HNI+ |
| 7 | Debt-to-Equity ratio | Key Indian value filter. Debt and Cash shown separately but no ratio. | HNI+ |
| 8 | Revenue CAGR (3yr/5yr) | Growth investors check before P/E. Not returned by backend. | HNI |
| 9 | Profit CAGR (3yr/5yr) | Same as revenue CAGR. | HNI |
| 10 | Delivery volume % | Unique Indian metric — shows conviction. Not available. | HNI |

---

## P1 — UX / Information Architecture

| # | Issue | Where | Impact |
|---|-------|-------|--------|
| 11 | ShareholdingPattern buried 600 lines deep in Fundamentals | Fundamentals.jsx:838 | Retail user never scrolls that far |
| 12 | Tab order not optimized for retail | App.jsx NAV | Workbench+Tune before Trends+Story — intimidating sliders before engaging content |
| 13 | WACC/Terminal Growth/Revenue Growth sliders exposed by default | Valuation.jsx sidebar | Retail user has no idea what these are |
| 14 | "Tune" tab name — cryptic | App.jsx NAV | Suggests the app needs tuning |
| 15 | "parkinson" estimator label shown raw | Overview.jsx:137 | Means nothing to any user |
| 16 | "1σ"/"2σ" labels — σ is statistical jargon | Overview.jsx cone + tooltip | Should say "68% range" / "95% range" |
| 17 | No tooltip (?) icons on any complex term | Everywhere | WACC, blended, volatility cone, sensitivity — all unexplained |
| 18 | Search placeholder generic | App.jsx:90 | "Search company or ticker..." → "Search NSE/BSE stocks" |
| 19 | No keyboard shortcut for search (Ctrl+K) | App.jsx | Power user expectation |
| 20 | No first-run guidance | App.jsx | User sees blank VEDA or INFY.NS with zero context |

---

## P2 — Backend

| # | Issue | Impact | Fix Priority |
|---|-------|--------|-------------|
| 21 | yfinance Indian data quality — INFY EV/EBITDA = 947x | Quarterly vs annual EBITDA mixup. Sanity clamp only in peer comparison, not in `/analyze` | High |
| 22 | Bulk deals: NSE only | BSE bulk deals (~30% of market) not covered | Medium |
| 23 | Index options not supported | Nifty/Bank Nifty options most traded in India | Medium |
| 24 | Holiday calendar: fixed dates only | Misses Muharram, Eid-ul-Fitr, Eid-ul-Adha | Low |
| 25 | Peer universe: 208 stocks | Mid/small caps have no peers in the curated list | Medium |
| 26 | Shareholding: up to 3-month lag | From screener.in scraping | Low |

---

## P3 — Polish / Delight

| # | Idea | Why It Matters |
|---|------|---------------|
| 27 | Hinglish narrative | No competitor offers this — "गुजरात में नए प्लांट से 20% revenue बढ़ने की उम्मीद" |
| 28 | FD comparison on Snapshot | "vs FD (7%): +4.2% extra" — FD is the universal Indian risk-free benchmark |
| 29 | Print/Save PDF | HNI investors share reports with CA/advisor |
| 30 | Festival season overlay | Diwali/Dhanteras buying seasons affect auto/gold/consumer stocks |
| 31 | SIP calculator | "₹10K/month SIP for 5 years → ₹8.2L" — SIP is THE Indian investment vehicle |

---

## Recommended Build Order

### Sprint 1 (this session)
1. Fix `"INR" → "₹"` in Snapshot ✓ *(done)*
2. Add promoter holding + 52W high/low + FII/DII to Snapshot *(in progress)*
3. Add dividend yield % to Fundamentals

### Sprint 2
4. Fix Snapshot market cap to crore format
5. Add tooltip (?) icons on WACC, blended, sigma, sensitivity
6. Rename Tune → Blend (merge into Workbench)
7. Relabel σ bands → "68% range" / "95% range"

### Sprint 3
8. Add ROCE/ROE to Fundamentals (needs backend)
9. Add D/E ratio
10. Add delivery volume % to Technicals (needs backend)

### Sprint 4
11. Holiday calendar completeness
12. BSE bulk deals
13. Index options support
