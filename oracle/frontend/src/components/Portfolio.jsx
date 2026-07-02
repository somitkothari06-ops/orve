import { useEffect, useState, useCallback } from "react";
import { Plus, Trash2, RefreshCw, TrendingUp, TrendingDown, IndianRupee, BarChart2 } from "lucide-react";
import { motion, AnimatePresence } from "./motion";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api";
const LS_KEY = "orve_portfolio";

// ── localStorage helpers ────────────────────────────────────────────────────
export function getPortfolio() {
  try { return JSON.parse(localStorage.getItem(LS_KEY) || "[]"); } catch { return []; }
}
function savePortfolio(holdings) {
  localStorage.setItem(LS_KEY, JSON.stringify(holdings));
}

function fmtINR(n) {
  if (n == null) return "—";
  const abs = Math.abs(n);
  if (abs >= 1e7) return `₹${(n / 1e7).toFixed(2)} Cr`;
  if (abs >= 1e5) return `₹${(n / 1e5).toFixed(2)} L`;
  return `₹${n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

// Simple SVG donut for allocation
function AllocationDonut({ slices }) {
  const total = slices.reduce((s, sl) => s + sl.value, 0);
  if (total === 0) return null;
  const R = 44; const cx = 52; const cy = 52; const strokeW = 16;
  let cumAngle = -90;
  const COLORS = ["#63b3ed","#9ae6b4","#f6ad55","#b794f6","#fc8181","#76e4f7","#fbd38d","#9f7aea"];

  const arcs = slices.map((sl, i) => {
    const pct = sl.value / total;
    const angle = pct * 360;
    const startRad = (cumAngle * Math.PI) / 180;
    const endRad = ((cumAngle + angle) * Math.PI) / 180;
    const x1 = cx + R * Math.cos(startRad); const y1 = cy + R * Math.sin(startRad);
    const x2 = cx + R * Math.cos(endRad);   const y2 = cy + R * Math.sin(endRad);
    const largeArc = angle > 180 ? 1 : 0;
    const path = `M ${x1} ${y1} A ${R} ${R} 0 ${largeArc} 1 ${x2} ${y2}`;
    cumAngle += angle;
    return { ...sl, path, color: COLORS[i % COLORS.length], pct: (pct * 100).toFixed(1) };
  });

  return (
    <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
      <svg viewBox="0 0 104 104" style={{ width: 104, height: 104, flexShrink: 0 }}>
        {arcs.map(a => (
          <path key={a.ticker} d={a.path} fill="none" stroke={a.color} strokeWidth={strokeW} strokeLinecap="butt" />
        ))}
      </svg>
      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
        {arcs.map(a => (
          <div key={a.ticker} style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <div style={{ width: 8, height: 8, borderRadius: 2, background: a.color, flexShrink: 0 }} />
            <span style={{ fontSize: 11, color: "var(--ink-3)" }}>{a.name || a.ticker}</span>
            <span className="mono" style={{ fontSize: 11, color: "var(--ink-4)", marginLeft: "auto" }}>{a.pct}%</span>
          </div>
        ))}
      </div>
    </div>
  );
}

// ── Add holding form ────────────────────────────────────────────────────────
function AddHoldingForm({ onAdd }) {
  const [form, setForm] = useState({ ticker: "", qty: "", buyPrice: "", buyDate: "" });
  const [error, setError] = useState("");

  function submit(e) {
    e.preventDefault();
    const ticker = form.ticker.trim().toUpperCase();
    const qty = parseFloat(form.qty);
    const buyPrice = parseFloat(form.buyPrice);
    if (!ticker) return setError("Enter a ticker symbol");
    if (!qty || qty <= 0) return setError("Quantity must be > 0");
    if (!buyPrice || buyPrice <= 0) return setError("Buy price must be > 0");
    const t = ticker.includes(".") ? ticker : `${ticker}.NS`;
    onAdd({ ticker: t, qty, buyPrice, buyDate: form.buyDate || null });
    setForm({ ticker: "", qty: "", buyPrice: "", buyDate: "" });
    setError("");
  }

  const inputStyle = {
    background: "var(--panel-2)", border: "1px solid var(--line)", borderRadius: "var(--radius)",
    color: "var(--ink)", padding: "8px 10px", fontSize: 12, fontFamily: "monospace",
    outline: "none", width: "100%",
  };

  return (
    <form onSubmit={submit} className="glass-panel" style={{ padding: 16 }}>
      <div className="eyebrow" style={{ marginBottom: 14 }}>Add Holding</div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr 1fr auto", gap: 10, alignItems: "end" }}>
        <div>
          <label style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", display: "block", marginBottom: 4 }}>Ticker</label>
          <input style={inputStyle} placeholder="INFY.NS" value={form.ticker} onChange={e => setForm(f => ({ ...f, ticker: e.target.value }))} />
        </div>
        <div>
          <label style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", display: "block", marginBottom: 4 }}>Shares</label>
          <input style={inputStyle} type="number" placeholder="100" min="0" step="any" value={form.qty} onChange={e => setForm(f => ({ ...f, qty: e.target.value }))} />
        </div>
        <div>
          <label style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", display: "block", marginBottom: 4 }}>Buy Price ₹</label>
          <input style={inputStyle} type="number" placeholder="1500.00" min="0" step="any" value={form.buyPrice} onChange={e => setForm(f => ({ ...f, buyPrice: e.target.value }))} />
        </div>
        <div>
          <label style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", display: "block", marginBottom: 4 }}>Buy Date</label>
          <input style={{ ...inputStyle, fontFamily: "inherit" }} type="date" value={form.buyDate} onChange={e => setForm(f => ({ ...f, buyDate: e.target.value }))} />
        </div>
        <button type="submit" style={{
          background: "var(--ink)", color: "var(--bg)", border: "none", borderRadius: "var(--radius)",
          padding: "8px 16px", fontSize: 12, fontWeight: 600, cursor: "pointer", whiteSpace: "nowrap",
          display: "flex", alignItems: "center", gap: 6,
        }}>
          <Plus size={13} /> Add
        </button>
      </div>
      {error && <div style={{ fontSize: 11, color: "var(--down)", marginTop: 8 }}>{error}</div>}
    </form>
  );
}

// ── Main Portfolio component ────────────────────────────────────────────────
export default function Portfolio({ onNavigate }) {
  const [holdings, setHoldings] = useState(getPortfolio);
  const [quotes, setQuotes] = useState({});
  const [loading, setLoading] = useState(false);

  const fetchQuotes = useCallback(async (list) => {
    if (list.length === 0) return;
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/quotes`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tickers: [...new Set(list.map(h => h.ticker))] }),
      });
      setQuotes(await res.json());
    } catch { }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { fetchQuotes(holdings); }, [holdings, fetchQuotes]);

  function addHolding(h) {
    const next = [...holdings, { ...h, id: Date.now() }];
    setHoldings(next); savePortfolio(next);
  }
  function removeHolding(id) {
    const next = holdings.filter(h => h.id !== id);
    setHoldings(next); savePortfolio(next);
  }

  // Compute P&L for each holding
  const rows = holdings.map(h => {
    const q = quotes[h.ticker];
    const currentPrice = q?.price ?? null;
    const invested = h.qty * h.buyPrice;
    const currentValue = currentPrice != null ? h.qty * currentPrice : null;
    const pnl = currentValue != null ? currentValue - invested : null;
    const pnlPct = pnl != null && invested > 0 ? (pnl / invested) * 100 : null;
    return { ...h, currentPrice, invested, currentValue, pnl, pnlPct, companyName: q?.company_name };
  });

  const totalInvested = rows.reduce((s, r) => s + r.invested, 0);
  const totalCurrentValue = rows.reduce((s, r) => s + (r.currentValue ?? r.invested), 0);
  const totalPnl = totalCurrentValue - totalInvested;
  const totalPnlPct = totalInvested > 0 ? (totalPnl / totalInvested) * 100 : 0;
  const totalUp = totalPnl >= 0;

  const allocationSlices = rows
    .filter(r => r.currentValue != null)
    .map(r => ({ ticker: r.ticker, name: r.companyName || r.ticker, value: r.currentValue }))
    .sort((a, b) => b.value - a.value);

  if (holdings.length === 0) return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", minHeight: 200, gap: 12 }}>
        <IndianRupee size={36} style={{ color: "var(--ink-4)" }} />
        <div style={{ textAlign: "center" }}>
          <div style={{ fontSize: 16, fontWeight: 500, color: "var(--ink-2)", marginBottom: 6 }}>No holdings yet</div>
          <div style={{ fontSize: 13, color: "var(--ink-4)" }}>Add your first position below to track your P&L</div>
        </div>
      </div>
      <AddHoldingForm onAdd={addHolding} />
    </div>
  );

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>

      {/* Summary strip */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(180px, 1fr))", gap: 10 }}>
        {[
          { label: "Invested", value: fmtINR(totalInvested) },
          { label: "Current Value", value: fmtINR(totalCurrentValue) },
          { label: "Total P&L", value: fmtINR(totalPnl), tone: totalUp ? "up" : "down" },
          { label: "Overall Return", value: `${totalUp ? "+" : ""}${totalPnlPct.toFixed(2)}%`, tone: totalUp ? "up" : "down" },
        ].map(card => (
          <motion.div key={card.label} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
            className="glass-panel" style={{ padding: "12px 16px" }}>
            <div style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 4 }}>{card.label}</div>
            <div className="mono" style={{ fontSize: 20, fontWeight: 600, color: card.tone === "up" ? "var(--up)" : card.tone === "down" ? "var(--down)" : "var(--ink)" }}>
              {card.value}
            </div>
          </motion.div>
        ))}
      </div>

      {/* Allocation donut */}
      {allocationSlices.length > 0 && (
        <div className="glass-panel" style={{ padding: 16 }}>
          <div className="eyebrow" style={{ marginBottom: 14 }}>Allocation</div>
          <AllocationDonut slices={allocationSlices} />
        </div>
      )}

      {/* Holdings table */}
      <div className="glass-panel" style={{ padding: 0, overflow: "hidden" }}>
        <div style={{ padding: "12px 16px", borderBottom: "1px solid var(--line)", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div className="eyebrow">Holdings</div>
          <motion.button whileTap={{ scale: 0.9 }} onClick={() => fetchQuotes(holdings)} disabled={loading}
            style={{ background: "none", border: "1px solid var(--line)", borderRadius: "var(--radius)", cursor: "pointer", color: "var(--ink-4)", padding: "5px 10px", display: "flex", alignItems: "center", gap: 5, fontSize: 11 }}>
            <RefreshCw size={11} style={{ animation: loading ? "spin 1s linear infinite" : "none" }} /> Refresh
          </motion.button>
        </div>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ borderBottom: "1px solid var(--line)" }}>
              {["Stock", "Shares", "Buy Price", "Current Price", "Invested", "Current Value", "P&L", "Return", ""].map(h => (
                <th key={h} style={{ padding: "8px 12px", textAlign: h === "Stock" ? "left" : "right", fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", fontWeight: 600, whiteSpace: "nowrap" }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            <AnimatePresence>
              {rows.map(r => {
                const up = (r.pnl ?? 0) >= 0;
                return (
                  <motion.tr key={r.id}
                    initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
                    style={{ borderBottom: "1px solid var(--line)", cursor: "pointer" }}
                    onClick={() => onNavigate(r.ticker)}
                  >
                    <td style={{ padding: "10px 12px" }}>
                      <div style={{ fontSize: 12, fontWeight: 500, color: "var(--ink)" }}>{r.companyName || r.ticker}</div>
                      <div style={{ fontSize: 10, color: "var(--ink-4)", fontFamily: "monospace" }}>{r.ticker}</div>
                    </td>
                    <td style={{ padding: "10px 12px", textAlign: "right" }}><span className="mono" style={{ fontSize: 12, color: "var(--ink-3)" }}>{r.qty.toLocaleString("en-IN")}</span></td>
                    <td style={{ padding: "10px 12px", textAlign: "right" }}><span className="mono" style={{ fontSize: 12, color: "var(--ink-3)" }}>₹{r.buyPrice.toLocaleString("en-IN", { minimumFractionDigits: 2 })}</span></td>
                    <td style={{ padding: "10px 12px", textAlign: "right" }}>
                      <span className="mono" style={{ fontSize: 12, color: "var(--ink)" }}>
                        {r.currentPrice != null ? `₹${r.currentPrice.toLocaleString("en-IN", { minimumFractionDigits: 2 })}` : "—"}
                      </span>
                    </td>
                    <td style={{ padding: "10px 12px", textAlign: "right" }}><span className="mono" style={{ fontSize: 12, color: "var(--ink-3)" }}>{fmtINR(r.invested)}</span></td>
                    <td style={{ padding: "10px 12px", textAlign: "right" }}><span className="mono" style={{ fontSize: 12, color: "var(--ink)" }}>{r.currentValue != null ? fmtINR(r.currentValue) : "—"}</span></td>
                    <td style={{ padding: "10px 12px", textAlign: "right" }}>
                      <span className="mono" style={{ fontSize: 12, fontWeight: 600, color: r.pnl != null ? (up ? "var(--up)" : "var(--down)") : "var(--ink-4)" }}>
                        {r.pnl != null ? `${up ? "+" : ""}${fmtINR(r.pnl)}` : "—"}
                      </span>
                    </td>
                    <td style={{ padding: "10px 12px", textAlign: "right" }}>
                      <span style={{ fontSize: 11, fontWeight: 600, fontFamily: "monospace", color: r.pnlPct != null ? (up ? "var(--up)" : "var(--down)") : "var(--ink-4)" }}>
                        {r.pnlPct != null ? `${up ? "▲" : "▼"} ${Math.abs(r.pnlPct).toFixed(2)}%` : "—"}
                      </span>
                    </td>
                    <td style={{ padding: "10px 8px", textAlign: "right" }}>
                      <motion.button whileTap={{ scale: 0.85 }}
                        onClick={e => { e.stopPropagation(); removeHolding(r.id); }}
                        style={{ background: "none", border: "none", cursor: "pointer", color: "var(--ink-4)", padding: 4 }}>
                        <Trash2 size={12} />
                      </motion.button>
                    </td>
                  </motion.tr>
                );
              })}
            </AnimatePresence>
          </tbody>
        </table>
      </div>

      {/* Add form */}
      <AddHoldingForm onAdd={addHolding} />

      <div style={{ fontSize: 10, color: "var(--ink-4)", textAlign: "right" }}>
        Prices delayed ~5 min · Saved to this browser · Click any row to open stock
      </div>
    </div>
  );
}
