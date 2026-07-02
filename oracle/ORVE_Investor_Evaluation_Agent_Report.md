# ORVE Investor Evaluation Agent
## Comprehensive Feedback from Three Indian Investor Personas

---

## The Three Personas

### Persona A: Rohan — Small Retail Investor (Portfolio: ₹5L, Age: 28)
**Background:** Software engineer in Bangalore. Invests ₹15k/month via SIP. Follows YouTube finfluencers. Has lost money in penny stocks. Wants to "get rich slowly" but is impatient. Uses Zerodha + Smallcase.

**Philosophy:**
- "I don't understand balance sheets. Just tell me if it's a good stock."
- Values simplicity, visual clarity, and "one-click" answers
- Gets overwhelmed by too many numbers
- Wants validation that he's not making a stupid decision
- Trusts screenshots and pretty charts more than dense text

**Pain Points:**
- Previous tools show 50 metrics and he doesn't know which matter
- Brokerage apps are cluttered with ads and irrelevant data
- He can't tell if a P/E of 25 is good or bad without context
- He's scared of financial jargon (WACC, EV/EBITDA, terminal growth)

**Evaluation Criteria:**
1. Can I understand the answer in 10 seconds?
2. Is the UI intuitive enough for my dad to use?
3. Does it protect me from bad decisions?
4. Are the colors calming or anxiety-inducing?
5. Can I trust this more than a YouTube video?

---

### Persona B: Vikram — Medium HNI (Portfolio: ₹2Cr, Age: 42)
**Background:** Business owner in Pune. Manages own portfolio + family trusts. Reads Mint, BS, ET daily. Has a CA who does his taxes. Uses Bloomberg Terminal (shared login) and Screener.in. Understands DCF but doesn't build them from scratch.

**Philosophy:**
- "I want the full picture, but I don't want to spend 3 hours on each stock."
- Values efficiency, data density, and cross-verification
- Wants to see both the headline AND the footnotes
- Cares about margin of safety, quality gates, and portfolio construction
- Skeptical of anything that looks too polished ("if it looks like a game, it's not serious")

**Pain Points:**
- Most tools are either too shallow (Tickertape) or too complex (Excel models)
- Needs to compare 5-6 stocks quickly for portfolio rebalancing
- Wants to see sector-relative positioning
- Frustrated by tools that hide their data sources
- Needs manual override capabilities (his CA has different numbers sometimes)

**Evaluation Criteria:**
1. Can I get a full thesis in 5 minutes?
2. Are the data sources transparent and credible?
3. Can I customize assumptions to match my view?
4. Does the workbench support different business models?
5. Is the UI dense enough for serious analysis?

---

### Persona C: Arjun — Institutional Analyst (Portfolio: ₹50Cr+ AUM, Age: 35)
**Background:** VP at a domestic AMC in Mumbai. Covers 15 stocks. Writes initiation notes. Has Bloomberg + Refinitiv + CapIQ. Builds his own Excel models. His PM challenges every assumption.

**Philosophy:**
- "Show me your work. Every number must be traceable."
- Values methodological rigor, data provenance, and falsifiability
- Wants to see the sensitivity analysis, not just the base case
- Cares deeply about reconciliation, coverage gaps, and source conflicts
- Needs exportable, auditable outputs for compliance

**Pain Points:**
- Most retail tools are "black boxes" — can't see the math
- yfinance data is unreliable for Indian stocks (he knows this)
- Needs to verify every assumption against his own models
- Wants to see what changed between quarters
- Needs proper scenario analysis with falsifiers

**Evaluation Criteria:**
1. Is the methodology academically sound?
2. Can I audit every assumption and override it?
3. Are data conflicts surfaced, not hidden?
4. Is the sensitivity analysis meaningful?
5. Can I export/reproduce the analysis for my notes?

---

## Part 1: Snapshot Tab (The First Impression)

### What It Does
Bento grid with: company headline, value meter, fair-value gap gauge, investment read (thesis bullets), volatility cone one-liner, signal board, plain-English story generator.

### Rohan (Retail)
**First reaction:** "Wow, this looks expensive. Like a Bloomberg Terminal."
- **Likes:** The headline tells me immediately: "INFY trades below fair value with 15% upside." That's the only thing I need. The animated gauge is satisfying. The green pulsing dot makes me feel good.
- **Confused by:** "What is WACC?" (in the Fundamentals tab). The signal board shows "RSI (14) 62.45" — I don't know what RSI means. No tooltip.
- **Wants:** A big "BUY / HOLD / SELL" badge at the top. The value meter is cool but doesn't tell me what to do.
- **Color check:** The dark theme feels premium. The green accents on upside feel reassuring. The amber warning on financial institutions is clear.
- **Score: 7/10** — Pretty but needs more hand-holding for beginners.

### Vikram (HNI)
**First reaction:** "Editorial layout. Not a dashboard. Interesting."
- **Likes:** The headline synthesizes the thesis in one sentence. The fair-value gap gauge is actually useful — immediately tells me if there's a margin of safety. The investment read bullets are concise. The volatility cone one-liner is practical.
- **Missing:** No quick link to the latest quarterly results. No dividend yield shown. The "vs fair value" metric in the header doesn't show the absolute ₹ gap, only percentage.
- **Concerns:** The story generator says "Writing..." — is this AI-generated? Can I trust it? Needs a "Guard: All figures verified" badge more prominently.
- **Score: 8/10** — Good density, but needs more quick links to raw data.

### Arjun (Institutional)
**First reaction:** "The archetype routing is correct. But I need to see the assumptions."
- **Likes:** The archetype-based headline ("INFY is a profitable franchise — valued via Peer-PE × fwd EPS") shows the system understands the business model. The value meter with bear/base/bull is the right output format. The thesis bullets cite actual computed numbers.
- **Missing:** The headline doesn't show the exact method used. I can't see the WACC or growth assumptions without clicking into Fundamentals. No "last updated" timestamp on the data. No source attribution for the price.
- **Concerns:** The "plain-English story" uses an LLM. The prompt engineering is excellent (Goldman Sachs persona, 4 sections, hard rules), but there's no visible confidence score for the narrative. The guard badge is buried at the bottom.
- **Score: 7.5/10** — Methodology is sound, but first-screen data density is too low for institutional use.

### Consensus
| Aspect | Score | Notes |
|--------|-------|-------|
| Headline clarity | 9/10 | Excellent synthesis |
| Visual impact | 9/10 | Awwards-level |
| Information density | 6/10 | Too sparse for HNI/institutional |
| Beginner friendliness | 6/10 | Needs tooltips, simpler language |
| Trust signals | 5/10 | Guard badge too hidden, no data timestamp |

---

## Part 2: Range Tab (Volatility & Valuation)

### What It Does
Editorial verdict line, 4 mini stats, horizontal value bar (bear/base/bull with price marker), volatility cone chart with support/resistance lines.

### Rohan (Retail)
- **Likes:** The value bar is beautiful. I can see exactly where the price sits between bear and bull. The "Next-month likely range" sentence is readable.
- **Confused by:** The volatility cone chart. What do the colored bands mean? The "2σ" label means nothing to me. The chart has too many lines.
- **Wants:** Just show me: "Price could go between X and Y next month." One number, not a chart.
- **Score: 6/10** — The chart is overkill for retail. The value bar is perfect.

### Vikram (HNI)
- **Likes:** The mini stats (intrinsic base, upside %, margin of safety, volatility) are exactly what I need. The value bar is the best visual in the entire app — shows true position, not just a range. The cone chart with 1σ/2σ bands is useful for position sizing.
- **Missing:** The cone chart doesn't show historical realized volatility vs implied. No probability labels on the bands ("68% confidence", "95% confidence"). The support/resistance lines are based on historical data only — no volume-at-price.
- **Score: 8.5/10** — Best-in-class visualization of the valuation range.

### Arjun (Institutional)
- **Likes:** The Parkinson HL estimator is mentioned in the code — this is the correct approach for Indian stocks. The cone chart uses realized volatility, not implied (appropriate for a research tool, not a trading tool). The support/resistance levels are objectively derived from the data.
- **Missing:** The chart doesn't show the distribution of returns (histogram). The "probable range" disclaimer is good but should be stronger. The volatility cone only shows 1σ and 2σ — where's the 0.5σ for tighter estimates? No calendar-day vs trading-day distinction in the cone calculation.
- **Concerns:** The volatility cone is based on 1-year realized volatility. For a stock with a recent event (earnings, acquisition), this will be biased. No regime-switching detection.
- **Score: 8/10** — Solid methodology, but could be more rigorous on the cone construction.

### Consensus
| Aspect | Score | Notes |
|--------|-------|-------|
| Value bar | 10/10 | Best-in-class visualization |
| Volatility cone | 7/10 | Good for HNI, overkill for retail, needs refinement for institutional |
| Mini stats | 9/10 | Perfect density |
| Chart readability | 6/10 | Too many lines, needs legend |

---

## Part 3: Fundamentals Tab

### What It Does
Two panels: Key Fundamentals (yfinance) and Multiples (vs own history). Below: DCF model with assumptions, cash flows, and result in a 3-column grid.

### Rohan (Retail)
- **Likes:** The P/E and P/B numbers are familiar. The market cap is shown in ₹ Crore — good for Indian context.
- **Confused by:** "EV / EBITDA" — what is EV? "Book value per share" — what's book value? The DCF section is completely opaque. "Terminal value", "Enterprise value", "Equity value" — these are all the same thing to me. The 3-column grid is overwhelming.
- **Wants:** Just show P/E, P/B, Revenue Growth, and Profit Margin. Hide the DCF section behind an "Advanced" toggle.
- **Score: 4/10** — Too much jargon, too dense for retail.

### Vikram (HNI)
- **Likes:** The historical P/E comparison is useful — shows if the stock is expensive vs its own history. The DCF assumptions are editable (in the Tune tab). The figures are shown in absolute rupees, not per-share, which is appropriate for understanding the business size.
- **Missing:** No peer comparison in the multiples section (only vs own history). No quarterly trend chart for revenue/EBITDA. No dividend history. The "P/E historical avg" is a proxy using current EPS vs historical price — this is noted in the UI, but a chart showing the historical P/E series would be more convincing.
- **Score: 7/10** — Good foundation, but needs peer context and trend charts.

### Arjun (Institutional)
- **Likes:** The DCF assumptions are explicit and named (WACC, TGR, initial growth, projection years). The FX-adjustment note is visible. The "financial institution" warning is correctly placed. The multiples computation is deterministic and documented.
- **Missing:** No working capital analysis in the DCF. No CapEx breakout (maintenance vs growth). The FCF series uses yfinance's "Free Cash Flow" line, which may include or exclude working capital changes inconsistently. No quarterly reconciliation check (TTM vs trailing 4 quarters) — the backend does this but it's not surfaced in the UI.
- **Concerns:** The "P/E historical avg" is a proxy. This is honestly disclosed, but for institutional use, the proxy should be labeled more prominently. The DCF section doesn't show the projected FCF year-by-year in a table — only the final values.
- **Score: 7/10** — Solid foundation, but needs more working capital detail and better proxy labeling.

### Consensus
| Aspect | Score | Notes |
|--------|-------|-------|
| Key fundamentals | 8/10 | Good coverage, clear labels |
| Multiples | 6/10 | Needs peer comparison, trend chart |
| DCF model | 7/10 | Good assumptions, needs working capital detail |
| Retail friendliness | 3/10 | Too much jargon, no tooltips |

---

## Part 4: Workbench Tab (Valuation Engine)

### What It Does
Full valuation workbench: archetype detection, method gating, primary method range, cross-check, sensitivity tornado, screener.in data, manual entry, narrative justification, data provenance.

### Rohan (Retail)
- **Reaction:** "What is this? This looks like Excel. I'm leaving."
- **Likes:** Nothing. This tab is too complex.
- **Confused by:** Everything. Archetypes, method gating, cross-check, sensitivity tornado, manual entry, data provenance. The segment table for SoTP is completely unusable for a retail investor.
- **Wants:** Hide this tab entirely for retail users. Or replace it with a simple "How We Calculated This" explanation with 3 bullet points.
- **Score: 1/10** — This tab is for professionals only. It should be gated behind an "Advanced Mode" toggle.

### Vikram (HNI)
- **Likes:** The archetype router is genuinely smart — it correctly classified Tata Capital as a bank and disabled DCF. The method gating with reasons is excellent. The cross-check comparison shows whether methods agree or diverge. The sensitivity tornado is the most useful feature here — shows which assumption moves the value most. The manual entry panel lets me fill gaps (e.g., forward EPS for peer-PE). The screener.in shareholding data is a nice addition.
- **Missing:** The sensitivity tornado could show percentage impact, not just absolute swing. The screener.in panel is "best-effort" — sometimes unavailable. No export to PDF/Excel for my records. The narrative justification is LLM-generated — I can't tell if it's actually analyzing the numbers or just paraphrasing them.
- **Score: 9/10** — This is the crown jewel for HNI users. Best valuation workbench I've seen in a retail-facing tool.

### Arjun (Institutional)
- **Likes:** The archetype-based routing is correct methodology. The 6 archetypes (single business, franchise, multi-segment, annuity/infra, bank, loss-maker) cover the major Indian business models. The cross-check with tolerance is exactly how institutional analysis works. The sensitivity tornado uses actual assumption flexes (not arbitrary percentages). The data provenance panel shows which fields are missing/stale/verified. The manual entry with provenance tags is audit-trail quality. The reconciliation engine (segments vs consolidated) is sophisticated.
- **Missing:** No Monte Carlo simulation. The sensitivity is only univariate — no interaction effects (e.g., WACC + growth together). The screener.in scrape is best-effort and has no SLA. No ability to override the archetype with a custom rationale. The "justification" narrative is LLM-generated — while the prompt is excellent (managing director-level persona, hard rules about numbers), there's no way to verify the LLM didn't hallucinate a connection.
- **Concerns:** The DCF for financial institutions is correctly disabled, but the warning says "The figures below are shown for reference only." If the user can still see them, some will use them. The SoTP segment table allows arbitrary segments with no validation against the consolidated numbers. The cross-check tolerance is fixed at 15% — no ability to adjust for different risk appetites.
- **Score: 8.5/10** — Institutional-grade methodology in a retail wrapper. The LLM narrative is the only weak link.

### Consensus
| Aspect | Score | Notes |
|--------|-------|-------|
| Archetype routing | 10/10 | Best-in-class |
| Cross-check | 9/10 | Correct methodology |
| Sensitivity tornado | 8/10 | Good but univariate only |
| Manual entry | 9/10 | Excellent provenance tracking |
| Data provenance | 9/10 | Transparent and honest |
| Retail usability | 1/10 | Should be hidden behind advanced mode |
| HNI usability | 9/10 | Perfect for this segment |
| Institutional rigor | 8.5/10 | Needs Monte Carlo and interaction effects |

---

## Part 5: Tune Tab (Weights & Sliders)

### What It Does
Live blended intrinsic value with real-time updates. Method weight sliders (DCF vs Multiples). DCF assumption sliders (WACC, TGR, growth, years). Weights are normalized automatically.

### Rohan (Retail)
- **Reaction:** "Sliders! I like sliders. But what does WACC mean?"
- **Likes:** The live number updates instantly as I drag. The "margin of safety" badge turning green when I clear 40% is satisfying. The sliders are tactile and responsive.
- **Confused by:** WACC, terminal growth rate, initial FCF growth. These are meaningless without context. The DCF weight for banks is locked at 0% — good safety, but I don't understand why.
- **Wants:** Preset buttons: "Conservative", "Moderate", "Aggressive". Each preset adjusts all sliders to pre-calibrated values. Show me what the "average analyst" uses for WACC.
- **Score: 5/10** — Fun to play with, but needs presets and education.

### Vikram (HNI)
- **Likes:** The live recalculation is instant — no round-trip to the server. The sliders have sensible ranges (WACC 6%-18%, TGR 1%-7%). The normalized weights are convenient. The "Live blended intrinsic value" panel is the hero of this tab.
- **Missing:** No presets for different scenarios (e.g., "rising rate environment", "high growth"). The slider ranges are fixed — can't go beyond 18% WACC for distressed assets. No sensitivity chart that updates as I drag.
- **Score: 8/10** — Excellent interactivity, needs presets.

### Arjun (Institutional)
- **Likes:** The client-side live blend is mathematically correct. The slider steps are precise (WACC in 0.25% increments). The DCF recalculation on assumption changes properly rounds to the server. The financial institution lock is enforced correctly.
- **Missing:** No scenario save/load. If I want to compare my "base case" vs "bear case" assumptions, I have to write them down. No sensitivity chart that updates in real-time as I drag. The blend formula is simple weighted average — for institutional use, I'd want confidence-weighted blending (e.g., weight by R² of each method's historical accuracy).
- **Score: 7/10** — Good for exploration, but needs scenario management.

### Consensus
| Aspect | Score | Notes |
|--------|-------|-------|
| Live recalculation | 10/10 | Instant, correct math |
| Slider UX | 9/10 | Smooth, precise, good ranges |
| Presets | 0/10 | None exist — major gap |
| Education | 2/10 | No tooltips or explanations |
| Scenario management | 0/10 | Can't save/compare scenarios |

---

## Part 6: Trends Tab (Technical Analysis)

### What It Does
Signal cards (RSI, MACD, Trend, Bollinger) with status dots. Full price chart with SMA 20/50/200, Bollinger Bands, volume.

### Rohan (Retail)
- **Likes:** The signal cards are simple. Green dot = good, red dot = bad. The price chart looks professional. The "Trend" signal showing "price vs SMA50/200" is understandable.
- **Confused by:** MACD histogram value. Bollinger Bands position percentage. What does "neutral" mean? Should I buy or not?
- **Wants:** A single "Technical Score" out of 10. Trend arrows (↑↓→) on each signal. "Buy" / "Sell" / "Hold" recommendation based on combined signals.
- **Score: 6/10** — Good visuals, needs synthesis.

### Vikram (HNI)
- **Likes:** The signal cards show both the value and the status. The chart is clean with good color coding (SMA 200 in purple, SMA 50 in blue, SMA 20 in amber). The Bollinger Bands are subtle, not overwhelming.
- **Missing:** Volume is not shown on the chart. No candlestick option. No support/resistance levels drawn on the chart. The "signals" are basic (overbought/oversold, above/below SMA) — no divergence detection, no pattern recognition. No historical signal accuracy.
- **Score: 7/10** — Good foundation, needs volume and more signals.

### Arjun (Institutional)
- **Likes:** The indicators are standard and well-documented (RSI 14, MACD 12/26/9, SMA 20/50/200, Bollinger 20/2). The chart is rendered with Recharts — clean and responsive. The N/A handling for recent IPOs is correct.
- **Missing:** No volume profile. No VWAP. No ATR for volatility-based stops. The signals are simplistic — RSI > 70 = "red" regardless of trend context. No multi-timeframe analysis. The chart is price-only — no volume, no market structure.
- **Score: 6/10** — Basic but functional. Not a replacement for TradingView.

### Consensus
| Aspect | Score | Notes |
|--------|-------|-------|
| Signal cards | 7/10 | Clear but basic |
| Price chart | 7/10 | Clean, missing volume |
| Technical depth | 5/10 | RSI/MACD/SMA/BB only |
| Synthesis | 3/10 | No combined signal or score |
| Candlesticks | 0/10 | Not available |

---

## Part 7: Story Tab (Narrative)

### What It Does
LLM-generated narrative: Business & Economics, Competitive Position, Risk & Reward, What to Watch. Uses Groq's Llama 3.3 70B. Guard badge verifies all numbers against computed data.

### Rohan (Retail)
- **Likes:** This is the most readable part of the app. The four sections are like a news article. The "What to Watch" section is actionable. The tone is confident and professional.
- **Confused by:** Some sections use jargon ("moat", "structural advantage", "switching cost"). The "Risk & Reward" section doesn't give a clear buy/sell signal.
- **Wants:** Shorter text. Bullet points instead of paragraphs. A TL;DR at the top.
- **Score: 8/10** — Best tab for retail. Needs simplification.

### Vikram (HNI)
- **Likes:** The prompt engineering is excellent — "Managing Director-level equity research analyst at a bulge-bracket investment bank." The four sections cover the right ground. The "What to Watch" section is genuinely useful. The guard badge is reassuring.
- **Missing:** The narrative is generated on-demand, so there's a loading delay. No ability to compare narratives across quarters. The LLM sometimes ignores the "no buy/sell advice" rule and gives implicit recommendations. The "Competitive Position" section is often generic.
- **Score: 7/10** — Useful but inconsistent quality.

### Arjun (Institutional)
- **Likes:** The prompt is well-constructed with hard rules (every number must come from computed data, no invented figures, no buy/sell advice). The guard badge verifies this. The 550-word limit is appropriate.
- **Missing:** The LLM is a black box. Even with excellent prompt engineering, it can hallucinate connections or overstate causality. No "confidence score" for the narrative. No ability to see which computed numbers were actually referenced. The narrative is not reproducible (LLM outputs vary).
- **Concerns:** The biggest risk in this tab is the LLM generating a compelling narrative that subtly misrepresents the data. The guard badge checks that numbers match, but it doesn't check logical consistency. The "What to Watch" section sometimes suggests watching metrics that aren't in the data.
- **Score: 6/10** — Useful for drafting, but not for final decisions. Needs better verification.

### Consensus
| Aspect | Score | Notes |
|--------|-------|-------|
| Prompt engineering | 9/10 | Excellent persona and rules |
| Readability | 8/10 | Good for all levels |
| Consistency | 5/10 | LLM outputs vary |
| Verifiability | 5/10 | Guard checks numbers, not logic |
| Actionability | 6/10 | "What to Watch" is good, but no clear signal |

---

## Part 8: VEDA Tab (Multi-Stock Engine)

### What It Does
Universe management, batch analysis, ranking table (sortable by upside, MoS, signal score), sector aggregation, catalyst log, portfolio tracking, reports, alerts, quality gates, position sizing, rotation suggestions, Sovrenn 7-point screen.

### Rohan (Retail)
- **Reaction:** "This is overwhelming. What is a universe? What is a run ID?"
- **Likes:** The ranking table showing stocks sorted by upside is clear. The "Add to Universe" button is straightforward. The alert panel showing "What Changed" is interesting.
- **Confused by:** Everything else. Sector view? Catalyst log? Portfolio tracking? Position sizing? Rotation? These are portfolio management concepts, not stock analysis. The quality gate with ROCE checks is too technical. The ¼-Kelly formula is completely opaque.
- **Wants:** A simple "Top 10 Stocks to Research" list. One-click add to watchlist. No batch analysis, no run IDs, no sector aggregation.
- **Score: 3/10** — This is a portfolio manager's tool, not a retail investor's tool. Should be a separate product or heavily simplified.

### Vikram (HNI)
- **Likes:** The ranking table is the most useful feature — sort by upside, filter by sector, see MoS flags. The batch analysis with progress tracking is well-designed. The quality gate filtering out junk stocks before they enter the ranking is excellent. The position sizing with ¼-Kelly and hard caps is practical. The rotation logic ("thesis priced in at 90% of fair value") is a good heuristic. The Sovrenn 7-point screen is a nice filter for under-covered names. The alert panel showing MoS crossings and upside swings is genuinely useful for portfolio monitoring.
- **Missing:** The ranking table is paginated (25/page) but has no virtual scrolling — with 100+ stocks, this will be slow. No export to CSV/Excel. The sector view is just a table — no charts. The portfolio tracking doesn't show correlation between holdings. The reports (EOD/EOW) are basic — no real market commentary, just price moves.
- **Score: 8/10** — Excellent for HNI portfolio management. Needs export and better charts.

### Arjun (Institutional)
- **Likes:** The VEDA engine reuses the same ORACLE analysis pipeline — no separate code paths. The batch analysis runs sequentially with error isolation (one failed stock doesn't kill the batch). The ranking snapshots are cached for instant reload. The quality gate checks ROCE, market cap, profitability, and data availability — appropriate pre-filters. The position sizing uses ¼-Kelly with liquidity and sector concentration caps — this is the correct formula for retail/HNI. The calibration vs Nifty/Midcap/Smallcap benchmarks is a good sanity check.
- **Missing:** The batch analysis is synchronous — with 100+ stocks, this will timeout. Needs async background jobs with polling. The ranking table has no backtesting (how would these rankings have performed historically?). The quality gate uses yfinance data directly, not the canonical dataset — potential inconsistency. The rotation suggestions are based on upside % only, not risk-adjusted returns. No Sharpe ratio or Sortino ratio in the ranking. The reports are too basic for institutional use — no attribution analysis, no factor exposure.
- **Score: 7/10** — Good architecture, but needs async processing, backtesting, and risk-adjusted metrics.

### Consensus
| Aspect | Score | Notes |
|--------|-------|-------|
| Ranking table | 8/10 | Useful, needs virtual scroll |
| Quality gate | 8/10 | Good pre-filters |
| Position sizing | 8/10 | Correct ¼-Kelly formula |
| Batch analysis | 5/10 | Synchronous, will timeout |
| Reports | 4/10 | Too basic |
| Retail usability | 2/10 | Completely wrong audience |
| HNI usability | 8/10 | Excellent fit |
| Institutional depth | 6/10 | Needs async, backtesting, risk metrics |

---

## Part 9: Earnings Tab

### What It Does
Earnings tracker: next earnings date, beat rate, avg surprise margin, streak, beat margin trend, analyst consensus (buy/hold/sell), price targets, quarterly earnings history with surprise bars.

### Rohan (Retail)
- **Likes:** The "Next Earnings" card with countdown is exciting. The beat/miss pills are clear. The surprise bar showing how much they beat/missed is visual and intuitive. The analyst consensus badge ("Buy", "Hold") is simple.
- **Confused by:** The "Beat Margin Trend" showing "improving" or "deteriorating" — what does this mean? The analyst price targets show a range but don't tell me if the stock is undervalued.
- **Wants:** A calendar view showing all earnings dates for my watchlist. A notification before earnings.
- **Score: 8/10** — Very retail-friendly. Best tab for beginners.

### Vikram (HNI)
- **Likes:** The earnings history with surprise bars is genuinely useful for understanding management's guidance track record. The beat rate and streak are good heuristics. The analyst consensus bar chart (buy/hold/sell) is visual and quick. The price targets with upside % are useful for triangulation.
- **Missing:** No comparison to sector peers' earnings dates. No guidance vs actual tracking. No whisper numbers. The analyst consensus is from Yahoo Finance — often stale or incomplete for Indian stocks. No management commentary excerpts.
- **Score: 7/10** — Good for quick checks, but not comprehensive.

### Arjun (Institutional)
- **Likes:** The earnings history with beat/miss tracking is the foundation of earnings analysis. The surprise bar is a good visual. The analyst consensus is a useful sanity check.
- **Missing:** No EPS revision trend (how have estimates changed over the past 3 months?). No guidance vs actual table. No conference call transcript excerpts. No segment-wise revenue/EBITDA breakdown. The analyst consensus from Yahoo Finance is often 1-2 weeks stale. No management guidance tracking.
- **Score: 6/10** — Basic earnings tracking, not research-grade.

### Consensus
| Aspect | Score | Notes |
|--------|-------|-------|
| Surprise bars | 9/10 | Excellent visualization |
| Beat rate/streak | 8/10 | Good heuristics |
| Analyst consensus | 6/10 | Yahoo data, often stale |
| Calendar view | 0/10 | Doesn't exist |
| EPS revisions | 0/10 | Doesn't exist |

---

## Part 10: Macro Tab

### What It Does
Sector pulse (sector index vs Nifty), key macro indicators (commodity prices, rates, FX), macro scenarios (bear/base/bull), macro narrative synthesis.

### Rohan (Retail)
- **Reaction:** "What does crude oil have to do with my IT stock?"
- **Likes:** The sector pulse showing sector vs Nifty is visually clear. The macro indicators with colored dots (green = positive, red = negative) are intuitive.
- **Confused by:** Most macro indicators don't seem relevant to my stock. The scenarios are generic. The macro narrative is long and complex.
- **Wants:** Just show me 2-3 indicators that actually affect my stock. Hide the rest.
- **Score: 4/10** — Too generic, not personalized enough.

### Vikram (HNI)
- **Likes:** The sector pulse with P/E and P/B comparison is useful. The macro indicators (crude, RBI rate, FX, inflation) are the right set for India. The scenario analysis with bear/base/bull assumptions is thoughtful. The macro narrative synthesis is a nice addition.
- **Missing:** The macro indicators are not directly linked to the stock's economics. For a cement stock, the macro tab should highlight cement prices, not just generic crude oil. The scenario analysis is static — doesn't update with real macro data. No historical macro chart showing correlation with the stock.
- **Score: 6/10** — Good framework, but needs better personalization.

### Arjun (Institutional)
- **Likes:** The macro framework is correct: sector pulse, key indicators, scenarios, narrative. The NSE India API is used for index data — correct source. The RBI rate and FX data are live.
- **Missing:** The macro indicators are a static list, not dynamically selected based on sector. For a bank, the relevant macros are: credit growth, NPA trends, RBI policy stance, yield curve. For a consumer staple: inflation, rural demand, FMCG volume growth. The scenario analysis doesn't show probability-weighted outcomes. The macro narrative is LLM-generated — same verifiability concerns as the Story tab.
- **Score: 6/10** — Good framework, needs sector-specific indicator selection and dynamic weighting.

### Consensus
| Aspect | Score | Notes |
|--------|-------|-------|
| Sector pulse | 7/10 | Useful comparison |
| Macro indicators | 5/10 | Generic list, not sector-specific |
| Scenarios | 6/10 | Good framework, static |
| Personalization | 3/10 | Same macros for all stocks |

---

## Part 11: Options Tab

### What It Does
Options chain table with CE/PE data, PCR gauge, max pain, OI bars, ATM highlighting, IV display, expiry selector.

### Rohan (Retail)
- **Reaction:** "This looks like a trading terminal. I don't trade options."
- **Likes:** The PCR gauge is simple (bullish/neutral/bearish). The max pain callout is interesting. The OI bars are visual.
- **Confused by:** Everything else. CE/PE, IV, LTP, strike prices — this is foreign language. The table has 11 columns. Why would I need this?
- **Wants:** A simple "Options Sentiment" badge: Bullish / Neutral / Bearish. That's it.
- **Score: 2/10** — This is for traders, not investors. Should be hidden or simplified to a single sentiment indicator.

### Vikram (HNI)
- **Likes:** The PCR gauge is useful for sentiment. The max pain level is a good reference for expiry pinning. The OI bars show where the crowd is positioned. The ATM highlighting is helpful. The expiry selector is necessary.
- **Missing:** No options strategy builder (covered call, cash-secured put). No IV percentile (is IV high or low vs history?). No options flow (unusual volume). The data is NSE-only — no BSE options. The table is wide and hard to read on smaller screens.
- **Score: 6/10** — Useful for options traders, but basic.

### Arjun (Institutional)
- **Likes:** The PCR gauge with gradient track is well-designed. The max pain calculation is correct. The OI bars scaled to max OI are appropriate. The ATM and max pain highlighting is useful. The IV display is standard.
- **Missing:** No IV skew analysis (put skew vs call skew). No term structure of IV. No options Greeks (delta, gamma, theta). No volume/OI change vs previous day. No options flow or block trade detection. The data is live but only from NSE — no multi-exchange aggregation.
- **Score: 5/10** — Basic options chain, not a replacement for Sensibull or similar.

### Consensus
| Aspect | Score | Notes |
|--------|-------|-------|
| PCR gauge | 8/10 | Simple and useful |
| Max pain | 7/10 | Correct calculation |
| Options chain | 5/10 | Basic, no Greeks |
| Retail suitability | 1/10 | Should be hidden for investors |
| IV analysis | 3/10 | No percentile, no skew, no term structure |

---

## Part 12: Peers Tab

### What It Does
Peer comparison table with sector medians, customizable metrics, divergence bars, rank badges, sortable columns.

### Rohan (Retail)
- **Reaction:** "Why is this stock cheaper than its peers?" — good question, but the table is too dense.
- **Likes:** The sector standing card with "Top tier / Mid-tier / Below median" is simple. The vs-sector divergence bars are visual.
- **Confused by:** The comparison table has 10+ columns. The rank badges (#3/15) are hard to interpret. The customizable metrics panel is too advanced.
- **Wants:** Just the sector standing card. Hide the full table behind "View full comparison."
- **Score: 5/10** — Good data, too dense for retail.

### Vikram (HNI)
- **Likes:** The peer comparison is one of the most useful features. The sector standing card gives immediate context. The divergence bars show at a glance whether the stock is cheap or expensive vs peers. The rank badges show relative standing. The customizable metrics let me focus on what matters (P/E, ROE, growth, debt). The sortable table is responsive.
- **Missing:** The peer universe is limited — some sectors have only 2-3 peers. No historical peer comparison (how has the ranking changed over time?). The sector medians are computed from the current ranking snapshot, not from a curated peer list. No "closest comp" identification.
- **Score: 8/10** — Excellent for relative valuation. Needs better peer universe.

### Arjun (Institutional)
- **Likes:** The peer comparison methodology is correct: sector medians, vs-sector divergence, ranking. The customizable metrics are a nice touch. The sortable table is functional.
- **Missing:** The peer universe is derived from yfinance sector data, which is often misclassified. For institutional use, the peer list should be curated and editable. No regression analysis (is P/E explained by growth + ROE?). No historical relative valuation chart (this stock's P/E vs sector median over 5 years). No premium/discount justification.
- **Score: 7/10** — Good for quick checks, but needs curated peers and historical context.

### Consensus
| Aspect | Score | Notes |
|--------|-------|-------|
| Sector standing | 9/10 | Excellent summary |
| Divergence bars | 8/10 | Visual and intuitive |
| Peer table | 7/10 | Good but dense |
| Peer universe | 5/10 | Limited, not curated |
| Historical context | 0/10 | Doesn't exist |

---

## Part 13: Portfolio Tab

### What It Does
Holdings tracking with P&L, allocation donut chart, add/remove positions, localStorage persistence, click-to-navigate.

### Rohan (Retail)
- **Likes:** The allocation donut chart is visually appealing. The P&L with green/red colors is clear. The add form is simple. The click-to-navigate feature is useful.
- **Confused by:** Why isn't this connected to my Zerodha account? I have to manually enter every trade. The P&L uses delayed prices (~5 min) — not real-time.
- **Wants:** Import from broker (Zerodha, Upstox, Angel). Real-time P&L. Benchmark comparison (vs Nifty 50).
- **Score: 6/10** — Useful for manual tracking, but manual entry is tedious.

### Vikram (HNI)
- **Likes:** The allocation donut chart is a good overview. The P&L tracking is functional. The localStorage persistence means data stays in the browser. The click-to-navigate opens the stock analysis immediately.
- **Missing:** No sector allocation breakdown. No correlation analysis. No rebalancing suggestions. No tax-loss harvesting hints. No benchmark comparison. The prices are delayed, not real-time. No dividend tracking. No transaction history (just current holdings).
- **Score: 6/10** — Basic tracker, not a portfolio management tool.

### Arjun (Institutional)
- **Likes:** The portfolio tracking is simple and functional. The allocation donut is a good visual. The P&L calculation is correct.
- **Missing:** No risk metrics (volatility, Sharpe, max drawdown). No attribution analysis (which holdings drove returns?). No scenario analysis (what if market drops 20%?). No rebalancing optimization. No tax considerations. The data is entirely client-side — no server-side portfolio management. No multi-user support for family offices.
- **Score: 5/10** — Toy portfolio tracker, not a PM tool.

### Consensus
| Aspect | Score | Notes |
|--------|-------|-------|
| Allocation chart | 8/10 | Good visual |
| P&L tracking | 6/10 | Delayed prices, basic |
| Broker integration | 0/10 | Doesn't exist |
| Risk metrics | 0/10 | Doesn't exist |
| Benchmark comparison | 0/10 | Doesn't exist |

---

## Part 14: Watchlist & Alerts

### Watchlist
### What It Does
Star-based watchlist with 52-week range bars, price + day change, P/E, market cap, click-to-navigate.

### Rohan (Retail)
- **Likes:** The star button is satisfying. The 52-week range bar is a great visual — I can see instantly if the stock is near its high or low. The price and day change are clear.
- **Missing:** No price alerts on the watchlist itself. No news feed for watchlist stocks. No earnings date in the watchlist.
- **Score: 8/10** — Simple and effective.

### Vikram (HNI)
- **Likes:** The 52-week range bar is genuinely useful. The star button works across all tabs. The localStorage persistence is reliable.
- **Missing:** No sorting by upside % or MoS. No filter by sector. No bulk add/remove. No notes field per stock. No price alert integration directly from the watchlist.
- **Score: 7/10** — Good but needs more features.

### Arjun (Institutional)
- **Likes:** The 52-week range bar is a good quick visual. The watchlist is functional.
- **Missing:** No custom columns. No watchlist sharing. No watchlist-level analysis (average P/E, sector breakdown). No integration with the VEDA ranking.
- **Score: 5/10** — Basic watchlist.

### Price Alerts
### What It Does
Above/below price triggers with toast notifications, email-style alert history, polling every 30 seconds.

### Rohan (Retail)
- **Likes:** The toast notifications are satisfying. The "Above target / Below target" badges are clear. The polling means alerts are near real-time.
- **Missing:** No push notifications (browser only). No SMS alerts. No alert templates ("Alert when stock drops 5% from my buy price").
- **Score: 7/10** — Good for browser use, needs mobile push.

### Vikram (HNI)
- **Likes:** The alert system is functional. The toast notifications are unobtrusive. The alert history is useful.
- **Missing:** No alert on valuation changes (e.g., "MoS dropped below 30%"). No alert on earnings dates. No alert on technical signals. No alert on peer valuation changes. No batch alert setup.
- **Score: 6/10** — Basic price alerts, needs more trigger types.

### Arjun (Institutional)
- **Likes:** The alert system is correctly implemented with polling and seen/unseen status.
- **Missing:** No alert on fundamental changes (earnings, guidance, management changes). No alert on data quality issues (reconciliation failures). No alert on model assumption breaches (e.g., WACC change). No webhook support for external systems.
- **Score: 5/10** — Basic price alerts only.

### Consensus
| Aspect | Score | Notes |
|--------|-------|-------|
| Watchlist UX | 8/10 | Simple, effective, 52-week bar is great |
| Price alerts | 7/10 | Good implementation, limited triggers |
| Push notifications | 0/10 | Doesn't exist |
| Fundamental alerts | 0/10 | Doesn't exist |

---

## Part 15: Cross-Cutting Evaluation

### Design System (Colors, Typography, Spacing, Animations)

**Rohan:** "It looks expensive. Like a movie set." The dark theme is premium. The glass cards feel modern. The animations are smooth. The Newsreader serif + JetBrains Mono combination is editorial and trustworthy. But the text is sometimes too small (10px for some labels). The ink-4 color (#636565) is almost invisible on some screens.

**Vikram:** "This is the most beautiful Indian finance app I've seen." The bento grid is magazine-quality. The dock tabs are elegant. The parallax effects add depth without distraction. The hover states on metric blocks are satisfying. The color system is consistent — every green is the same green, every red is the same red. The glassmorphism is restrained, not overdone.

**Arjun:** "The UI is premium, but the information density is too low for institutional work." The bento grid wastes vertical space. The editorial headline is beautiful but takes up 30% of the screen. The animations are smooth but add no analytical value. The color palette is too limited — only 4 data colors (green, red, amber, white) when institutional tools need 8-10 distinct hues for different data types. The typography is excellent but the font sizes are too small for extended reading.

**Consensus:**
| Aspect | Score | Notes |
|--------|-------|-------|
| Visual polish | 9/10 | Awwards-level |
| Color system | 7/10 | Consistent but limited palette |
| Typography | 8/10 | Excellent font choices, some sizes too small |
| Animation quality | 9/10 | Smooth, purposeful, not distracting |
| Information density | 5/10 | Too low for HNI/institutional |
| Accessibility | 4/10 | Low contrast ratios, small text, no screen reader support |

---

### Financial Logic & Accuracy

**Rohan:** "I can't tell if the numbers are right, but they look professional." The currency formatting (₹, Crore) is correct for India. The P/E and P/B numbers match what I see on Moneycontrol. The fair value gap seems reasonable for stocks I know.

**Vikram:** "The methodology is sound. The archetype routing is correct." The DCF assumptions are reasonable. The multiples comparison vs own history is a good proxy. The FX adjustment for ADR/GDR stocks is correctly handled. The manual entry system with provenance tags is excellent. The quality gate correctly filters out junk. The ¼-Kelly position sizing is the right formula.

**Arjun:** "The methodology is academically sound, but the data quality is the weak link." The yfinance data is unreliable for Indian stocks — this is honestly acknowledged in the code. The jugaad-data fallback is a good mitigation. The canonical dataset with FX conversion, fiscal year handling, and net debt computation is correct. The reconciliation engine catches TTM mismatches. The sensitivity tornado uses meaningful flexes (not arbitrary ±10%). The scenario view with falsifiers is a genuinely innovative feature. The LLM guard is correctly implemented but not foolproof.

**Key Issues Found:**
1. **yfinance reliability** — acknowledged but not fully mitigated. For institutional use, a paid data source (NSE, Refinitiv) is needed.
2. **P/E proxy** — the historical P/E uses current EPS vs historical price. This is honestly disclosed but could mislead users who don't read the footnote.
3. **DCF for financials** — correctly disabled, but the warning could be more prominent.
4. **SoTP segment validation** — segments are not validated against consolidated numbers in the UI (backend checks this but doesn't block).
5. **LLM hallucination risk** — the narrative tabs use LLMs. The guard badge is good but not sufficient for institutional use.

**Consensus:**
| Aspect | Score | Notes |
|--------|-------|-------|
| Methodology | 9/10 | Archetype routing, cross-checks, sensitivity are excellent |
| Data quality | 6/10 | yfinance is unreliable, honestly acknowledged |
| FX handling | 9/10 | Correctly implemented |
| Fiscal year | 9/10 | Correct Indian FY handling |
| Reconciliation | 8/10 | Good but not always surfaced in UI |
| LLM safety | 6/10 | Guard badge is good, not foolproof |

---

### Code Architecture (Frontend, Backend, API)

**Rohan:** "It loads fast. The animations don't lag." The UI is responsive. The search is fast. The tab switching is smooth. No crashes encountered.

**Vikram:** "The API is well-structured. The error handling is graceful." The backend correctly handles missing data (returns N/A, not crashes). The validation on inputs is strict (ticker format, weight ranges). The caching layer is appropriate. The SQLite database is fine for single-user but won't scale.

**Arjun:** "The architecture is clean but has scaling limitations." The FastAPI structure is well-organized. The SQLAlchemy models are properly typed. The valuation engine is pure Python with no side effects — excellent for testing. The 181 tests cover the core logic well. The frontend uses React with Framer Motion — good for animations but the bundle size is large. The lack of async routes will be a bottleneck at scale. The SQLite database will not persist on Render's free tier. No CI/CD pipeline. No staging environment.

**Key Issues Found:**
1. **Synchronous backend** — all routes are sync. For batch analysis of 100+ stocks, this will timeout.
2. **SQLite on Render** — the database resets on every redeploy. For production, PostgreSQL is needed.
3. **No caching layer** — every analysis hits yfinance fresh. Redis with 15-min TTL would dramatically improve performance.
4. **Bundle size** — ~520KB JS + 398KB charts. Code-splitting would help.
5. **No rate limiting** — the API has no rate limiting. A malicious user could exhaust the yfinance quota.
6. **No async data fetching** — the frontend doesn't use React Query or SWR. Data is refetched on every tab switch.

**Consensus:**
| Aspect | Score | Notes |
|--------|-------|-------|
| Code quality | 8/10 | Clean, well-documented, tested |
| Architecture | 7/10 | Good structure, scaling limitations |
| Testing | 8/10 | 181 tests, good coverage of core logic |
| Performance | 6/10 | No caching, large bundle, sync backend |
| Security | 5/10 | No rate limiting, no input sanitization beyond FastAPI defaults |
| Scalability | 4/10 | SQLite, sync routes, no async processing |

---

### Product-Market Fit

**Rohan:** "This is too complex for me. I want something simpler." The app is beautiful but overwhelming. He needs a "Simple Mode" that hides Workbench, Options, Macro, and VEDA. He needs a single-page summary: "Buy/Hold/Sell" + "Why" + "Price Target" + "Risk Level".

**Vikram:** "This is exactly what I need." The Workbench, Tune, and VEDA tabs are perfect for his level. He wants to spend 5-10 minutes per stock and get a full thesis. The ranking table, peer comparison, and position sizing are genuinely useful. He would pay for this.

**Arjun:** "This is a good starting point, but I need more." The methodology is sound, but the data quality (yfinance) and UI density are limiting. He would use this as a preliminary screen, then build his own Excel model. The export feature (PDF/Excel) is missing. The backtesting feature is missing. The custom archetype feature is missing.

**Consensus:**
| Segment | Fit Score | Verdict |
|---------|-----------|---------|
| Small Retail (₹5L) | 4/10 | Too complex, needs Simple Mode |
| Medium HNI (₹2Cr) | 9/10 | Excellent fit, best-in-class for this segment |
| Institutional (₹50Cr+) | 6/10 | Good methodology, needs data quality and export |

---

## Part 16: Overall Scores & Priority Recommendations

### Overall Scores by Persona

| Category | Rohan (Retail) | Vikram (HNI) | Arjun (Institutional) | Average |
|----------|---------------|--------------|----------------------|---------|
| Snapshot | 7/10 | 8/10 | 7.5/10 | 7.5/10 |
| Range | 6/10 | 8.5/10 | 8/10 | 7.5/10 |
| Fundamentals | 4/10 | 7/10 | 7/10 | 6/10 |
| Workbench | 1/10 | 9/10 | 8.5/10 | 6.2/10 |
| Tune | 5/10 | 8/10 | 7/10 | 6.7/10 |
| Trends | 6/10 | 7/10 | 6/10 | 6.3/10 |
| Story | 8/10 | 7/10 | 6/10 | 7/10 |
| VEDA | 3/10 | 8/10 | 7/10 | 6/10 |
| Earnings | 8/10 | 7/10 | 6/10 | 7/10 |
| Macro | 4/10 | 6/10 | 6/10 | 5.3/10 |
| Options | 2/10 | 6/10 | 5/10 | 4.3/10 |
| Peers | 5/10 | 8/10 | 7/10 | 6.7/10 |
| Portfolio | 6/10 | 6/10 | 5/10 | 5.7/10 |
| Watchlist | 8/10 | 7/10 | 5/10 | 6.7/10 |
| Alerts | 7/10 | 6/10 | 5/10 | 6/10 |
| Design | 7/10 | 9/10 | 6/10 | 7.3/10 |
| Financial Logic | 5/10 | 8/10 | 8/10 | 7/10 |
| Code Quality | 6/10 | 7/10 | 7/10 | 6.7/10 |
| **Overall** | **5.5/10** | **7.5/10** | **6.5/10** | **6.5/10** |

---

### Top 10 Priority Recommendations

#### P0 (Critical — Do First)
1. **Add a "Simple Mode" toggle** — Hide Workbench, Options, Macro, VEDA, and advanced sliders for retail users. Show only: Snapshot headline, Value Meter, 3 thesis bullets, and a "Buy/Hold/Sell" badge.
2. **Add tooltips everywhere** — WACC, EV/EBITDA, RSI, MACD, terminal growth, margin of safety — every jargon term needs a one-sentence explanation on hover.
3. **Add scenario presets** — "Conservative", "Moderate", "Aggressive" in the Tune tab. Pre-calibrate all sliders for each preset.

#### P1 (High Priority — Do Next)
4. **Add a single-page PDF export** — Every tab needs an export button. Institutional users need this for their notes. HNI users want to share with their CA.
5. **Improve data quality** — Add a paid data source (NSE India, Refinitiv) as a fallback. Show a "Data Quality" badge on every page (green = reliable, yellow = partial, red = major gaps).
6. **Add broker integration** — Import holdings from Zerodha, Upstox, Angel. This would make the Portfolio tab actually useful.
7. **Add backtesting** — The VEDA ranking table should show: "If you had bought the top 10 ranked stocks 1 year ago, your return would have been X% vs Nifty's Y%."

#### P2 (Medium Priority — Do Later)
8. **Add historical context** — Every chart and metric should show a 5-year trend. P/E over time. Revenue growth over time. Margin of safety over time.
9. **Add mobile responsiveness** — The app is desktop-first. Many Indian investors use phones as their primary device.
10. **Add push notifications** — Browser push for price alerts, earnings dates, and MoS crossings.

#### P3 (Nice to Have)
- Monte Carlo simulation in the workbench
- Multi-timeframe technical analysis
- Options strategy builder
- Family office multi-user support
- Custom archetype creation
- Webhook API for external systems
- CI/CD pipeline with staging environment

---

## Final Verdict

**ORVE is a genuinely impressive product.** The valuation methodology is institutional-grade. The UI is Awwards-level. The archetype-based routing is innovative. The data provenance system is honest. The VEDA engine is ambitious.

**The core problem:** ORVE tries to serve three very different audiences simultaneously. The retail investor is overwhelmed. The HNI investor is delighted. The institutional analyst sees potential but needs more rigor.

**The path forward:** Focus on the HNI segment (₹50L–₹5Cr portfolio). This is the sweet spot where ORVE's depth is appreciated but the UI isn't too complex. Add a "Simple Mode" for retail. Add "Professional Mode" (export, backtesting, custom data sources) for institutional. Don't try to be everything to everyone in one interface.

**Overall Product Rating: 7.5/10** — Excellent for HNI investors. Promising for institutional. Overwhelming for retail.

---

*Report generated by the ORVE Investor Evaluation Agent — Three personas, one codebase, zero compromises.*
