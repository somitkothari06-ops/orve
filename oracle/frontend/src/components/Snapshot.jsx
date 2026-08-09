import { useRef, useState, useMemo, useEffect } from "react";
import { Brain, Sparkles, ChevronRight, Activity, Shield, DollarSign, Zap } from "lucide-react";
import { getNarrative, vedaListCatalysts, getShareholding, getQuote, getEarningsTracker } from "../api";
import { fmtNum, fmtPct, fmtCrore } from "../format";
import { ConfidenceBadge } from "./Intelligence";
import { renderMarkdownBlocks, GuardBadge } from "./ui";
import { motion, useScroll, useTransform, useSpring } from "./motion";
import { TiltCard, Float, EASE, SPRING } from "../design-system";

function ParallaxSection({ children, className, speed = 0.15, delay: _delay = 0, style }) {
  const ref = useRef(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start end", "end start"] });
  const y = useTransform(scrollYProgress, [0, 1], [40 * speed, -40 * speed]);
  const opacity = useTransform(scrollYProgress, [0, 0.15, 0.85, 1], [0.7, 1, 1, 0.7]);
  const springY = useSpring(y, { stiffness: 50, damping: 20 });
  const springOp = useSpring(opacity, { stiffness: 50, damping: 20 });
  return (
    <motion.div ref={ref} className={className} style={{ y: springY, opacity: springOp, ...style }}>
      {children}
    </motion.div>
  );
}

function curSym(currency) {
  return currency === "INR" ? "₹" : currency;
}

function fmtCurrency(currency, value, decimals = 2) {
  if (value == null) return "—";
  return `${curSym(currency)} ${fmtNum(value, decimals)}`;
}

function buildNumbers(data) {
  const f = data.fundamentals || {};
  const m = data.multiples || {};
  const cone = data.volatility_cone || {};
  const sigs = data.signals || [];
  const rsi = sigs.find(s => s.name.startsWith("RSI"));
  const macd = sigs.find(s => s.name.startsWith("MACD"));
  const trend = sigs.find(s => s.name.startsWith("Trend"));
  const bb = sigs.find(s => s.name.startsWith("Bollinger"));
  return {
    current_price: fmtCurrency(data.currency, data.current_price),
    blended_fair_value: data.blended.base != null ? fmtCurrency(data.currency, data.blended.base, 0) : "—",
    blended_bear: data.blended.bear != null ? fmtCurrency(data.currency, data.blended.bear, 0) : "—",
    blended_bull: data.blended.bull != null ? fmtCurrency(data.currency, data.blended.bull, 0) : "—",
    upside_downside_to_fair_value: data.blended.upside_pct_base != null ? fmtPct(data.blended.upside_pct_base) : "—",
    margin_of_safety: data.blended.margin_of_safety_pct != null ? fmtPct(data.blended.margin_of_safety_pct) : "—",
    trailing_pe: fmtNum(f.trailing_pe),
    forward_pe_estimate: fmtNum(m.pe_historical_avg),
    trailing_eps: fmtNum(f.trailing_eps),
    book_value_per_share: fmtNum(f.book_value),
    price_to_book: fmtNum(m.pb_current),
    market_cap: fmtCrore(f.market_cap, data.currency),
    shares_outstanding: fmtNum(f.shares_outstanding),
    total_debt: fmtNum(f.total_debt),
    total_cash: fmtNum(f.total_cash),
    ebitda: fmtNum(f.ebitda),
    enterprise_value_ebitda: m.ev_ebitda_current != null ? fmtNum(m.ev_ebitda_current) : "N/A",
    return_on_equity: f.return_on_equity != null ? fmtPct(f.return_on_equity * 100) : "N/A",
    debt_to_equity: fmtNum(f.debt_to_equity),
    revenue_cagr_3yr: f.revenue_cagr_3y != null ? fmtPct(f.revenue_cagr_3y * 100) : "N/A",
    earnings_cagr_3yr: f.earnings_cagr_3y != null ? fmtPct(f.earnings_cagr_3y * 100) : "N/A",
    implied_value_from_multiples: m.implied_value_per_share != null ? fmtCurrency(data.currency, m.implied_value_per_share, 0) : "N/A",
    annualized_volatility: cone.annualized_volatility != null ? `${(cone.annualized_volatility * 100).toFixed(1)}%` : "N/A",
    rsi_period: "14",
    signal_rsi: rsi ? `${rsi.value} (${rsi.status})` : "N/A",
    signal_macd: macd ? `${(macd.value ?? 0).toFixed(1)} (${macd.status})` : "N/A",
    signal_trend: trend ? trend.status : "N/A",
    signal_bollinger: bb ? bb.status : "N/A",
    support_level: cone.support_level != null ? fmtCurrency(data.currency, cone.support_level) : "N/A",
    resistance_level: cone.resistance_level != null ? fmtCurrency(data.currency, cone.resistance_level) : "N/A",
  };
}

function computeSignals(data) {
  const { blended, multiples, fundamentals } = data;

  // When the backend cannot produce a valuation (loss-making, insufficient data),
  // blended.base is null. Fabricating signal verdicts from null upside/MoS produces
  // misleading numbers (e.g. −953% cushion for IDEA.NS). Return neutral N/A signals.
  if (blended.base == null) {
    return [
      { key: "Value", status: "neutral", label: "Not meaningful", icon: DollarSign },
      { key: "Quality", status: "neutral", label: "No valuation data", icon: Shield },
      { key: "Risk", status: "neutral", label: "N/A", icon: Activity },
    ];
  }

  const upside = blended.upside_pct_base ?? 0;

  const value = upside > 20 ? "bullish" : upside > 5 ? "neutral" : "bearish";
  const valueLabel = value === "bullish" ? `${fmtPct(upside)} upside` : value === "bearish" ? `${fmtPct(Math.abs(upside))} downside` : "Near fair value";

  const pe = fundamentals?.trailing_pe;
  const histPe = multiples?.pe_historical_avg;
  const quality = pe && histPe && pe < histPe ? "bullish" : pe && histPe && pe > histPe * 1.2 ? "bearish" : "neutral";
  const qualityLabel = quality === "bullish" ? "Below historical avg" : quality === "bearish" ? "Premium valuation" : "In-line";

  const mosPct = blended.margin_of_safety_pct ?? 0;
  const risk = mosPct >= 30 ? "bullish" : mosPct >= 15 ? "neutral" : "bearish";
  const riskLabel = mosPct < 0 ? "No margin of safety"
    : mosPct >= 30 ? `${fmtPct(mosPct)} safety cushion`
    : `Thin cushion (${fmtPct(mosPct)})`;

  return [
    { key: "Value", status: value, label: valueLabel, icon: DollarSign },
    { key: "Quality", status: quality, label: qualityLabel, icon: Shield },
    { key: "Risk", status: risk, label: riskLabel, icon: Activity },
  ];
}

// ORVE prices only what today's reported financials support; brokerage
// consensus usually bakes in a forward story (margin expansion, re-rating,
// management guidance) that ORVE deliberately doesn't assume. When the two
// disagree, say so plainly instead of leaving the user to wonder why.
function streetVsOrvePoint(data, analystView) {
  if (!analystView || !analystView.consensus) return null;
  const verdict = data.intelligence?.verdict;
  if (!verdict) return null;
  const streetBullish = /buy/i.test(analystView.consensus);
  const streetBearish = /sell/i.test(analystView.consensus);
  const orveBullish = verdict === "BUY";
  const orveBearish = verdict === "AVOID";
  const targetPct = analystView.price_targets?.upside_pct;
  const targetStr = targetPct != null
    ? ` (mean target implies ${fmtPct(Math.abs(targetPct))} ${targetPct >= 0 ? "upside" : "downside"})`
    : "";
  if ((streetBullish && orveBearish) || (streetBearish && orveBullish)) {
    return `Street consensus is "${analystView.consensus}"${targetStr} — that usually prices in forward growth or a re-rating the market expects, not just today's numbers. ORVE's ${verdict} reflects only what the reported financials support right now.`;
  }
  if ((streetBullish && orveBullish) || (streetBearish && orveBearish)) {
    return `Street consensus ("${analystView.consensus}"${targetStr}) points the same direction as ORVE's ${verdict} call here.`;
  }
  return null;
}

function computeRationale(data) {
  const points = [];
  const { blended, multiples, current_price, company_name, currency } = data;
  const shortName = company_name?.split(" ")[0] ?? data.ticker;
  const cs = curSym(currency);

  if (blended.base == null) {
    points.push(`Insufficient data to compute a fair value for ${shortName} — financial statements unavailable from all sources.`);
  } else if (blended.base > current_price) {
    points.push(`${shortName} trades at a ${fmtPct(Math.abs(blended.upside_pct_base))} discount to the blended fair value of ${cs}${fmtNum(blended.base, 0)}.`);
  } else {
    points.push(`${shortName} trades at a ${fmtPct(Math.abs(blended.upside_pct_base))} premium to the blended fair value of ${cs}${fmtNum(blended.base, 0)}.`);
  }

  if (multiples.pe_current != null && multiples.pe_historical_avg != null) {
    const overFair = blended.base != null && blended.base < current_price;
    if (multiples.pe_current < multiples.pe_historical_avg) {
      // Reconcile the tension when P/E looks cheap but the cash-flow model is cautious.
      points.push(overFair
        ? `On P/E, ${fmtNum(multiples.pe_current)}× is below its own ${fmtNum(multiples.pe_historical_avg)}× historical average — cheaper than the market has priced it before, even though the cash-flow model is more cautious.`
        : `P/E of ${fmtNum(multiples.pe_current)}× sits below its ${fmtNum(multiples.pe_historical_avg)}× historical average — inexpensive relative to its own history.`);
    } else {
      points.push(`P/E of ${fmtNum(multiples.pe_current)}× trades above its ${fmtNum(multiples.pe_historical_avg)}× historical average.`);
    }
  }

  if (blended.margin_of_safety_flag) {
    points.push(`The ${fmtPct(blended.margin_of_safety_pct)} discount to fair value is a reasonable-or-better cushion (15%+) against forecasting errors.`);
  } else if (blended.margin_of_safety_pct != null && blended.margin_of_safety_pct >= 0) {
    points.push(`The ${fmtPct(blended.margin_of_safety_pct)} discount to fair value is thin (below 15%) — a smaller cushion than we'd want before acting.`);
  } else if (blended.margin_of_safety_pct != null) {
    points.push(`Trading above fair value, there is no margin of safety — the price already bakes in optimistic assumptions.`);
  }

  return points;
}

function SpectrumBar({ data }) {
  const { blended, current_price, currency } = data;
  const cs = curSym(currency);

  // No valuation available (loss-maker, insufficient data) — show a clear N/A state
  // instead of deriving a spectrum from null/near-zero values.
  if (blended.base == null) {
    return (
      <div style={{ padding: "20px 0 8px" }}>
        <div style={{ fontSize: 12, color: "var(--ink-4)", textAlign: "center", padding: "16px 0" }}>
          Valuation not meaningful for this company — DCF and peer multiples require positive earnings.
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
          <div>
            <div className="eyebrow" style={{ marginBottom: 2 }}>Current Price</div>
            <div className="mono" style={{ fontSize: 16, color: "var(--ink)", fontWeight: 500 }}>
              {cs}{fmtNum(current_price, 0)}
            </div>
          </div>
          <div>
            <div className="eyebrow" style={{ marginBottom: 2 }}>Fair Value</div>
            <div className="mono" style={{ fontSize: 14, color: "var(--ink-4)", fontWeight: 400 }}>N/A</div>
          </div>
        </div>
      </div>
    );
  }

  const prices = [blended.bear, blended.base, blended.bull].filter(p => p != null);
  const min = Math.min(current_price, ...prices);
  const max = Math.max(current_price, ...prices);
  const range = max - min || 1;
  const fairPos = ((blended.base - min) / range) * 100;
  const currentPos = ((current_price - min) / range) * 100;
  const upside = blended.upside_pct_base ?? 0;
  const isUp = upside > 0;

  return (
    <div>
      <div className="spectrum-track" style={{ margin: "20px 0 16px" }}>
        <div className="spectrum-bg" />
        <motion.div
          className="spectrum-fill"
          initial={{ width: 0 }}
          animate={{ width: `${isUp ? currentPos : fairPos}%` }}
          transition={{ duration: 0.8, ease: EASE.machina, delay: 0.2 }}
          style={{ background: isUp ? "var(--up)" : "var(--down)", opacity: 0.4 }}
        />
        <motion.div className="spectrum-needle"
          initial={{ left: "0%" }}
          animate={{ left: `${currentPos}%` }}
          transition={{ duration: 0.8, ease: EASE.machina, delay: 0.3 }} />
        <motion.div
          className="spectrum-needle"
          initial={{ left: "0%", opacity: 0 }}
          animate={{ left: `${fairPos}%`, opacity: 1 }}
          transition={{ duration: 0.8, ease: EASE.machina, delay: 0.4 }}
          style={{ background: "var(--ink-4)", width: 1, height: 24, top: 4 }}
        />
        <motion.div
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.6 }}
          style={{ position: "absolute", left: `${fairPos}%`, bottom: -18, transform: "translateX(-50%)", fontSize: 9, color: "var(--ink-4)", fontFamily: "var(--mono)" }}>
          FV
        </motion.div>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 8 }}>
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.35 }}>
          <div className="eyebrow" style={{ marginBottom: 2 }}>Current</div>
          <div className="mono" style={{ fontSize: 16, color: "var(--ink)", fontWeight: 500 }}>
            {cs}{fmtNum(current_price, 0)}
          </div>
        </motion.div>
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.4 }}>
          <div className="eyebrow" style={{ marginBottom: 2 }}>Fair Value</div>
          <div className="mono" style={{ fontSize: 16, color: isUp ? "var(--up)" : "var(--down)", fontWeight: 500 }}>
            {cs}{fmtNum(blended.base, 0)}
          </div>
        </motion.div>
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.45 }}>
          <div className="eyebrow" style={{ marginBottom: 2 }}>{isUp ? "Upside" : "Downside"}</div>
          <div className="mono" style={{ fontSize: 16, color: isUp ? "var(--up)" : "var(--down)", fontWeight: 500 }}>
            {isUp ? "+" : "−"}{fmtPct(Math.abs(upside))}
          </div>
        </motion.div>
      </div>
    </div>
  );
}

function VolatilityCone({ data }) {
  const cone = data.volatility_cone;
  const bands = cone?.bands ?? [];
  if (!bands.length) return <div className="eyebrow" style={{ color: "var(--ink-4)", padding: 16, textAlign: "center" }}>No volatility data</div>;

  const allPrices = bands.flatMap(b => [b.upper_2sigma, b.lower_2sigma, b.upper_1sigma, b.lower_1sigma]);
  const minP = Math.min(...allPrices);
  const maxP = Math.max(...allPrices);
  const priceRange = maxP - minP || 1;

  const w = 400, h = 120, padL = 40, padR = 8, padT = 8, padB = 20;
  const drawW = w - padL - padR, drawH = h - padT - padB;
  const yPos = (price) => padT + drawH - ((price - minP) / priceRange) * drawH;
  const xPos = (i) => padL + (i / Math.max(bands.length - 1, 1)) * drawW;

  const upper1 = bands.map((b, i) => ({ x: xPos(i), y: yPos(b.upper_1sigma) }));
  const lower1 = bands.map((b, i) => ({ x: xPos(i), y: yPos(b.lower_1sigma) }));
  const upper2 = bands.map((b, i) => ({ x: xPos(i), y: yPos(b.upper_2sigma) }));
  const lower2 = bands.map((b, i) => ({ x: xPos(i), y: yPos(b.lower_2sigma) }));

  const p1 = upper1.map(p => `${p.x},${p.y}`).join(" ") + " " + [...lower1].reverse().map(p => `${p.x},${p.y}`).join(" ");
  const p2 = upper2.map(p => `${p.x},${p.y}`).join(" ") + " " + [...lower2].reverse().map(p => `${p.x},${p.y}`).join(" ");

  const currentY = yPos(data.current_price);
  const labels = bands.filter((_, i) => i === 0 || i === bands.length - 1 || bands[i].horizon_days === 21 || bands[i].horizon_days === 63);

  return (
    <div>
      <svg viewBox={`0 0 ${w} ${h}`} style={{ width: "100%", height: "auto", display: "block" }}>
        <motion.polygon points={p2} fill="rgba(71,226,102,0.04)" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.6 }} />
        <motion.polygon points={p1} fill="rgba(71,226,102,0.08)" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.6, delay: 0.1 }} />
        {upper2.map((p, i) => i === 0 ? null : (
          <motion.line key={`u2-${i}`} x1={upper2[i-1].x} y1={upper2[i-1].y} x2={p.x} y2={p.y}
            stroke="var(--up)" strokeWidth={0.5} opacity={0.2}
            initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.8, delay: 0.2 + i * 0.05 }} />
        ))}
        {upper1.map((p, i) => i === 0 ? null : (
          <motion.line key={`u1-${i}`} x1={upper1[i-1].x} y1={upper1[i-1].y} x2={p.x} y2={p.y}
            stroke="var(--up)" strokeWidth={1.5} opacity={0.6}
            initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.8, delay: 0.3 + i * 0.05 }} />
        ))}
        {lower1.map((p, i) => i === 0 ? null : (
          <motion.line key={`l1-${i}`} x1={lower1[i-1].x} y1={lower1[i-1].y} x2={p.x} y2={p.y}
            stroke="var(--down)" strokeWidth={1.5} opacity={0.6}
            initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.8, delay: 0.4 + i * 0.05 }} />
        ))}
        {lower2.map((p, i) => i === 0 ? null : (
          <motion.line key={`l2-${i}`} x1={lower2[i-1].x} y1={lower2[i-1].y} x2={p.x} y2={p.y}
            stroke="var(--down)" strokeWidth={0.5} opacity={0.2}
            initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.8, delay: 0.5 + i * 0.05 }} />
        ))}
        <motion.line x1={padL} y1={currentY} x2={w - padR} y2={currentY}
          stroke="var(--ink)" strokeWidth={1} strokeDasharray="3,3" opacity={0.4}
          initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.6, delay: 0.6 }} />
        {labels.map((b, i) => {
          const idx = bands.indexOf(b);
          const x = xPos(idx);
          return (
            <g key={i}>
              <line x1={x} y1={padT} x2={x} y2={h - padB} stroke="var(--line-soft)" strokeWidth={0.5} />
              <text x={x} y={h - 2} textAnchor="middle" fill="var(--ink-4)" fontSize={8} fontFamily="var(--mono)">{b.horizon_days}d</text>
            </g>
          );
        })}
        <text x={padL} y={padT - 2} fill="var(--ink-4)" fontSize={7} fontFamily="var(--mono)">+95%</text>
        <text x={padL} y={yPos(bands[0]?.upper_1sigma ?? 0) - 2} fill="var(--up)" fontSize={7} fontFamily="var(--mono)">+68%</text>
        <text x={padL} y={yPos(bands[0]?.lower_1sigma ?? 0) + 10} fill="var(--down)" fontSize={7} fontFamily="var(--mono)">-68%</text>
        <text x={padL} y={h - padB + 12} fill="var(--ink-4)" fontSize={7} fontFamily="var(--mono)">-95%</text>
      </svg>
      <div style={{ display: "flex", gap: 16, marginTop: 8, justifyContent: "center" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 10, color: "var(--ink-3)" }}>
          <span style={{ width: 8, height: 2, background: "var(--up)", borderRadius: 1 }} /> Bull path (68%)
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 10, color: "var(--ink-3)" }}>
          <span style={{ width: 8, height: 2, background: "var(--down)", borderRadius: 1 }} /> Bear path (68%)
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 10, color: "var(--ink-3)" }}>
          <span style={{ width: 8, height: 2, background: "var(--ink-4)", borderRadius: 1 }} /> Current
        </div>
      </div>
    </div>
  );
}

// Maps raw signal names → plain English label, category tag, and value formatter
const SIGNAL_META = {
  "RSI (14)": {
    label: "Momentum",
    category: "RSI",
    format: v => `${v}`,
    explain: v => v >= 70 ? "Overbought — stock may be overheated" : v <= 30 ? "Oversold — potential bounce zone" : "Neutral momentum",
    hint: "RSI measures buying/selling pressure. Above 70 = too hot, below 30 = too cold.",
  },
  "MACD histogram": {
    label: "Trend Strength",
    category: "MACD",
    format: v => `${v > 0 ? "+" : ""}${v}`,
    explain: v => v > 0 ? "Momentum building — uptrend strengthening" : v < 0 ? "Momentum fading — downtrend strengthening" : "No clear trend",
    hint: "MACD shows if a trend is gaining or losing strength.",
  },
  "Trend (price vs SMA50/200)": {
    label: "Price Trend",
    category: "Trend",
    format: v => `${v > 0 ? "+" : ""}${v}% vs 50-day avg`,
    explain: v => v > 0 ? "Price above both moving averages — uptrend" : v < 0 ? "Price below both moving averages — downtrend" : "Mixed — between averages",
    hint: "Compares current price to 50-day and 200-day averages. Above both = bullish trend.",
  },
  "Bollinger Bands position": {
    label: "Volatility Position",
    category: "Volatility",
    format: v => `${v}% within range`,
    explain: v => v >= 100 ? "At upper band — potential resistance" : v <= 0 ? "At lower band — potential support" : v > 70 ? "Near upper band — elevated" : v < 30 ? "Near lower band — compressed" : "Mid-range — normal",
    hint: "Shows where price sits within its normal trading range. Near edges = potential reversal.",
  },
}

function SignalCard({ signal, index }) {
  const meta = SIGNAL_META[signal.name] || {
    label: signal.name,
    category: "Signal",
    format: v => String(v),
    explain: () => "",
    hint: "",
  }
  const isUp = signal.status === "green"
  const isDown = signal.status === "red"
  const isNa = signal.status === "na"

  const accentColor = isUp ? "var(--up)" : isDown ? "var(--down)" : "var(--ink-4)"
  const bgColor = isUp ? "var(--up-dim)" : isDown ? "var(--down-dim)" : "rgba(255,255,255,0.02)"
  const borderColor = isUp ? "rgba(71,226,102,0.15)" : isDown ? "rgba(255,100,80,0.15)" : "rgba(255,255,255,0.06)"

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ ...SPRING.machina, delay: index * 0.05 }}
      style={{
        background: bgColor,
        border: `1px solid ${borderColor}`,
        borderRadius: "var(--radius)",
        padding: "12px 14px",
        display: "flex",
        flexDirection: "column",
        gap: 4,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <span className="eyebrow" style={{ fontSize: 9, color: "var(--ink-4)" }}>{meta.category}</span>
        <span style={{
          fontSize: 9, fontWeight: 600, padding: "1px 7px", borderRadius: 99,
          background: isUp ? "rgba(71,226,102,0.15)" : isDown ? "rgba(255,100,80,0.15)" : "rgba(255,255,255,0.06)",
          color: accentColor,
        }}>
          {isNa ? "N/A" : isUp ? "Bullish" : isDown ? "Bearish" : "Neutral"}
        </span>
      </div>
      <div style={{ fontSize: 12, fontWeight: 600, color: "var(--ink-1)" }}>{meta.label}</div>
      {!isNa && signal.value != null && (
        <div style={{ fontSize: 13, fontWeight: 700, color: accentColor, fontVariantNumeric: "tabular-nums" }}>
          {meta.format(signal.value)}
        </div>
      )}
      <div style={{ fontSize: 10, color: "var(--ink-3)", lineHeight: 1.4, marginTop: 2 }}>
        {isNa ? "Not enough price history yet" : meta.explain(signal.value)}
      </div>
    </motion.div>
  )
}

function TerminalFeed({ signals }) {
  if (!signals || signals.length === 0) return null
  return (
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
      {signals.map((s, i) => <SignalCard key={i} signal={s} index={i} />)}
    </div>
  )
}

function SignalChip({ label, status, icon: _Icon }) {
  const cls = status === "bullish" ? "bullish" : status === "bearish" ? "bearish" : "neutral";
  const isBull = cls === "bullish";
  const isBear = cls === "bearish";
  return (
    <motion.div className={`signal-chip ${cls}`}
      whileHover={{ scale: 1.02 }}
      style={{ background: isBull ? "var(--up-dim)" : isBear ? "var(--down-dim)" : "rgba(255,255,255,0.03)",
        border: `1px solid ${isBull ? "rgba(71,226,102,0.2)" : isBear ? "rgba(250,84,87,0.2)" : "rgba(255,255,255,0.06)"}`,
        color: isBull ? "var(--up)" : isBear ? "var(--down)" : "var(--ink-3)" }}>
      <motion.span
        animate={{ scale: [1, 1.3, 1] }}
        transition={{ repeat: Infinity, duration: 2, ease: "easeInOut" }}
        style={{ width: 6, height: 6, borderRadius: "50%",
          background: isBull ? "var(--up)" : isBear ? "var(--down)" : "var(--ink-4)", flexShrink: 0 }} />
      <span style={{ fontWeight: 600 }}>{label}</span>
    </motion.div>
  );
}

const TONE_COLOR = {
  green: "var(--up)", red: "var(--down)", warn: "var(--amber, #e8a13a)", neutral: "var(--ink-4)",
};

// Peek strip for the two intelligence signals not otherwise shown on Snapshot
// (forensic accounting score, factor lens) — deliberately just a number + one
// line, clicking through to the Intelligence tab for the full breakdown.
// Delivery signal and FD-beater already have their own full cards in
// OwnDataSignals below, so they're not duplicated here.
function QualitySignalsPeek({ data }) {
  const altman = data.forensic?.altman_z;
  const beneish = data.forensic?.beneish_m;
  const piotroski = data.factor?.piotroski;
  const hasForensic = altman?.available || beneish?.available;
  const hasFactor = piotroski?.available;
  if (!hasForensic && !hasFactor) return null;

  const zoneColor = { safe: "var(--up)", grey: "var(--warn)", distress: "var(--down)" };
  const bandColor = { strong: "var(--up)", moderate: "var(--warn)", weak: "var(--down)" };

  function goTo() {
    window.dispatchEvent(new CustomEvent("orve:switch-tab", { detail: "Intelligence" }));
  }

  return (
    <ParallaxSection className="machina-rim glass-panel" speed={0.1} style={{ gridArea: "quality", padding: 20 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
        <div className="eyebrow">Quality signals</div>
        <span onClick={goTo} style={{ fontSize: 11, color: "var(--ink-4)", cursor: "pointer", textDecoration: "underline" }}>
          Full breakdown →
        </span>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
        <div onClick={goTo}
          style={{ borderLeft: `2px solid ${hasForensic ? (zoneColor[altman?.zone] || "var(--line)") : "var(--line)"}`,
            paddingLeft: 12, cursor: "pointer" }}>
          <div className="eyebrow" style={{ marginBottom: 4 }}>Accounting quality</div>
          {hasForensic ? (
            <>
              <div style={{ fontSize: 14, fontWeight: 600, color: zoneColor[altman?.zone] || "var(--ink)", marginBottom: 4 }}>
                {altman?.available ? `Z''-Score ${altman.z_score} · ${altman.zone}` : "Z-Score unavailable"}
              </div>
              <p style={{ fontSize: 12, color: "var(--ink-3)", lineHeight: 1.5, margin: 0 }}>
                {beneish?.available
                  ? (beneish.elevated_risk ? "Elevated earnings-manipulation risk flagged" : "No elevated manipulation risk (Beneish M-Score)")
                  : "Distress-risk read from balance sheet, financials"}
              </p>
            </>
          ) : (
            <p style={{ fontSize: 12, color: "var(--ink-4)", margin: 0 }}>Not enough statement data yet.</p>
          )}
        </div>

        <div onClick={goTo}
          style={{ borderLeft: `2px solid ${hasFactor ? (bandColor[piotroski?.band] || "var(--line)") : "var(--line)"}`,
            paddingLeft: 12, cursor: "pointer" }}>
          <div className="eyebrow" style={{ marginBottom: 4 }}>Factor lens</div>
          {hasFactor ? (
            <>
              <div style={{ fontSize: 14, fontWeight: 600, color: bandColor[piotroski.band] || "var(--ink)", marginBottom: 4 }}>
                Piotroski {piotroski.score}/{piotroski.max_score} · {piotroski.band}
              </div>
              <p style={{ fontSize: 12, color: "var(--ink-3)", lineHeight: 1.5, margin: 0 }}>
                A mechanical, rules-based read — independent of the DCF above.
              </p>
            </>
          ) : (
            <p style={{ fontSize: 12, color: "var(--ink-4)", margin: 0 }}>Not enough statement data yet.</p>
          )}
        </div>
      </div>
    </ParallaxSection>
  );
}

function OwnDataSignals({ data, cs }) {
  const dsig = data.delivery_signal;
  const fd = data.fd_benchmark;
  const hasDelivery = dsig && dsig.signal && dsig.signal !== "INSUFFICIENT";
  const hasFd = fd && fd.available;
  if (!hasDelivery && !hasFd) return null;

  return (
    <ParallaxSection className="machina-rim glass-panel" speed={0.1} style={{ gridArea: "own", padding: 20 }}>
      <div className="eyebrow" style={{ marginBottom: 12 }}>Own-data signals · NSE delivery + FD frame</div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
        {/* Delivery conviction */}
        <div style={{ borderLeft: `2px solid ${TONE_COLOR[dsig?.tone] || "var(--line)"}`, paddingLeft: 12 }}>
          <div className="eyebrow" style={{ marginBottom: 4 }}>Delivery signal</div>
          {hasDelivery ? (
            <>
              <div style={{ fontSize: 14, fontWeight: 600, color: TONE_COLOR[dsig.tone] || "var(--ink)", marginBottom: 4 }}>
                {dsig.headline}
              </div>
              <p style={{ fontSize: 12, color: "var(--ink-3)", lineHeight: 1.5, margin: 0 }}>{dsig.detail}</p>
              {dsig.recent_delivery_pct != null && (
                <div className="mono" style={{ fontSize: 11, color: "var(--ink-4)", marginTop: 6 }}>
                  {dsig.recent_delivery_pct}% recent vs {dsig.baseline_delivery_pct}% norm · price {dsig.price_trend_pct > 0 ? "+" : ""}{dsig.price_trend_pct}%
                </div>
              )}
            </>
          ) : (
            <p style={{ fontSize: 12, color: "var(--ink-4)", margin: 0 }}>Delivery % not available for this stock yet.</p>
          )}
        </div>

        {/* FD-beater frame */}
        <div style={{ borderLeft: `2px solid ${hasFd ? (fd.beats_fd ? "var(--up)" : "var(--down)") : "var(--line)"}`, paddingLeft: 12 }}>
          <div className="eyebrow" style={{ marginBottom: 4 }}>Vs a fixed deposit</div>
          {hasFd ? (
            <>
              <div style={{ fontSize: 14, fontWeight: 600, color: fd.beats_fd ? "var(--up)" : "var(--down)", marginBottom: 4 }}>
                {fd.headline}
              </div>
              <p style={{ fontSize: 12, color: "var(--ink-3)", lineHeight: 1.5, margin: 0 }}>{fd.detail}</p>
              <div className="mono" style={{ fontSize: 11, color: "var(--ink-4)", marginTop: 6 }}>
                ~{fd.implied_cagr_pct}%/yr implied vs {fd.fd_cagr_pct}% FD · must reach {cs}{fmtNum(fd.price_to_beat_fd, 0)}
              </div>
            </>
          ) : (
            <p style={{ fontSize: 12, color: "var(--ink-4)", margin: 0 }}>Needs a valid price and fair value to compare.</p>
          )}
        </div>
      </div>
    </ParallaxSection>
  );
}

export default function Snapshot({ data, onSeeDetails }) {
  const [story, setStory] = useState(null);
  const [guard, setGuard] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [catalysts, setCatalysts] = useState([]);
  const [ownership, setOwnership] = useState(null);
  const [quote, setQuote] = useState(null);
  const [analystView, setAnalystView] = useState(null);
  const signals = useMemo(() => computeSignals(data), [data]);
  const baseRationale = useMemo(() => computeRationale(data), [data]);
  const rationale = useMemo(() => {
    const street = streetVsOrvePoint(data, analystView);
    return street ? [...baseRationale, street] : baseRationale;
  }, [baseRationale, data, analystView]);
  const shortName = data.company_name?.split(" ")[0] ?? data.ticker;
  const upside = data.blended?.upside_pct_base ?? 0;
  const isUp = upside > 0;
  const cs = curSym(data.currency);

  useEffect(() => {
    if (!data.ticker) return;
    vedaListCatalysts(data.ticker).then((res) => setCatalysts(res.catalysts || [])).catch(() => {});
  }, [data.ticker]);

  useEffect(() => {
    if (!data.ticker) return;
    getEarningsTracker(data.ticker).then((res) => setAnalystView(res.analyst_view || null)).catch(() => {});
  }, [data.ticker]);

  useEffect(() => {
    if (!data.ticker) return;
    getShareholding(data.ticker).then(setOwnership).catch(() => {});
  }, [data.ticker]);

  useEffect(() => {
    if (!data.ticker) return;
    getQuote(data.ticker).then(setQuote).catch(() => {});
  }, [data.ticker]);

  async function tellStory() {
    setLoading(true); setError(null);
    try {
      const result = await getNarrative(data.ticker, buildNumbers(data));
      setStory(result.narrative);
      setGuard(result.guard);
    } catch (e) { setError(e instanceof Error ? e.message : "Couldn't load the story"); }
    finally { setLoading(false); }
  }

  return (
    <div className="snapshot-grid">
      <TiltCard interactive tiltAmount={5} mode="machina" style={{ gridArea: "valuation", padding: 20 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
          <div className="eyebrow">Valuation spectrum</div>
          <Float amplitude={4} speed={0.6}>
            <div className="mono" style={{ fontSize: 11, color: isUp ? "var(--up)" : "var(--down)" }}>{shortName}</div>
          </Float>
        </div>
        <h2 className="serif" style={{ fontSize: 20, fontWeight: 500, margin: "0 0 4px", letterSpacing: "-0.01em" }}>
          {isUp ? "Undervalued" : "Overvalued"} by {fmtPct(Math.abs(upside))}
        </h2>
        <p style={{ fontSize: 12, color: "var(--ink-3)", margin: "0 0 8px", lineHeight: 1.5 }}>
          Current price {cs}{fmtNum(data.current_price, 0)} vs{" "}
          <span title="A weighted mix of the valuation methods that fit this company (e.g. DCF, peer P/E, EV/EBITDA) — not a single model."
            style={{ borderBottom: "1px dotted var(--ink-4)", cursor: "help" }}>blended fair value</span> of {cs}{fmtNum(data.blended.base, 0)}
          {data.blended.bear != null && data.blended.bull != null && (
            <> (range {cs}{fmtNum(data.blended.bear, 0)}–{cs}{fmtNum(data.blended.bull, 0)})</>
          )}
        </p>
        <SpectrumBar data={data} />
      </TiltCard>

      {data.archetype && (
        <motion.div
          initial={{ opacity: 0, y: -6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.25 }}
          style={{ gridColumn: "1 / -1", display: "flex", alignItems: "center", gap: 10,
            padding: "10px 16px", background: "var(--bg-elev)", border: "1px solid var(--line)",
            borderRadius: "var(--radius)", fontSize: 12 }}>
          <span style={{ padding: "2px 10px", borderRadius: 999, background: "rgba(0,217,255,0.12)",
            border: "1px solid var(--cyan)", color: "var(--cyan)", fontSize: 11, fontWeight: 600,
            letterSpacing: "0.06em", textTransform: "uppercase", flexShrink: 0 }}>
            {data.archetype.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase())}
          </span>
          <span style={{ color: "var(--ink-3)", lineHeight: 1.5 }}>{data.archetype_reason}</span>
          {data.primary_method && (
            <span style={{ marginLeft: "auto", flexShrink: 0, fontSize: 11, color: "var(--ink-4)" }}>
              Primary method: <span className="mono" style={{ color: "var(--ink-3)" }}>{data.primary_method.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase())}</span>
            </span>
          )}
        </motion.div>
      )}

      {/* ORVE Score badge */}
      {data.intelligence?.orve_score != null && (() => {
        const score = data.intelligence.orve_score;
        const verdict = data.intelligence.verdict;
        const scoreColor = score >= 70 ? "var(--up)" : score >= 50 ? "var(--warn)" : "var(--down)";
        const verdictBg  = score >= 70 ? "rgba(34,197,94,0.10)" : score >= 50 ? "rgba(251,191,36,0.10)" : "rgba(239,68,68,0.10)";
        return (
          <motion.div
            initial={{ opacity: 0, y: -4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.22, delay: 0.05 }}
            style={{ gridColumn: "1 / -1", display: "flex", alignItems: "center", gap: 12,
              padding: "10px 16px", background: verdictBg, border: `1px solid ${scoreColor}30`,
              borderRadius: "var(--radius)", fontSize: 12 }}>
            <Brain size={14} style={{ color: scoreColor, flexShrink: 0 }} />
            <span style={{ fontSize: 11, color: "var(--ink-4)", letterSpacing: "0.08em" }}>ORVE SCORE</span>
            <span className="mono" style={{ fontSize: 16, fontWeight: 700, color: scoreColor }}>{Math.round(score)}</span>
            <span style={{ padding: "2px 9px", borderRadius: 999, background: `${scoreColor}22`,
              border: `1px solid ${scoreColor}55`, color: scoreColor, fontSize: 11, fontWeight: 700,
              letterSpacing: "0.1em" }}>{verdict}</span>
            <ConfidenceBadge confidence={data.intelligence?.data_confidence} />
            <span style={{ color: "var(--ink-4)", fontSize: 11.5 }}>
              {verdict === "BUY" ? "Fundamentals and value align — worth a closer look."
               : verdict === "WATCH" ? "Mixed signals — some strengths, check the Intelligence tab."
               : "Key risks identified — review the Intelligence tab before proceeding."}
            </span>
            <span style={{ marginLeft: "auto", fontSize: 11, color: scoreColor, cursor: "pointer", textDecoration: "underline" }}
              onClick={() => window.dispatchEvent(new CustomEvent("orve:switch-tab", { detail: "Intelligence" }))}>
              Full breakdown →
            </span>
          </motion.div>
        );
      })()}

      <TiltCard interactive tiltAmount={4} mode="machina" style={{ gridArea: "signals", padding: 20 }}>
        <div className="eyebrow" style={{ marginBottom: 14 }}>Signal board</div>
        <div className="signal-grid">
          {signals.map((s, i) => (
            <motion.div key={s.key}
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: 0.1 + i * 0.06, ...SPRING.kinetic }}>
              <div style={{ fontSize: 10, color: "var(--ink-4)", marginBottom: 4, letterSpacing: "0.03em", textTransform: "uppercase" }}>
                {s.key}
              </div>
              <SignalChip label={s.label} status={s.status} icon={s.icon} />
            </motion.div>
          ))}
        </div>
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.4 }}
          style={{ marginTop: 14, paddingTop: 14, borderTop: "1px solid var(--line)", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span className="eyebrow">ORVE Verdict</span>
          {(() => {
            const v = data.intelligence?.verdict;
            const vColor = v === "BUY" ? "var(--up)" : v === "AVOID" ? "var(--down)" : "var(--ink-3)";
            const vLabel = v === "BUY" ? "BUY" : v === "AVOID" ? "AVOID" : "WATCH";
            return (
              <motion.span className="mono" style={{ fontSize: 18, color: vColor, fontWeight: 600 }}
                initial={{ scale: 0.5, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} transition={{ delay: 0.5, ...SPRING.kinetic }}>
                {vLabel}
              </motion.span>
            );
          })()}
        </motion.div>
      </TiltCard>

      <ParallaxSection className="machina-rim glass-panel" speed={0.12} style={{ gridArea: "rationale", padding: 20 }}>
        <div className="eyebrow" style={{ marginBottom: 14 }}>Investment rationale</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          {rationale.map((point, i) => (
            <motion.div key={i}
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.05 + i * 0.04, ...SPRING.machina }}
              style={{ display: "flex", gap: 10, alignItems: "flex-start" }}>
              <span className="mono" style={{ fontSize: 10, color: "var(--ink-4)", marginTop: 3, flexShrink: 0 }}>
                {String(i + 1).padStart(2, "0")}
              </span>
              <p style={{ margin: 0, fontSize: 13, lineHeight: 1.6, color: "var(--ink-2)" }}>{point}</p>
            </motion.div>
          ))}
        </div>
      </ParallaxSection>

      <ParallaxSection className="machina-rim glass-panel" speed={0.08} style={{ gridArea: "cone", padding: 20 }}>
        <div className="eyebrow" style={{ marginBottom: 14 }}>12M forward volatility cone</div>
        <VolatilityCone data={data} />
        <p style={{ margin: "10px 0 0", fontSize: 11, color: "var(--ink-4)", lineHeight: 1.5 }}>
          Projected price range based on {data.volatility_cone?.annualized_volatility != null ? `${(data.volatility_cone.annualized_volatility * 100).toFixed(0)}%` : "N/A"} annualized volatility. The cone widens as uncertainty grows with time.
        </p>
      </ParallaxSection>

      <OwnDataSignals data={data} cs={cs} />
      <QualitySignalsPeek data={data} />

      <motion.div className="glass-panel" style={{ gridArea: "feed", padding: 20 }}
        initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35, delay: 0.1, ease: EASE.machina }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
          <div className="eyebrow">Institutional narrative</div>
          <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
            {!story && (
              <motion.button onClick={tellStory} disabled={loading}
                whileHover={{ scale: 1.03 }} whileTap={{ scale: 0.97 }}
                style={{ display: "inline-flex", alignItems: "center", gap: 5, padding: "5px 12px", borderRadius: 999,
                  border: "1px solid var(--line-strong)", background: "var(--card-bg)", color: "var(--ink)", fontSize: 11, fontWeight: 600,
                  cursor: loading ? "not-allowed" : "pointer", opacity: loading ? 0.6 : 1 }}>
                {loading ? "Writing..." : "Generate story"} <Sparkles size={13} />
              </motion.button>
            )}
            {onSeeDetails && (
              <motion.button onClick={onSeeDetails}
                whileHover={{ scale: 1.03 }} whileTap={{ scale: 0.97 }}
                style={{ display: "inline-flex", alignItems: "center", gap: 4, padding: "5px 12px", borderRadius: 999,
                  border: "1px solid var(--line-strong)", background: "var(--card-bg)", color: "var(--ink)", fontSize: 11, fontWeight: 600, cursor: "pointer" }}>
                Full analysis <ChevronRight size={13} />
              </motion.button>
            )}
          </div>
        </div>

        {!story && !loading && !error && (
          <div style={{ background: "var(--bg-deep)", border: "1px solid var(--line)", borderRadius: "var(--radius)", padding: 16, marginBottom: 16 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 10 }}>
              <Brain size={20} style={{ color: "var(--ink-4)", flexShrink: 0 }} />
              <div>
                <div style={{ fontSize: 13, fontWeight: 500, color: "var(--ink)" }}>LLM Narrative</div>
                <div className="eyebrow">On-demand analysis</div>
              </div>
            </div>
            <p style={{ margin: 0, fontSize: 12, color: "var(--ink-3)", lineHeight: 1.6 }}>
              Generate an AI-powered investment thesis for {shortName}. The narrative combines valuation math, quality signals, and competitive moat analysis. Every figure is cross-checked against computed data.
            </p>
          </div>
        )}

        {loading && (
          <div className="skeleton-stack" style={{ display: "flex", flexDirection: "column", gap: 6, marginBottom: 16 }}>
            {[92, 74, 84, 64].map((w, i) => (
              <div key={i} style={{ height: 12, width: `${w}%`, background: "var(--panel-2)", borderRadius: 4, animation: "shimmer 1s ease infinite alternate" }} />
            ))}
          </div>
        )}

        {error && (
          <div style={{ padding: 12, background: "var(--down-dim)", border: "1px solid var(--down)", borderRadius: "var(--radius)", color: "var(--down)", fontSize: 12, marginBottom: 16 }}>
            {error}
          </div>
        )}

        {story && (
          <div style={{ marginBottom: 16 }}>
            <div style={{ background: "var(--bg-deep)", border: "1px solid var(--line)", borderRadius: "var(--radius)", padding: 16 }}>
              {renderMarkdownBlocks(story, 17)}
              {guard && <GuardBadge ok={guard.ok} unverified={guard.unverified} />}
            </div>
          </div>
        )}

        {catalysts.length > 0 && (
          <div style={{ marginTop: 16 }}>
            <div className="eyebrow" style={{ marginBottom: 8, display: "flex", alignItems: "center", gap: 6 }}>
              <Zap size={12} /> Catalyst Log ({catalysts.length})
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
              {catalysts.slice(0, 5).map((c) => (
                <div key={c.id} style={{
                  display: "flex", gap: 8, alignItems: "flex-start",
                  padding: "6px 8px", borderRadius: 6, fontSize: 11,
                  background: "var(--panel-2)", border: "1px solid var(--line)",
                }}>
                  <span style={{
                    fontSize: 9, fontWeight: 600, padding: "1px 5px", borderRadius: 3,
                    background: c.materiality === "high" ? "rgba(250,84,87,0.2)" : c.materiality === "medium" ? "rgba(229,192,123,0.2)" : "rgba(255,255,255,0.05)",
                    color: c.materiality === "high" ? "var(--down)" : c.materiality === "medium" ? "var(--warn)" : "var(--ink-4)",
                    whiteSpace: "nowrap", flexShrink: 0,
                  }}>
                    {c.event_type}
                  </span>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ color: "var(--ink)", lineHeight: 1.4 }}>{c.headline}</div>
                    {c.description && <div style={{ color: "var(--ink-3)", marginTop: 2 }}>{c.description}</div>}
                  </div>
                  {c.estimated_value_inr != null && (
                    <span className="mono" style={{ fontSize: 10, color: "var(--ink-4)", flexShrink: 0 }}>
                      ₹{c.estimated_value_inr}Cr
                    </span>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
        <div style={{ marginTop: 16 }}>
          <div className="eyebrow" style={{ marginBottom: 10 }}>Technical Signals</div>
          <TerminalFeed signals={data?.signals} />
        </div>
      </motion.div>

      {(ownership?.current || quote) && (
        <motion.div className="glass-panel" style={{ gridArea: "stats", padding: "12px 16px" }}
          initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.28, delay: 0.12 }}>
          <div style={{ display: "flex", gap: 24, alignItems: "center", flexWrap: "wrap" }}>
            {quote && quote.week_52_high != null && quote.week_52_low != null && (
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <span className="eyebrow">52W Range</span>
                <span className="mono" style={{ fontSize: 12, color: "var(--ink-3)" }}>
                  {fmtCurrency(data.currency, quote.week_52_low, 0)}
                </span>
                <div style={{ width: 64, height: 4, borderRadius: 2, background: "var(--panel-2)", position: "relative" }}>
                  <div style={{ position: "absolute", left: `${Math.min(Math.max(((data.current_price - quote.week_52_low) / (quote.week_52_high - quote.week_52_low)) * 100, 0), 100)}%`, width: 8, height: 8, borderRadius: "50%", background: "var(--ink)", top: -2, transform: "translateX(-50%)" }} />
                </div>
                <span className="mono" style={{ fontSize: 12, color: "var(--ink-3)" }}>
                  {fmtCurrency(data.currency, quote.week_52_high, 0)}
                </span>
              </div>
            )}
            {ownership?.current?.Promoters != null && (
              <OwnershipStat label="Promoters" value={ownership.current.Promoters} change={ownership.qoq_change?.Promoters} color="#f6ad55" />
            )}
            {ownership?.current?.FIIs != null && (
              <OwnershipStat label="FIIs" value={ownership.current.FIIs} change={ownership.qoq_change?.FIIs} color="#63b3ed" />
            )}
            {ownership?.current?.DIIs != null && (
              <OwnershipStat label="DIIs" value={ownership.current.DIIs} change={ownership.qoq_change?.DIIs} color="#9ae6b4" />
            )}
          </div>
        </motion.div>
      )}
    </div>
  );
}

function OwnershipStat({ label, value, change, color }) {
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
      <span style={{ width: 8, height: 8, borderRadius: 2, background: color, flexShrink: 0 }} />
      <div>
        <div style={{ fontSize: 10, color: "var(--ink-4)", lineHeight: 1.2 }}>{label}</div>
        <div style={{ display: "flex", alignItems: "baseline", gap: 4 }}>
          <span className="mono" style={{ fontSize: 13, color: "var(--ink)", fontWeight: 500 }}>{value.toFixed(2)}%</span>
          {change !== undefined && change !== 0 && (
            <span className="mono" style={{ fontSize: 10, color: change > 0 ? "var(--up)" : "var(--down)" }}>
              {change > 0 ? "▲" : "▼"}{Math.abs(change).toFixed(2)}%
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
