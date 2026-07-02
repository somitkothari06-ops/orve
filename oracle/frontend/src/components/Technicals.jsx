import { useState, useRef, useCallback, useMemo } from "react";
import { TrendingUp, TrendingDown, Equal, Activity } from "lucide-react";
import { motion } from "./motion";
import { fmtNum, fmtPct } from "../format";

function ema(arr, period) {
  const k = 2 / (period + 1);
  const result = [arr[0]];
  for (let i = 1; i < arr.length; i++) {
    result.push(arr[i] * k + result[i - 1] * (1 - k));
  }
  return result;
}

function computeRsi(arr, period) {
  const changes = [];
  for (let i = 1; i < arr.length; i++) changes.push(arr[i] - arr[i - 1]);
  const gains = changes.map(c => (c > 0 ? c : 0));
  const losses = changes.map(c => (c < 0 ? -c : 0));
  const avgGain = [gains.slice(0, period).reduce((a, b) => a + b, 0) / period];
  const avgLoss = [losses.slice(0, period).reduce((a, b) => a + b, 0) / period];
  for (let i = period; i < gains.length; i++) {
    avgGain.push((avgGain[avgGain.length - 1] * (period - 1) + gains[i]) / period);
    avgLoss.push((avgLoss[avgLoss.length - 1] * (period - 1) + losses[i]) / period);
  }
  const rs = avgGain.map((g, i) => (avgLoss[i] === 0 ? 100 : g / avgLoss[i]));
  return rs.map(r => 100 - 100 / (1 + r));
}

export default function Technicals({ data }) {
  const [timeframe, setTimeframe] = useState("1D");
  const [showEma, setShowEma] = useState(true);
  const [showBB, setShowBB] = useState(true);
  const [mousePos, setMousePos] = useState({ x: -200, y: -200 });
  const [tooltipIdx, setTooltipIdx] = useState(null);
  const chartRef = useRef(null);

  const rsiSignal = data?.signals?.find(s => s.name.startsWith("RSI")) ?? null;
  const macdSignalData = data?.signals?.find(s => s.name.startsWith("MACD")) ?? null;

  const prices = data?.price_chart ?? [];
  const closes = useMemo(() => prices.map(p => p.Close), [prices]);

  const ema20 = useMemo(() => (closes.length > 20 ? ema(closes, 20) : []), [closes]);
  const ema50 = useMemo(() => (closes.length > 50 ? ema(closes, 50) : []), [closes]);
  const rsiValues = useMemo(() => (closes.length > 14 ? computeRsi(closes, 14) : []), [closes]);

  const macdLine = useMemo(() => {
    if (closes.length < 26) return [];
    const e12 = ema(closes, 12);
    const e26 = ema(closes, 26);
    return e12.map((v, i) => v - e26[i]);
  }, [closes]);

  const macdSignal = useMemo(() => {
    if (macdLine.length < 9) return [];
    return ema(macdLine, 9);
  }, [macdLine]);

  const macdHist = useMemo(() => macdLine.map((v, i) => v - (macdSignal[i] ?? 0)), [macdLine, macdSignal]);

  const chartData = useMemo(
    () =>
      prices.map((p, i) => ({
        ...p,
        ema20: ema20[i] ?? null,
        ema50: ema50[i] ?? null,
      })),
    [prices, ema20, ema50],
  );

  const currentPrice = data?.current_price ?? closes[closes.length - 1] ?? 0;
  const prevPrice = closes[closes.length - 2] ?? currentPrice;
  const priceUp = currentPrice >= prevPrice;
  const priceChange = currentPrice - prevPrice;
  const priceChangePct = prevPrice ? (priceChange / prevPrice) * 100 : 0;

  const handleMouseMove = useCallback(
    (e) => {
      if (!chartRef.current || chartData.length < 2) return;
      const rect = chartRef.current.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;
      setMousePos({ x, y });
      const chartW = rect.width - 80;
      const idx = Math.round(((x - 60) / chartW) * (chartData.length - 1));
      setTooltipIdx(Math.max(0, Math.min(chartData.length - 1, idx)));
    },
    [chartData.length],
  );
  const handleMouseLeave = useCallback(() => {
    setMousePos({ x: -200, y: -200 });
    setTooltipIdx(null);
  }, []);

  const W = 900;
  const H = 360;
  const padL = 55;
  const padR = 15;
  const padT = 15;
  const padB = 25;
  const chartW = W - padL - padR;
  const chartH = H - padT - padB;

  const minPrice = closes.length > 0 ? Math.min(
    ...closes.map((c, i) =>
      Math.min(c, showBB && prices[i]?.bb_lower != null ? prices[i].bb_lower : c),
    ),
    0,
  ) : 0;
  const maxPrice = closes.length > 0 ? Math.max(
    ...closes.map((c, i) =>
      Math.max(c, showBB && prices[i]?.bb_upper != null ? prices[i].bb_upper : c),
    ),
    currentPrice,
  ) : currentPrice || 1;
  const priceRange = maxPrice - minPrice || 1;

  const scaleY = useCallback((v) => padT + chartH * (1 - (v - minPrice) / priceRange), [minPrice, priceRange]);
  const scaleX = useCallback((i) => padL + (i / Math.max(chartData.length - 1, 1)) * chartW, [chartData.length]);

  const closePath = useMemo(
    () =>
      chartData.length > 1
        ? chartData.map((d, i) => `${i === 0 ? "M" : "L"}${scaleX(i)},${scaleY(d.Close)}`).join(" ")
        : "",
    [chartData, scaleX, scaleY],
  );
  const ema20Path = useMemo(
    () =>
      chartData.length > 1
        ? chartData
            .map((d, i) => (d.ema20 != null ? `${i === 0 ? "M" : "L"}${scaleX(i)},${scaleY(d.ema20)}` : ""))
            .filter(Boolean)
            .join(" ")
        : "",
    [chartData, scaleX, scaleY],
  );
  const ema50Path = useMemo(
    () =>
      chartData.length > 1
        ? chartData
            .map((d, i) => (d.ema50 != null ? `${i === 0 ? "M" : "L"}${scaleX(i)},${scaleY(d.ema50)}` : ""))
            .filter(Boolean)
            .join(" ")
        : "",
    [chartData, scaleX, scaleY],
  );

  const bbUpperPath = useMemo(
    () =>
      chartData.length > 1
        ? chartData
            .map((d, i) => `${i === 0 ? "M" : "L"}${scaleX(i)},${scaleY(d.bb_upper ?? d.Close)}`)
            .join(" ")
        : "",
    [chartData, scaleX, scaleY],
  );
  const bbLowerPath = useMemo(
    () =>
      chartData.length > 1
        ? chartData
            .map((d, i) => `${i === 0 ? "M" : "L"}${scaleX(i)},${scaleY(d.bb_lower ?? d.Close)}`)
            .join(" ")
        : "",
    [chartData, scaleX, scaleY],
  );
  const bbAreaPath = useMemo(() => {
    if (chartData.length < 2) return "";
    const upper = chartData
      .map((d, i) => `${i === 0 ? "M" : "L"}${scaleX(i)},${scaleY(d.bb_upper ?? d.Close)}`)
      .join(" ");
    const lower = chartData
      .slice()
      .reverse()
      .map((d, i) => `L${scaleX(chartData.length - 1 - i)},${scaleY(d.bb_lower ?? d.Close)}`)
      .join(" ");
    return `${upper} ${lower} Z`;
  }, [chartData, scaleX, scaleY]);

  const yTicksArr = useMemo(() => {
    const n = 5;
    const step = priceRange / n;
    return Array.from({ length: n + 1 }, (_, i) => minPrice + i * step);
  }, [minPrice, priceRange]);

  const tooltipDatum = tooltipIdx != null && chartData[tooltipIdx] ? chartData[tooltipIdx] : null;
  const tooltipX = tooltipDatum ? scaleX(tooltipIdx) : 0;
  const tooltipFlip = tooltipX > W - 170;

  const alerts = useMemo(() => {
    const items = [];
    if (rsiSignal) {
      const v = rsiSignal.value;
      if (v > 70) items.push({ type: "overbought", label: "RSI overbought", detail: `RSI at ${v.toFixed(1)} — selling pressure`, color: "var(--down)" });
      else if (v < 30) items.push({ type: "oversold", label: "RSI oversold", detail: `RSI at ${v.toFixed(1)} — buying opportunity`, color: "var(--up)" });
      else if (v > 50) items.push({ type: "bullish", label: "RSI bullish momentum", detail: `RSI at ${v.toFixed(1)} above midline`, color: "var(--up)" });
      else items.push({ type: "bearish", label: "RSI bearish momentum", detail: `RSI at ${v.toFixed(1)} below midline`, color: "var(--down)" });
    }
    if (macdSignalData) {
      const dir = macdSignalData.status === "green" ? "Bullish" : "Bearish";
      items.push({
        type: "macd",
        label: `MACD ${dir} crossover`,
        detail: `Signal line ${dir.toLowerCase()} direction`,
        color: macdSignalData.status === "green" ? "var(--up)" : "var(--down)",
      });
    }
    if (data?.volatility_cone?.annualized_volatility != null) {
      const vol = data.volatility_cone.annualized_volatility;
      items.push({
        type: "volatility",
        label: vol > 0.4 ? "High volatility" : "Normal volatility",
        detail: `${(vol * 100).toFixed(1)}% annualized`,
        color: vol > 0.4 ? "var(--down)" : "var(--up)",
      });
    }
    return items.slice(0, 5);
  }, [rsiSignal, macdSignalData, data]);

  const confidenceScore = useMemo(() => {
    if (!data?.signals?.length) return null;
    const bullish = data.signals.filter(s => s.status === "green").length;
    const bearish = data.signals.filter(s => s.status === "red").length;
    const total = data.signals.length;
    return Math.round(((bullish / total) * 0.7 + (1 - bearish / total) * 0.3) * 100);
  }, [data]);

  if (!data || (!data?.signals?.length && (!prices || !prices.length))) {
    return (
      <div className="loading-state">
        <Activity size={20} />
        Loading technical data…
      </div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.32, ease: [0.22, 1, 0.36, 1] }}
      style={{ display: "grid", gridTemplateColumns: "3fr 9fr", gap: 12, alignItems: "start" }}
    >
      {/* ─── LEFT SIDEBAR ─── */}
      <div className="glass-panel" style={{ padding: 20 }}>
        <span className="eyebrow">TECHNICAL TRENDS</span>
        <h2 className="serif" style={{ fontSize: 22, fontWeight: 500, lineHeight: 1.2, margin: "6px 0 8px" }}>
          Price Action &amp; Momentum
        </h2>
        <p style={{ fontSize: 12, color: "var(--ink-3)", lineHeight: 1.6, margin: 0 }}>
          {data?.company_name ?? data?.ticker} trading at {fmtNum(currentPrice)} with
          {priceUp ? " bullish " : " bearish "} bias.
          {rsiSignal
            ? ` RSI at ${rsiSignal.value.toFixed(1)} indicates ${rsiSignal.value > 50 ? "buying pressure" : "selling pressure"}.`
            : ""}
        </p>

        {/* Confidence */}
        <div style={{ marginTop: 20 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
            <span className="eyebrow">CONFIDENCE</span>
            <span className="mono" style={{ fontSize: 13, color: "var(--ink)" }}>
              {confidenceScore}%
            </span>
          </div>
          <div style={{ height: 3, background: "var(--panel-2)", borderRadius: 999, overflow: "hidden" }}>
            <motion.div
              initial={{ width: 0 }}
              animate={{ width: `${confidenceScore}%` }}
              transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1] }}
              style={{
                height: "100%",
                borderRadius: 999,
                background:
                  confidenceScore > 60 ? "var(--up)" : confidenceScore > 40 ? "var(--flat)" : "var(--down)",
              }}
            />
          </div>
        </div>

        {/* What Changed */}
        <div style={{ marginTop: 24 }}>
          <span className="eyebrow" style={{ display: "block", marginBottom: 12 }}>
            WHAT CHANGED
          </span>
          {alerts.length === 0 && (
            <div style={{ fontSize: 12, color: "var(--ink-4)" }}>No recent changes detected</div>
          )}
          {alerts.map((a, i) => (
            <motion.div
              key={a.label}
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.1 + i * 0.06, duration: 0.3 }}
              style={{ borderLeft: `2px solid ${a.color}`, paddingLeft: 12, marginBottom: 12 }}
            >
              <div className="mono" style={{ fontSize: 12, color: "var(--ink)", lineHeight: 1.3 }}>
                {a.label}
              </div>
              <div style={{ fontSize: 11, color: "var(--ink-4)", marginTop: 1 }}>{a.detail}</div>
            </motion.div>
          ))}
        </div>

        {/* Signals */}
        <div style={{ marginTop: 24 }}>
          <span className="eyebrow" style={{ display: "block", marginBottom: 8 }}>
            SIGNALS
          </span>
          <div className="signal-grid">
            {data?.signals?.slice(0, 8).map(s => {
              const isBull = s.status === "green";
              const isBear = s.status === "red";
              return (
                <div
                  key={s.name}
                  className={`signal-chip ${isBull ? "bullish" : isBear ? "bearish" : "neutral"}`}
                >
                  {isBull ? (
                    <TrendingUp size={12} />
                  ) : isBear ? (
                    <TrendingDown size={12} />
                  ) : (
                    <Equal size={12} />
                  )}
                  <span>{s.name}</span>
                  <span className="mono" style={{ marginLeft: "auto" }}>
                    {typeof s.value === "number" ? fmtNum(s.value) : s.value}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* ─── MAIN CHART AREA ─── */}
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        {/* Chart header */}
        <div
          className="glass-panel"
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: "8px 14px",
          }}
        >
          <div style={{ display: "flex", gap: 3 }}>
            {["15M", "1H", "4H", "1D"].map(tf => (
              <button
                key={tf}
                onClick={() => setTimeframe(tf)}
                style={{
                  padding: "4px 10px",
                  fontSize: 11,
                  fontWeight: 600,
                  letterSpacing: "0.03em",
                  borderRadius: 4,
                  border: "1px solid transparent",
                  background: timeframe === tf ? "var(--panel-2)" : "transparent",
                  color: timeframe === tf ? "var(--ink)" : "var(--ink-4)",
                  cursor: "pointer",
                  transition: "all 0.15s",
                  fontFamily: "var(--mono)",
                }}
              >
                {tf}
              </button>
            ))}
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
            <label
              style={{
                display: "flex",
                alignItems: "center",
                gap: 4,
                fontSize: 11,
                color: "var(--ink-3)",
                cursor: "pointer",
              }}
            >
              <input
                type="checkbox"
                checked={showEma}
                onChange={() => setShowEma(v => !v)}
                style={{ accentColor: "var(--up)" }}
              />
              EMA
            </label>
            <label
              style={{
                display: "flex",
                alignItems: "center",
                gap: 4,
                fontSize: 11,
                color: "var(--ink-3)",
                cursor: "pointer",
              }}
            >
              <input
                type="checkbox"
                checked={showBB}
                onChange={() => setShowBB(v => !v)}
                style={{ accentColor: "var(--up)" }}
              />
              BB
            </label>
            <div style={{ width: 1, height: 20, background: "var(--line)" }} />
            <span
              className="mono"
              style={{
                fontSize: 18,
                fontWeight: 500,
                color: priceUp ? "var(--up)" : "var(--down)",
              }}
            >
              {fmtNum(currentPrice)}
            </span>
            <span
              className="mono"
              style={{
                fontSize: 11,
                color: priceUp ? "var(--up)" : "var(--down)",
              }}
            >
              {priceUp ? "+" : ""}
              {fmtNum(priceChange)} ({priceUp ? "+" : ""}
              {fmtPct(priceChangePct)})
            </span>
          </div>
        </div>

        {/* Main chart */}
        <div
          ref={chartRef}
          className="glass-panel chart-grid-bg"
          onMouseMove={handleMouseMove}
          onMouseLeave={handleMouseLeave}
          style={{ position: "relative", overflow: "hidden", cursor: "crosshair" }}
        >
          <svg
            width="100%"
            height={H}
            viewBox={`0 0 ${W} ${H}`}
            style={{ display: "block", position: "relative", zIndex: 1 }}
          >
            {/* Grid lines */}
            {yTicksArr.map((v, i) => (
              <line
                key={`h${i}`}
                x1={padL}
                y1={scaleY(v)}
                x2={W - padR}
                y2={scaleY(v)}
                stroke="var(--line-soft)"
                strokeWidth={1}
              />
            ))}
            {[0, 0.25, 0.5, 0.75].map(p => (
              <line
                key={`v${p}`}
                x1={padL + chartW * p}
                y1={padT}
                x2={padL + chartW * p}
                y2={H - padB}
                stroke="var(--line-soft)"
                strokeWidth={1}
              />
            ))}

            {/* Y-axis labels */}
            {yTicksArr.map((v, i) => (
              <text
                key={i}
                x={padL - 6}
                y={scaleY(v) + 3}
                textAnchor="end"
                fill="var(--ink-4)"
                fontSize={9}
                fontFamily="var(--mono)"
              >
                {fmtNum(v)}
              </text>
            ))}

            {/* Bollinger bands fill */}
            {showBB && bbAreaPath && (
              <path d={bbAreaPath} fill="rgba(142,145,146,0.05)" stroke="none" />
            )}

            {/* Bollinger bands lines */}
            {showBB && bbUpperPath && (
              <path
                d={bbUpperPath}
                fill="none"
                stroke="var(--line-strong)"
                strokeWidth={0.75}
                strokeDasharray="4 3"
                opacity={0.6}
              />
            )}
            {showBB && bbLowerPath && (
              <path
                d={bbLowerPath}
                fill="none"
                stroke="var(--line-strong)"
                strokeWidth={0.75}
                strokeDasharray="4 3"
                opacity={0.6}
              />
            )}

            {/* Candlesticks */}
            {chartData.map((d, i) => {
              if (chartData.length > 60 && i % 3 !== 0) return null;
              const x = scaleX(i);
              const w = Math.max(1, Math.min(4, chartW / chartData.length * 0.6));
              const openY = scaleY(d.Open);
              const closeY = scaleY(d.Close);
              const highY = scaleY(d.High);
              const lowY = scaleY(d.Low);
              const isUp = d.Close >= d.Open;
              return (
                <g key={i}>
                  <line
                    x1={x}
                    y1={highY}
                    x2={x}
                    y2={lowY}
                    stroke={isUp ? "var(--up)" : "var(--down)"}
                    strokeWidth={0.5}
                    opacity={0.4}
                  />
                  <rect
                    x={x - w / 2}
                    y={Math.min(openY, closeY)}
                    width={w}
                    height={Math.max(Math.abs(closeY - openY), 1)}
                    fill={isUp ? "var(--up)" : "var(--down)"}
                    rx={0.5}
                    opacity={0.8}
                  />
                </g>
              );
            })}

            {/* EMA lines */}
            {showEma && ema20Path && (
              <path
                d={ema20Path}
                fill="none"
                stroke="#5b9bf0"
                strokeWidth={1.5}
                opacity={0.8}
              />
            )}
            {showEma && ema50Path && (
              <path
                d={ema50Path}
                fill="none"
                stroke="#b07cd6"
                strokeWidth={1.5}
                opacity={0.8}
              />
            )}

            {/* Close price line */}
            {closePath && (
              <path
                d={closePath}
                fill="none"
                stroke="var(--ink)"
                strokeWidth={1.25}
              />
            )}

            {/* Tooltip vertical line + box */}
            {tooltipDatum && (
              <g>
                <line
                  x1={tooltipX}
                  y1={padT}
                  x2={tooltipX}
                  y2={H - padB}
                  stroke="var(--ink-3)"
                  strokeWidth={1}
                  strokeDasharray="3 2"
                  opacity={0.7}
                />
                <g transform={`translate(${tooltipFlip ? tooltipX - 150 : tooltipX + 8}, ${padT + 4})`}>
                  <rect width={142} height={62} rx={4} fill="var(--panel)" stroke="var(--line-strong)" strokeWidth={1} />
                  <text x={8} y={18} fill="var(--ink-4)" fontSize={9} fontFamily="var(--mono)">
                    {tooltipDatum.Date}
                  </text>
                  <text x={8} y={33} fill="var(--ink)" fontSize={11} fontFamily="var(--mono)" fontWeight={600}>
                    O: {fmtNum(tooltipDatum.Open)}
                  </text>
                  <text x={8} y={46} fill="var(--ink)" fontSize={11} fontFamily="var(--mono)" fontWeight={600}>
                    H: {fmtNum(tooltipDatum.High)} L: {fmtNum(tooltipDatum.Low)}
                  </text>
                  <text x={8} y={59} fill="var(--ink)" fontSize={11} fontFamily="var(--mono)" fontWeight={600}>
                    C: {fmtNum(tooltipDatum.Close)}
                  </text>
                </g>
              </g>
            )}
          </svg>

          {/* Spotlight */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              pointerEvents: "none",
              zIndex: 2,
              background: `radial-gradient(180px 180px at ${mousePos.x}px ${mousePos.y}px, rgba(255,255,255,0.04), transparent)`,
              transition: "background 0.06s ease",
            }}
          />
        </div>

        {/* ─── RSI + MACD ─── */}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
          {/* RSI panel */}
          <div className="glass-panel" style={{ padding: "10px 14px" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
              <span className="eyebrow">RSI (14)</span>
              <span
                className="mono"
                style={{
                  fontSize: 16,
                  fontWeight: 500,
                  color:
                    rsiSignal
                      ? rsiSignal.value > 70
                        ? "var(--down)"
                        : rsiSignal.value < 30
                          ? "var(--up)"
                          : "var(--ink)"
                      : "var(--ink)",
                }}
              >
                {rsiSignal ? fmtNum(rsiSignal.value) : rsiValues.length > 0 ? fmtNum(rsiValues[rsiValues.length - 1]) : "—"}
              </span>
            </div>
            <svg width="100%" height={80} viewBox="0 0 900 80" style={{ display: "block" }}>
              <rect x={0} y={0} width={900} height={16} fill="rgba(255,180,171,0.06)" rx={2} />
              <rect x={0} y={64} width={900} height={16} fill="rgba(71,226,102,0.06)" rx={2} />
              <line x1={0} y1={16} x2={900} y2={16} stroke="var(--down)" strokeWidth={0.5} strokeDasharray="3 2" opacity={0.35} />
              <line x1={0} y1={64} x2={900} y2={64} stroke="var(--up)" strokeWidth={0.5} strokeDasharray="3 2" opacity={0.35} />
              <line x1={0} y1={40} x2={900} y2={40} stroke="var(--line-strong)" strokeWidth={0.5} strokeDasharray="2 2" />
              <text x={4} y={14} fill="var(--ink-4)" fontSize={8} fontFamily="var(--mono)">70</text>
              <text x={4} y={38} fill="var(--ink-4)" fontSize={8} fontFamily="var(--mono)">50</text>
              <text x={4} y={78} fill="var(--ink-4)" fontSize={8} fontFamily="var(--mono)">30</text>
              {rsiValues.length > 1 && (() => {
                const pL = 30;
                const pR = 10;
                const rW = 900 - pL - pR;
                const path = rsiValues
                  .map((v, i) => {
                    const x = pL + (i / (rsiValues.length - 1)) * rW;
                    const y = 80 - (v / 100) * 80;
                    return `${i === 0 ? "M" : "L"}${x},${y}`;
                  })
                  .join(" ");
                return <path d={path} fill="none" stroke="var(--ink-2)" strokeWidth={1.5} opacity={0.85} />;
              })()}
            </svg>
          </div>

          {/* MACD panel */}
          <div className="glass-panel" style={{ padding: "10px 14px" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
              <span className="eyebrow">MACD (12,26,9)</span>
              <span className="mono" style={{ fontSize: 16, fontWeight: 500, color: "var(--ink)" }}>
                {macdSignalData
                  ? fmtNum(macdSignalData.value, 2)
                  : macdLine.length > 0
                    ? fmtNum(macdLine[macdLine.length - 1], 2)
                    : "—"}
              </span>
            </div>
            <svg width="100%" height={80} viewBox="0 0 900 80" style={{ display: "block" }}>
              {(() => {
                if (macdHist.length < 2) return null;
                const mL = 30;
                const mR = 10;
                const mW = 900 - mL - mR;
                const mid = 40;
                const maxAbs = Math.max(...macdHist.map(v => Math.abs(v)), 0.01);
                return (
                  <g>
                    <line x1={mL} y1={mid} x2={900 - mR} y2={mid} stroke="var(--line-strong)" strokeWidth={0.5} />
                    {macdHist.map((v, i) => {
                      if (macdHist.length > 60 && i % 3 !== 0) return null;
                      const x = mL + (i / (macdHist.length - 1)) * mW;
                      const barW = Math.max(1, (mW / macdHist.length) * 0.5);
                      const h = (v / maxAbs) * 36;
                      return (
                        <rect
                          key={i}
                          x={x - barW / 2}
                          y={h >= 0 ? mid - h : mid}
                          width={barW}
                          height={Math.max(Math.abs(h), 0.5)}
                          fill={h >= 0 ? "var(--up)" : "var(--down)"}
                          opacity={0.65}
                          rx={0.5}
                        />
                      );
                    })}
                    {(() => {
                      const path = macdLine
                        .map((v, i) => {
                          const x = mL + (i / (macdLine.length - 1)) * mW;
                          const y = mid - (v / maxAbs) * 36;
                          return `${i === 0 ? "M" : "L"}${x},${y}`;
                        })
                        .join(" ");
                      return <path d={path} fill="none" stroke="var(--ink)" strokeWidth={1.2} />;
                    })()}
                    {(() => {
                      if (macdSignal.length < 2) return null;
                      const path = macdSignal
                        .map((v, i) => {
                          const x = mL + (i / (macdSignal.length - 1)) * mW;
                          const y = mid - (v / maxAbs) * 36;
                          return `${i === 0 ? "M" : "L"}${x},${y}`;
                        })
                        .join(" ");
                      return <path d={path} fill="none" stroke="#ffb4ab" strokeWidth={1.2} strokeDasharray="3 2" />;
                    })()}
                  </g>
                );
              })()}
            </svg>
          </div>
        </div>

        {/* Legend */}
        <div style={{ display: "flex", gap: 16, padding: "6px 0" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 10, color: "var(--ink-4)" }}>
            <span style={{ width: 14, height: 2, background: "var(--ink)", display: "inline-block" }} />
            Close
          </div>
          {showEma && (
            <>
              <div style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 10, color: "var(--ink-4)" }}>
                <span style={{ width: 14, height: 2, background: "#5b9bf0", display: "inline-block" }} />
                EMA 20
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 10, color: "var(--ink-4)" }}>
                <span style={{ width: 14, height: 2, background: "#b07cd6", display: "inline-block" }} />
                EMA 50
              </div>
            </>
          )}
          {showBB && (
            <div style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 10, color: "var(--ink-4)" }}>
              <span style={{ width: 14, height: 0, borderTop: "1px dashed var(--line-strong)", display: "inline-block", verticalAlign: "middle" }} />
              <span style={{ marginLeft: 2 }}>Bollinger Bands</span>
            </div>
          )}
          <div style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 10, color: "var(--ink-4)" }}>
            <span style={{ width: 7, height: 7, background: "var(--up)", display: "inline-block", borderRadius: 1 }} />
            <span style={{ width: 7, height: 7, background: "var(--down)", display: "inline-block", borderRadius: 1, marginLeft: 2 }} />
            Candles
          </div>
        </div>
      </div>
    </motion.div>
  );
}
