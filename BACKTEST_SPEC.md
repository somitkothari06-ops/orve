# ORVE Historical Backtest Spec — Does the Score Actually Work?

> **Executor:** AI coding agent.
> **PREREQUISITE — HARD GATE:** Do NOT start this spec until DATA_INDEPENDENCE_SPEC.md Phases 2 AND 3 are complete (historical bhavcopy backfilled ≥ 3 years; fundamentals stored with filing dates). Running this on present-day fundamentals produces look-ahead-biased garbage that looks like success. If the prerequisite isn't met, stop and say so.
> **Goal:** Measure whether ORVE's ratings had predictive signal over the past ~3 years, honestly enough that a bad result is believed and a good result is defensible.
> **This is research code:** lives in `oracle/backtest/` (new top-level dir), imports from `app/`, never imported BY `app/`. It must not touch user data, the API, or the frontend. Output is data + a report, not a feature.

---

## 1. The three biases this spec exists to prevent

Every design rule below traces to one of these. Do not "simplify" a rule without checking which bias it guards.

- **Look-ahead:** scoring date T may use ONLY information published before T (filings by filing_date, prices by trade_date). Today's knowledge must never leak into yesterday's score.
- **Survivorship:** the universe at date T = stocks trading AT date T (from that quarter's bhavcopy), including ones that later crashed or delisted. Never derive the historical universe from today's list.
- **Benchmark/cherry-pick:** results are cross-sectional (quintile vs quintile) and benchmark-relative (vs Nifty Smallcap 250 TRI or closest reconstructable proxy). Never report absolute returns of the top bucket alone.

## 2. Point-in-time (PIT) engine

**Task 2.1** `backtest/pit.py` — a PIT data view: `as_of(date)` returns an object exposing the same interfaces as `app/data/store.py`, but filtered: prices ≤ date; each fundamental = the latest value whose `filing_date` ≤ date (NOT period end — results for Q4 FY24 are only knowable after they were FILED in ~May 2024). If a fundamental has no filing before T, it is missing-with-reason (the scorer must degrade exactly as it does live for missing data).

**Task 2.2** Scoring harness: run the ORVE scoring pipeline (`intelligence/score.py` + valuation) against the PIT view for a given (ticker, date). Constraint: do this by injection/monkeypatching of the store, NOT by forking the scoring code — a forked scorer silently drifts from production and invalidates the whole exercise. If the pipeline has hard dependencies that can't be PIT-fed (e.g. LLM narrative), stub them out — narrative does not affect the score.

Practical compromise (allowed, must be logged): if some inputs simply don't exist historically (e.g. shareholding before our filings coverage starts), the scorer runs with them missing — same as a live stock with missing data. Record per-date input-coverage % in results; interpret early quarters with low coverage cautiously.

## 3. Backtest protocol

**Task 3.1** Universe snapshots: for each quarter-end from ~12 quarters ago to now, build the universe from that date's bhavcopy: all EQ-series stocks with market cap in the product's band (₹500–₹5,000 Cr, computed with THAT date's price and shares outstanding as-then-known), minimum liquidity filter (median daily turnover > ₹25L over trailing quarter — else scores are untradeable theory). Log universe size per quarter (expect a few hundred).

**Task 3.2** Walk-forward loop: at each quarter-end T: score every universe stock with `as_of(T)` → rank by ORVE score → split into quintiles Q1(best)…Q5(worst) → compute each stock's total return T → T+1 quarter (bhavcopy closes, adjusted via the corporate-actions layer; include dividends if available, else note their absence). A stock that delists/suspends mid-quarter: use last traded price, and ALSO run a stress variant marking it −100%; report both.

**Task 3.3** Aggregate: per-quarter and full-period — mean & median return per quintile, Q1−Q5 spread, hit rate (% of quarters Q1 beats Q5), each quintile vs benchmark, max drawdown of Q1. Repeat the whole analysis for score COMPONENTS separately (valuation discount alone, quality pillar alone, technicals alone) — this tells us which pillar carries the signal and feeds blend-weight tuning (`intelligence/weight_backtest.py`).

**Task 3.4** Robustness checks (all mandatory, all reported):
- Deciles as well as quintiles (is the relationship monotonic or just top-vs-bottom?)
- Skip-a-quarter variant (score at T, hold T+1→T+2) — kills short-term momentum contamination
- Sector-neutral variant (rank within sector) — is the "signal" just one sector's bull run?
- Random-score placebo: same protocol with random ranks, 100 trials — the real spread must sit outside the placebo distribution (rough p-value). If it doesn't, say so plainly.

## 4. Outputs

- `backtest/results/` — per-quarter CSVs (every stock, score, quintile, forward return) + a summary JSON. Reproducible: a `run_all.py` that regenerates everything from the DB.
- `BACKTEST_REPORT.md` — the writeup: methodology (one paragraph per bias and how it was handled), universe stats, the quintile table, component analysis, robustness results, input-coverage caveats, and a plain-language verdict written to be believed by a skeptic. Include the ugly parts: worst quarter, biggest Q1 loser, quarters where the signal inverted.
- NO integration into the app in this spec. If results are good, a marketing/track-record surface is a separate future decision by the owner.

## 5. Interpretation guardrails (write these INTO the report)

- Expected "good": Q1−Q5 spread of ~4–12% annualized, hit rate 60–75%, monotonic-ish deciles. Boring persistence = real.
- A spread >25% annualized is a red flag for leakage — audit the PIT layer before believing it (checklist: filing_date vs period_end confusion, adjusted prices leaking future actions, universe built from today's list, market caps using today's shares).
- 12 quarters is a SHORT sample covering mostly one regime (small-cap bull → 2025 correction). The report must state this. A good result here is "consistent with signal," not proof; a bad result is more informative than a good one.
- SEBI framing: results describe the model's historical behavior in aggregate. No language resembling recommendations, target prices, or promised returns — in the report or any future user-facing use of it.
