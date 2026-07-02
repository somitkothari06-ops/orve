# ORVE — Roadmap Addendum & Feature Scan

> Drop this in the project folder alongside `ORVE_Master_Roadmap.md`. **Do not paste this
> wholesale into Claude Code.** Part 1 is reference for when you reach Phase 5. Part 2 is a
> menu — pick items deliberately, never bulk-add.
>
> **The hard rule for using this file:** every feature added has to make the engine clearly
> better at clearing the 14–16% bar over a multi-year window. "Cool" is not a reason.
> "Sophisticated" is not a reason. "Other apps have it" is *especially* not a reason.

---

## PART 1 — What was added to Phase 5 (the teeth that make ORVE a weapon)

Three capabilities were added to the master roadmap's Phase 5 section as **hard requirements**.
They are the difference between a research tool and a portfolio weapon.

### 1.1 Quality gate — runs BEFORE valuation
Most amateur mistakes are valuing junk carefully. The gate filters first, values second.
A stock must pass all of these to enter the screened universe:
- **ROCE ≥ 15%** averaged over 5 years (3 of 5 minimum); banks substitute **ROA ≥ 1%**.
- **Debt/Equity ≤ 1.0** (banks excluded — capital-adequacy threshold instead).
- **Revenue + operating-profit CAGR positive** over 5 years.
- **Promoter pledge ≤ 10%** of promoter holding.
- **No qualified auditor opinion** in last 3 years; **no major related-party-transaction red flag**.
- **Listed ≥ 5 years** (insufficient history → "watch later" bucket, not the live universe).

Failing stocks are excluded with the reason shown. User can manually override (tagged so it's
visible later). The gate informs; the human decides.

### 1.2 Hunting ground — default ₹500–5,000 Cr market cap
Where retail research actually pays. Below ₹500 Cr the spreads + liquidity kill returns; above
₹5,000 Cr institutional coverage erases the edge. User can change the band but the default is set
here for a reason.

### 1.3 Position sizing engine — the missing teeth
A great pick at 1% doesn't move the needle; a bad pick at 30% destroys you. ORVE outputs a
suggested size per name:
- **Inputs:** margin of safety (conviction), realized volatility (risk), liquidity, current
  concentration.
- **Method:** **¼-Kelly** (full Kelly is too aggressive when estimates are imperfect).
- **Hard caps:** single position ≤ 10% of portfolio; sector ≤ 25%; minimum 2%; illiquid names ≤ 3%
  regardless of conviction.
- **Output:** suggested ₹ and % per name with reasoning visible. User accepts, edits, or rejects.
  Nothing executes — sizing is advisory.

### 1.4 Rotation logic — when to sell
The extra return over an index comes substantially from not overstaying winners.
- **≥ 90% of base-case fair value:** "thesis priced in — consider rotating."
- **≥ 110% of base-case fair value:** "trim or exit — overpaying now."
- **Quarterly re-valuation:** every holding re-run on fresh financials; if quality gate now fails
  or fair value materially dropped → "thesis broken — review immediately."
- **Rotation suggestion:** show the cheapest qualifying names in the watchlist as candidates.

### 1.5 Calibration + benchmarks (clarified)
- Quarterly readout: do high-conviction picks outperform low-conviction? Does the excluded set
  outperform the included set? After a hypothetical 15% STCG tax on turnover, still beating the index?
- Benchmark vs **bank rate, Nifty 50, and Nifty Midcap 150** — risk-adjusted (Sharpe).

The master roadmap §9 and the Phase 5 build prompt are updated to include these. Nothing new to
paste — the prompts you already have will produce these when you reach Phase 5.

---

## PART 2 — Feature scan: every idea considered, split into three buckets

A genuine deep scan. Every feature I'd considered for ORVE, classified by whether it actually
helps clear the 14–16% bar. **The "Don't add" bucket is the most valuable part of this list** —
it tells you which obvious-looking features to refuse.

---

### BUCKET A — Add now (small, high-value, fits existing phases)

These are real wins, low cost, and slot into a phase you're already building. None is a new phase.

**A1. Promoter & insider transaction log (Phase 5)**
Public BSE/NSE disclosure; legally required filings. Promoter buying = high-signal positive,
promoter selling = real red flag. Already partly in the catalyst scanner; explicitly carve it out
as its own surface because it carries more weight than other catalysts.

**A2. Pledged-share tracker (Phase 3 + Phase 5)**
Already in the quality gate as a threshold; also track *changes* in pledge over time. A rising
pledge ratio is one of the earliest warning signs of promoter financial distress. Trivial to
ingest, high signal.

**A3. Shareholding-pattern change tracker (Phase 5)**
Quarterly mandatory disclosure. Track FII / DII / promoter / retail % over time. Rising
institutional ownership in a small-cap is meaningful; falling promoter holding is a warning.
Cheap to add once the catalyst scraper exists.

**A4. Earnings-revision surprise tracker (Phase 3)**
When you ingest quarterly results, compare them to the user's (or screener's) prior estimates.
Repeated upward surprises = signal worth weighting. Repeated downward = thesis cracking. Just a
diff over already-ingested data.

**A5. Sector classification + sector-relative valuation (Phase 5)**
A PE of 25 means different things in IT vs FMCG vs banks. Show every stock's valuation *relative
to its sector's current median*, not just absolute. Already implied in the Sovrenn screen — make
it explicit. Cheap, real value.

**A6. Watchlist + alert flags (Phase 5)**
A named list of stocks the user is tracking. When any flagged condition fires (catalyst, MoS
crosses 40%, rotation trigger), surface it on next app open. No notifications, no scheduled jobs
yet — just a "what changed since you last looked" panel.

**A7. Excludable stock list / sector blocks (Phase 5)**
Some users won't touch tobacco, alcohol, defense, or specific promoter groups. A simple
exclude-list that hides those names from the screen. Two days of work, very real user value.

**A8. Currency for FII / FX context (Phase 4 or 5)**
Capture USDINR and FII flow data. For export-heavy businesses (IT, pharma) currency is a real
driver; for FII-heavy small caps, foreign flows move price. Just two more series to load.

**A9. Historical valuation bands (Phase 4)**
Show each stock's PE/PB/EV-EBITDA *over its own history* (5–10 year band). "Trading at 18x vs
own 5y median of 24x and range 14–32x" is more useful than "trading at 18x." Once you have
financials, this is one calculation.

---

### BUCKET B — Add later (real value, but cost/complexity needs deliberate yes)

These work but are big enough that you need to look at them seriously when you reach them. Don't
add them quietly under other phases. Each gets a yes/no after Phase 5 ships and you see real
behavior.

**B1. Concall transcript ingestion + management-tone tracking**
NSE publishes these for most listed companies. LLM summarisation of management discussion + a
"tone change" diff quarter-over-quarter ("less confident on margins than last quarter"). Real
information, but: high LLM cost per stock, fragile parsing, and the value depends on doing the
summarisation well. Worth it for the top 20 holdings, not the universe. Phase 6 adjacent.

**B2. Annual report deep-ingest**
Beyond what screener gives, real annual reports contain segment commentary, capex plans, related-
party detail, contingent liabilities. Ingestion is hard (PDFs are messy), LLM extraction is risky
for load-bearing numbers (you established the rule: structured code, not LLM, for figures).
Worth building for the held names; not the universe.

**B3. Peer-group auto-construction**
Right now the user defines the peer set. An automated peer constructor (same sector, similar size,
similar return profile) would speed things up. Real value but real risk of picking the wrong peers
silently — peer quality drives PE math directly. Keep manual override always.

**B4. Backtesting harness**
"If I had run ORVE's rules from 2015, what would the portfolio look like today?" This is huge,
genuinely huge, for calibration. But it's also a multi-month build done badly: survivorship bias,
look-ahead bias, transaction-cost modeling, dividend reinvestment, splits and bonuses — every one
is a way to lie to yourself. If you build it, build it ruthlessly honestly. Or don't build it and
use real paper-trading from Phase 5 onward as your evidence. I'd actually lean *don't build* and
trust the paper record — but it's defensible either way.

**B5. Risk-factor decomposition**
Decompose portfolio returns into: market, size, value, momentum, quality factors. Tells you
whether your "stock picking" is actually just a factor tilt. Sophisticated, mildly humbling, and
genuinely useful — but only meaningful once you have 2+ years of real returns. So: park it for now.

**B6. Tax-aware rebalancing**
Indian STCG (15%) vs LTCG (10% over ₹1L exemption) creates real incentive to hold > 1 year before
trimming. The rotation logic should know your *cost basis* for each holding and prefer rotation
candidates where the tax cost is lower. Real value, modest complexity. Worth doing after Phase 5
ships and you see how often rotation fires.

**B7. Dividend yield + dividend growth as a return component**
For lower-volatility holdings (PSUs, utilities, large-cap stalwarts), 4–6% dividend yield is a
meaningful chunk of total return. Track yield, payout ratio, growth in dividend per share. Worth
doing once portfolio includes any income-style names.

**B8. Sentiment-from-news (carefully)**
Not Twitter, not Reddit. Major Indian business-news headlines + management commentary tone over
time. Could flag "thesis-altering" news fast. But: noisy, easily over-weighted, and most "news"
is already in the price. Build only if a specific failure mode (you missed a real catalyst) shows
up in calibration.

**B9. Options-implied volatility for held names**
For F&O stocks, the option market prices uncertainty more accurately than realized vol. Replacing
historical vol with implied vol in the position-sizing engine would be a quiet upgrade. But: data
is fragile (NSE option chain) and most ₹500–5,000 Cr stocks don't have liquid F&O. Worth it only
if your universe drifts up-cap.

---

### BUCKET C — Don't add (the "no" list — most valuable part of this document)

These are obvious-looking features that will either eat months and pay nothing, or actively make
the engine worse. The reasons matter more than the items.

**C1. ❌ Price-trend / technical-signal prediction (RSI buys, MACD crosses, "AI predicts next week")**
This is the wall you already agreed not to climb. Short-horizon price movement is dominated by
news and order flow that don't exist at prediction time. Every backtest of "RSI < 30 = buy"
looks great in-sample and dies out-of-sample. The cone shows historical range; that's the honest
version. **No technical signal becomes an action trigger.**

**C2. ❌ A "score out of 10" or "ORVE rating" single number**
Compresses multi-dimensional reality into a number the user will treat as gospel and stop
thinking. The whole point of editable transparency is that the user sees the assumptions. A
single composite rating destroys that. Show component scores; never collapse them.

**C3. ❌ Social / community features**
Comments, shared portfolios, "what others bought," leaderboards. These exist to maximize app
engagement, not returns. They create herd behavior, which is the opposite of edge. ORVE is single-
user by design.

**C4. ❌ Real-time tick-by-tick prices and intraday charts**
You don't day-trade. Daily closes are sufficient for everything ORVE does. Real-time data is
expensive, fragile, and the existence of a flashing price tempts behavior the framework is trying
to prevent.

**C5. ❌ Auto-rebalancing / auto-rotation**
The rotation flag *suggests*; the human decides. Auto-execution removes the moment of judgment
that catches "wait, the thesis didn't actually break, the market is just being weird this week."
And legally / brokerage-wise, ORVE doesn't touch trading. Wall.

**C6. ❌ A "learn from my past trades" LLM loop**
Already a hard no in the roadmap. Single-stock outcomes are mostly noise; an LLM nudging weights
from one outcome fits noise and invents causal stories. Calibration is descriptive feedback to the
human, never a self-tuning input.

**C7. ❌ Crypto, derivatives, options strategies, futures, currency trading**
Out of scope. Different risk, different math, different psychology. ORVE is Indian listed
equities. Adding any of these is a different product wearing ORVE's clothes.

**C8. ❌ Macro forecasting (rates, GDP, inflation prediction)**
Even central banks are bad at this. ORVE uses current rates as inputs; it doesn't predict them.
"What if rates rise 100bps" is a *scenario* (Phase 4) — that's fine. A model that says "rates
will rise" is not.

**C9. ❌ Beautiful interactive dashboard with 50 widgets**
You already have the discipline of dark, data-dense, monospace screens. Don't add a "summary
dashboard" with rings and gauges and animated charts. Density wins over decoration. Every widget
the user has to learn is friction.

**C10. ❌ Mobile app, push notifications, alerts to phone**
Notifications maximize panic-trading on intraday moves. ORVE is a *quarterly* decision engine with
occasional catalyst flags. Open it when you want to think. The medium shapes the behavior; mobile
push is the wrong medium for this tool.

**C11. ❌ "AI-generated investment thesis" as a one-button feature**
LLM writing a confident-looking thesis for any stock is the most dangerous thing this tool could
do. The narrative call exists to *explain the user's own inputs*, not generate an opinion. Keep it
narrow.

**C12. ❌ Ingesting other people's research (broker targets, screener scores, third-party calls)**
Already a hard no in the data layer. Worth repeating because every few months someone says "but
their data is so good." The moment ORVE blends third-party calls with its own math, the
transparency promise dies.

**C13. ❌ Performance leaderboards / gamification / streaks**
Investing is not a game. Every game-design pattern that makes apps sticky makes investors poorer.
No streaks, no badges, no XP.

**C14. ❌ "Sentiment-based momentum" or "what's trending" lists**
Trending = retail just bought it = exit liquidity for someone smarter. The whole hunting-ground
choice (₹500–5,000 Cr, under-covered) is the opposite of this. Refuse.

**C15. ❌ Indian small-finance bank, NBFC, and PSU-bank coverage in v1**
These need specialized models (NPA quality, NIM sensitivity, sectoral concentration of loan book).
The P/B × RoE branch handles them mechanically but the *quality gate* will misclassify them. Park
them as a separate later module rather than pretending the generic engine handles them.

---

## PART 3 — How to use this list

- **Don't paste any of this into Claude Code right now.** It's a menu, not a spec.
- **Phase 3 first.** Get the data layer honest. Most Bucket A items become trivial once the data
  layer is right; trying to add them before is upside-down.
- **When you reach Phase 5,** look at Bucket A and pick **two or three** to fold in alongside the
  core capabilities. Not all nine. Two or three. The discipline matters.
- **After Phase 5 ships and you have a quarter of real (paper) usage,** look at Bucket B with that
  evidence in hand. Some of B will look essential, some pointless, and you won't know which until
  you've used the thing.
- **Bucket C is the contract with yourself.** Re-read it any time you're tempted by a shiny
  feature. The strength of the tool is what it refuses to do.

---

*To convert to PDF: drop in `~/Downloads` and run:*
`pandoc ORVE_Addendum_and_Feature_Scan.md -o ORVE_Addendum_and_Feature_Scan.pdf --pdf-engine=xelatex`
