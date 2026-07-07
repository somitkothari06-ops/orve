# The ORVE Engine — Vision Spec

> The product's north star: an **autonomous research analyst that works while the user sleeps.**
> Every night it scans the whole market, filters for safety, ranks the best, and for each pick
> states the call, the accumulation range, the horizon, and what would change its mind — then
> monitors those conditions daily and alerts when a thesis breaks.
>
> This ties every existing piece (data pipeline, quality gate, ORVE Score, DCF, scenario
> falsifiers, alerts) into one coherent premium product. It is mostly **wiring existing engine
> parts into one nightly batch + one premium view**, not building from scratch.

---

## The nightly flow

1. **Scan the universe** — all ~1,800 active NSE stocks (the ingest pipeline already provides them).
2. **Safety / quality gate first** — filter out junk before ranking. REUSE `app/veda/quality_gate.py`
   (ROCE, debt, promoter pledge, listing age, etc.). Only survivors get scored.
3. **Score + rank** the survivors by ORVE Score (exists).
4. **Build a "pick card" per top stock** (see below).
5. **Monitor daily** — check each pick's flip-triggers against fresh data; alert on breaks
   (reuse `OrveScoreAlert` / `PriceAlert` plumbing).

## The pick card

- **Verdict** — BUY / WATCH / AVOID (ORVE Score, exists).
- **Accumulation range** — "the math supports below ₹X" (from fair value + margin of safety, exists).
- **Horizon** — e.g. "3-yr thesis" (from the DCF projection period, exists).
- **Flip-triggers** — 2–4 concrete, watchable conditions that change the call (Living Thesis;
  seed already exists as the scenario "what would prove each case wrong" falsifiers). Split by type:
  price-based (checkable daily from the pipeline), fundamental (each results season, needs Phase 3),
  macro (repo rate, sector derating).
- **Why + provenance** — one-line reason + where the numbers came from (`contract.py`, provenance chips).

## Two faces of the same engine

- **Top Picks tab** (discovery) — "here are today's best-rated stocks, and why." Needs: a DEFAULT
  universe (e.g. Nifty 500) so it's alive on first open, nightly batch scoring so it's instant.
- **Living Thesis** (monitoring) — "here's when each one stops being good." Alerts on flips.

## Premium features that plug into the engine

1. **Delivery-signal intelligence** — unique to us now (we ingest delivery %); surface
   "high delivery + rising price = real accumulation" as a signal feeding the score.
2. **"Beat your FD" frame** — every card contextualized vs a bank FD (the user's real alternative).
3. **Radical model honesty** — show the ORVE Score's OWN past call performance vs Nifty. The trust moat.
4. **Learning layer** — inline "why this metric matters" tooltips. Retention.
5. **Portfolio-level brain** — concentration/risk/aggregate thesis health, not just per-stock.

## Second wave — habit & trust features (added 2026-07-06)

Ranked by how hard they are for a competitor to copy:

6. **"What changed overnight" morning brief** — every morning pre-open, one screen: "3 things
   changed in your world — delivery spiked on X, your Y thesis weakened, Z crossed into your buy
   range." Built almost for free off the nightly pipeline. This is the retention machine: it turns
   ORVE from an occasional tool into a daily habit.
7. **Promoter behavior tracker** — pledging, stake changes, bulk/insider deals; all published by
   the exchanges, all ingestible by the pipeline. One of the strongest signals in Indian markets;
   retail almost never tracks it systematically. Extends the existing bulk-deals ingestion.
8. **"You vs. the model" scorecard** — closes the Journal loop: "You overrode the model 6 times
   this year; it was right 4 of those, costing ~₹18K." Teaches discipline, deepens the trust moat,
   and exists nowhere else. The single most differentiated idea in this list.
9. **Results-day mode** — on earnings day for a held stock: pre-load what the model expects, then
   grade the actuals against the thesis ("revenue beat your assumption, margin missed — thesis
   weakened"). Turns results-day panic into a structured check; pairs with concall promise-tracking.
10. **Crisis simulator** — replay the user's current portfolio through real history we now own
    (COVID crash, 2022 rate-hike cycle) using the 2018+ price archive. Teaches risk viscerally.

Priority pair if only two: **#6 (morning brief)** for retention + **#8 (you-vs-model)** for
differentiation.

## What makes ORVE unbeatable

Not feature count — the **engine being right and transparent.** Show the math, show the track
record (even when wrong). Competitors copy features; they can't copy a model users have learned
to trust. Depth > breadth.

## Guardrail — SEBI (plan for this NOW, not after a notice)

Systematically telling users "buy this at this price for this time" crosses into SEBI-regulated
Research Analyst / Investment Adviser territory. Two safe paths:
- Register as a SEBI Research Analyst, OR
- Frame strictly as **"the model's math implies X, conditional on your assumptions — you decide."**
  Transparent, conditional, non-directive. Same engine, safe posture.

## Build sequencing

Gated on: **data pipeline live** (Turso + `ORVE_PRICES_FROM_DB=1`) → **default universe + nightly
batch scoring** → **Top Picks tab** → **Living Thesis triggers** (price-based first; fundamental
triggers after Phase 3 fundamentals) → premium features layered in. Backtest / model-honesty needs
the point-in-time data the pipeline now provides.

See also: [[project-living-thesis-idea]], [[project-orve-overview]], [[project-product-direction]].
