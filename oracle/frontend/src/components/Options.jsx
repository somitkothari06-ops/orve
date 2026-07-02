import { useEffect, useState, useCallback } from "react";
import { motion, AnimatePresence } from "./motion";
import { Activity, RefreshCw, TrendingUp, TrendingDown, AlertCircle, ChevronDown } from "lucide-react";
import { getOptionsChain } from "../api";

// ── helpers ──────────────────────────────────────────────────────────────────
function fmt(n, decimals = 2) {
  if (n == null || n === 0) return "—";
  return n.toLocaleString("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
}
function fmtOI(n) {
  if (!n) return "—";
  if (n >= 1e5) return `${(n / 1e5).toFixed(1)}L`;
  if (n >= 1e3) return `${(n / 1e3).toFixed(1)}K`;
  return String(n);
}
function pctColor(v) {
  if (v > 0) return "var(--up)";
  if (v < 0) return "var(--down)";
  return "var(--ink-3)";
}

// ── OI bar (horizontal bar scaled to max OI in the chain) ────────────────────
function OIBar({ oi, maxOI, side }) {
  const pct = maxOI > 0 ? Math.min((oi / maxOI) * 100, 100) : 0;
  const isLeft = side === "ce"; // CE bars grow left-to-right from the right edge
  return (
    <div style={{ position: "relative", height: 4, background: "var(--panel-2)", borderRadius: 999, overflow: "hidden", width: "100%", marginTop: 2 }}>
      <div style={{
        position: "absolute",
        top: 0, bottom: 0,
        [isLeft ? "right" : "left"]: 0,
        width: `${pct}%`,
        background: isLeft ? "rgba(99,179,237,0.5)" : "rgba(252,129,129,0.5)",
        borderRadius: 999,
        transition: "width 0.4s ease",
      }} />
    </div>
  );
}

// ── PCR gauge ────────────────────────────────────────────────────────────────
function PCRGauge({ pcr }) {
  // PCR < 0.7 = bullish, 0.7–1.0 = neutral, > 1.0 = bearish
  const label = pcr < 0.7 ? "Bullish" : pcr > 1.0 ? "Bearish" : "Neutral";
  const color = pcr < 0.7 ? "var(--up)" : pcr > 1.0 ? "var(--down)" : "var(--ink-3)";
  // Map 0–2 PCR onto 0–100% with 1.0 at center (50%)
  const pct = Math.min(Math.max((pcr / 2) * 100, 0), 100);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11 }}>
        <span style={{ color: "var(--ink-4)" }}>Put-Call Ratio</span>
        <span style={{ fontFamily: "monospace", fontWeight: 700, color }}>{pcr.toFixed(2)} · {label}</span>
      </div>
      <div style={{ position: "relative", height: 6, background: "var(--panel-2)", borderRadius: 999 }}>
        {/* gradient track */}
        <div style={{ position: "absolute", inset: 0, borderRadius: 999, background: "linear-gradient(to right, rgba(154,230,180,0.4), var(--panel-2), rgba(252,129,129,0.4))" }} />
        {/* thumb */}
        <div style={{ position: "absolute", top: -3, left: `${pct}%`, transform: "translateX(-50%)", width: 12, height: 12, borderRadius: "50%", background: color, border: "2px solid var(--bg)" }} />
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 9, color: "var(--ink-4)" }}>
        <span>0 — Bullish</span><span>1.0 — Neutral</span><span>2+ — Bearish</span>
      </div>
    </div>
  );
}

// ── Summary stats row ────────────────────────────────────────────────────────
function StatPill({ label, value, color }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 2, padding: "10px 14px", background: "var(--bg-elev)", border: "1px solid var(--line)", borderRadius: "var(--radius)" }}>
      <span style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em" }}>{label}</span>
      <span style={{ fontSize: 15, fontWeight: 700, fontFamily: "monospace", color: color || "var(--ink)" }}>{value}</span>
    </div>
  );
}

// ── Main component ───────────────────────────────────────────────────────────
export default function Options({ data }) {
  const ticker = data?.ticker;
  const [chain, setChain] = useState(null);
  const [loading, setLoading] = useState(true);
  const [expiry, setExpiry] = useState(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async (exp = null) => {
    if (!ticker) return;
    setLoading(true);
    try {
      const result = await getOptionsChain(ticker, exp);
      setChain(result);
      if (!exp && result?.expiry) setExpiry(result.expiry);
    } catch {
      setChain({ fetch_failed: true, rows: [] });
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [ticker]);

  useEffect(() => { load(); }, [load]);

  function handleExpiry(e) {
    const val = e.target.value;
    setExpiry(val);
    load(val);
  }

  function handleRefresh() {
    setRefreshing(true);
    load(expiry);
  }

  if (loading) return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      {[1, 2, 3].map(i => (
        <div key={i} style={{ height: 40, background: "var(--panel-2)", borderRadius: 8, animation: "pulse 1.5s ease-in-out infinite" }} />
      ))}
    </div>
  );

  if (!chain || chain.fetch_failed) return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", minHeight: 280, gap: 10, color: "var(--ink-4)" }}>
      <AlertCircle size={28} />
      <div style={{ textAlign: "center" }}>
        <div style={{ fontSize: 14, fontWeight: 500, color: "var(--ink-2)", marginBottom: 4 }}>Options data unavailable</div>
        <div style={{ fontSize: 12 }}>{chain?.error || "This stock may not be in the NSE F&O segment"}</div>
      </div>
    </div>
  );

  const { underlying_price, expiry_dates, pcr, max_pain, total_ce_oi, total_pe_oi, rows } = chain;

  // ATM = strike closest to spot
  const atmStrike = rows.reduce((best, r) =>
    Math.abs(r.strike - underlying_price) < Math.abs(best - underlying_price) ? r.strike : best,
    rows[0]?.strike ?? 0
  );

  // Max OI for scaling bars
  const maxCEOI = Math.max(...rows.map(r => r.ce?.oi ?? 0), 1);
  const maxPEOI = Math.max(...rows.map(r => r.pe?.oi ?? 0), 1);

  // Show ±10 strikes around ATM by default (can scroll to see rest)
  const atmIdx = rows.findIndex(r => r.strike === atmStrike);
  const visibleRows = rows.slice(Math.max(0, atmIdx - 10), atmIdx + 11);

  const colHdr = (label, sub, align = "right") => (
    <th style={{ padding: "8px 10px", textAlign: align, whiteSpace: "nowrap" }}>
      <div style={{ fontSize: 9, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", fontWeight: 600 }}>{label}</div>
      {sub && <div style={{ fontSize: 8, color: "var(--ink-4)", opacity: 0.55, fontWeight: 400, textTransform: "none", letterSpacing: 0, marginTop: 1 }}>{sub}</div>}
    </th>
  );

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.3 }}
      style={{ display: "flex", flexDirection: "column", gap: 16 }}>

      {/* ── Toolbar ── */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Activity size={15} style={{ color: "var(--ink-3)" }} />
          <span style={{ fontSize: 13, fontWeight: 600, color: "var(--ink)" }}>Options Chain · {chain.symbol}</span>
          <span style={{ fontSize: 11, color: "var(--ink-4)", fontFamily: "monospace" }}>Spot ₹{underlying_price?.toFixed(2)}</span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          {/* Expiry selector */}
          <div style={{ position: "relative" }}>
            <select
              value={expiry || ""}
              onChange={handleExpiry}
              style={{
                appearance: "none", background: "var(--panel-2)", border: "1px solid var(--line)",
                borderRadius: "var(--radius)", color: "var(--ink)", padding: "6px 28px 6px 10px",
                fontSize: 12, fontFamily: "monospace", cursor: "pointer", outline: "none",
              }}
            >
              {expiry_dates.map(d => <option key={d} value={d}>{d}</option>)}
            </select>
            <ChevronDown size={12} style={{ position: "absolute", right: 8, top: "50%", transform: "translateY(-50%)", color: "var(--ink-4)", pointerEvents: "none" }} />
          </div>
          <motion.button
            whileTap={{ scale: 0.9 }}
            onClick={handleRefresh}
            disabled={refreshing}
            style={{ background: "none", border: "1px solid var(--line)", borderRadius: "var(--radius)", cursor: "pointer", color: "var(--ink-4)", padding: "6px 10px", display: "flex", alignItems: "center", gap: 5, fontSize: 12 }}
          >
            <RefreshCw size={12} style={{ animation: refreshing ? "spin 1s linear infinite" : "none" }} />
            Refresh
          </motion.button>
        </div>
      </div>

      {/* ── Summary stats ── */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(130px, 1fr))", gap: 8 }}>
        <StatPill label="Max Pain" value={`₹${max_pain?.toLocaleString("en-IN")}`} color="var(--ink)" />
        <StatPill label="Total CE OI" value={fmtOI(total_ce_oi)} color="rgba(99,179,237,0.9)" />
        <StatPill label="Total PE OI" value={fmtOI(total_pe_oi)} color="rgba(252,129,129,0.9)" />
        <StatPill label="PCR" value={pcr?.toFixed(2)}
          color={pcr < 0.7 ? "var(--up)" : pcr > 1.0 ? "var(--down)" : "var(--ink-3)"} />
      </div>

      {/* ── PCR gauge ── */}
      <div className="glass-panel" style={{ padding: 14 }}>
        <PCRGauge pcr={pcr} />
      </div>

      {/* ── Max pain callout ── */}
      <div style={{ padding: "10px 14px", background: "rgba(246,173,85,0.08)", border: "1px solid rgba(246,173,85,0.25)", borderRadius: "var(--radius)", fontSize: 12, color: "var(--ink-2)", display: "flex", gap: 8, alignItems: "flex-start" }}>
        <span style={{ color: "#f6ad55", fontWeight: 700, fontSize: 11 }}>MAX PAIN</span>
        <span>
          Strikes expire worthless at <strong style={{ color: "var(--ink)", fontFamily: "monospace" }}>₹{max_pain?.toLocaleString("en-IN")}</strong>.
          Spot is currently at <strong style={{ color: underlying_price > max_pain ? "var(--up)" : "var(--down)", fontFamily: "monospace" }}>₹{underlying_price?.toFixed(0)}</strong> —
          {" "}{Math.abs(underlying_price - max_pain).toFixed(0)} points {underlying_price > max_pain ? "above" : "below"} max pain.
        </span>
      </div>

      {/* ── Options chain table ── */}
      <div className="glass-panel" style={{ padding: 0, overflow: "hidden" }}>
        <div style={{ overflowX: "auto" }}>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 11 }}>
            <thead>
              <tr style={{ borderBottom: "2px solid var(--line)", background: "var(--bg-elev)" }}>
                {/* CE side headers (left) */}
                {colHdr("Chg%", "Day change")}
                {colHdr("IV", "Impl. volatility")}
                {colHdr("Volume", "Contracts traded")}
                {colHdr("OI", "Open interest")}
                {colHdr("LTP", "Last price")}
                {/* Strike */}
                <th style={{ padding: "8px 14px", textAlign: "center", background: "var(--panel-2)", minWidth: 80 }}>
                  <div style={{ fontSize: 9, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", fontWeight: 600 }}>Strike</div>
                  <div style={{ fontSize: 8, color: "var(--ink-4)", opacity: 0.55, marginTop: 1 }}>Price (₹)</div>
                </th>
                {/* PE side headers (right) */}
                {colHdr("LTP", "Last price", "left")}
                {colHdr("OI", "Open interest")}
                {colHdr("Volume", "Contracts traded")}
                {colHdr("IV", "Impl. volatility")}
                {colHdr("Chg%", "Day change")}
              </tr>
              <tr style={{ borderBottom: "1px solid var(--line)" }}>
                <td colSpan={5} style={{ padding: "4px 10px", fontSize: 9, color: "rgba(99,179,237,0.7)", textAlign: "center", fontWeight: 700, letterSpacing: "0.08em" }}>CALLS (CE)</td>
                <td style={{ background: "var(--panel-2)" }} />
                <td colSpan={5} style={{ padding: "4px 10px", fontSize: 9, color: "rgba(252,129,129,0.7)", textAlign: "center", fontWeight: 700, letterSpacing: "0.08em" }}>PUTS (PE)</td>
              </tr>
            </thead>
            <tbody>
              <AnimatePresence>
                {visibleRows.map((row) => {
                  const isATM = row.strike === atmStrike;
                  const isMaxPain = row.strike === max_pain;
                  const rowBg = isATM
                    ? "rgba(246,173,85,0.07)"
                    : isMaxPain
                    ? "rgba(154,230,180,0.05)"
                    : "transparent";

                  const tdStyle = (align = "right") => ({
                    padding: "7px 10px", textAlign: align, color: "var(--ink-2)", fontFamily: "monospace",
                  });

                  return (
                    <motion.tr
                      key={row.strike}
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      style={{ borderBottom: "1px solid var(--line)", background: rowBg }}
                    >
                      {/* CE side */}
                      <td style={tdStyle()}>
                        {row.ce ? <span style={{ color: pctColor(row.ce.pchange), fontSize: 10 }}>{row.ce.pchange > 0 ? "+" : ""}{fmt(row.ce.pchange, 1)}%</span> : <span style={{ color: "var(--ink-4)" }}>—</span>}
                      </td>
                      <td style={tdStyle()}>
                        <span style={{ color: "var(--ink-3)", fontSize: 10 }}>{row.ce?.iv ? `${row.ce.iv.toFixed(1)}%` : "—"}</span>
                      </td>
                      <td style={tdStyle()}>
                        <span style={{ fontSize: 10 }}>{row.ce ? fmtOI(row.ce.volume) : "—"}</span>
                      </td>
                      <td style={{ padding: "7px 10px", textAlign: "right" }}>
                        {row.ce ? (
                          <div>
                            <span style={{ fontFamily: "monospace", fontSize: 11, color: "rgba(99,179,237,0.9)" }}>{fmtOI(row.ce.oi)}</span>
                            <OIBar oi={row.ce.oi} maxOI={maxCEOI} side="ce" />
                          </div>
                        ) : <span style={{ color: "var(--ink-4)" }}>—</span>}
                      </td>
                      <td style={{ padding: "7px 10px", textAlign: "right" }}>
                        <span style={{ fontFamily: "monospace", fontWeight: 600, color: "var(--ink)", fontSize: 12 }}>
                          {row.ce ? `₹${fmt(row.ce.ltp)}` : "—"}
                        </span>
                      </td>

                      {/* Strike column */}
                      <td style={{
                        padding: "7px 14px", textAlign: "center", fontFamily: "monospace", fontWeight: 700,
                        fontSize: isATM ? 13 : 11,
                        color: isATM ? "#f6ad55" : isMaxPain ? "var(--up)" : "var(--ink)",
                        background: "var(--panel-2)",
                        position: "relative",
                      }}>
                        {row.strike.toLocaleString("en-IN")}
                        {isATM && <span style={{ display: "block", fontSize: 8, color: "#f6ad55", fontWeight: 400, letterSpacing: "0.05em" }}>ATM</span>}
                        {isMaxPain && !isATM && <span style={{ display: "block", fontSize: 8, color: "var(--up)", fontWeight: 400, letterSpacing: "0.05em" }}>MAX PAIN</span>}
                      </td>

                      {/* PE side */}
                      <td style={{ padding: "7px 10px", textAlign: "left" }}>
                        <span style={{ fontFamily: "monospace", fontWeight: 600, color: "var(--ink)", fontSize: 12 }}>
                          {row.pe ? `₹${fmt(row.pe.ltp)}` : "—"}
                        </span>
                      </td>
                      <td style={{ padding: "7px 10px", textAlign: "right" }}>
                        {row.pe ? (
                          <div>
                            <span style={{ fontFamily: "monospace", fontSize: 11, color: "rgba(252,129,129,0.9)" }}>{fmtOI(row.pe.oi)}</span>
                            <OIBar oi={row.pe.oi} maxOI={maxPEOI} side="pe" />
                          </div>
                        ) : <span style={{ color: "var(--ink-4)" }}>—</span>}
                      </td>
                      <td style={tdStyle()}>
                        <span style={{ fontSize: 10 }}>{row.pe ? fmtOI(row.pe.volume) : "—"}</span>
                      </td>
                      <td style={tdStyle()}>
                        <span style={{ color: "var(--ink-3)", fontSize: 10 }}>{row.pe?.iv ? `${row.pe.iv.toFixed(1)}%` : "—"}</span>
                      </td>
                      <td style={tdStyle()}>
                        {row.pe ? <span style={{ color: pctColor(row.pe.pchange), fontSize: 10 }}>{row.pe.pchange > 0 ? "+" : ""}{fmt(row.pe.pchange, 1)}%</span> : <span style={{ color: "var(--ink-4)" }}>—</span>}
                      </td>
                    </motion.tr>
                  );
                })}
              </AnimatePresence>
            </tbody>
          </table>
        </div>
        {rows.length > visibleRows.length && (
          <div style={{ padding: "10px 16px", fontSize: 11, color: "var(--ink-4)", borderTop: "1px solid var(--line)", textAlign: "center" }}>
            Showing 21 strikes around ATM · {rows.length} total strikes available
          </div>
        )}
      </div>

      <div style={{ fontSize: 10, color: "var(--ink-4)", lineHeight: 1.6 }}>
        Live data via NSE · Refreshes every 3 min
        {" · "}<strong style={{ color: "var(--ink-3)" }}>OI (Open Interest)</strong> = number of active unsettled contracts
        {" · "}<strong style={{ color: "var(--ink-3)" }}>IV (Implied Volatility)</strong> = market's expectation of future price swings
        {" · "}<strong style={{ color: "var(--ink-3)" }}>PCR</strong> = Put-Call Ratio — above 1.0 means more puts than calls (bearish sentiment)
        {" · "}<strong style={{ color: "var(--ink-3)" }}>Max Pain</strong> = strike where most option buyers lose money at expiry
      </div>
    </motion.div>
  );
}
