import { useEffect, useState, useCallback } from "react";
import { Plus, Trash2, RefreshCw, IndianRupee, ShieldAlert } from "lucide-react";
import { motion, AnimatePresence } from "./motion";
import { listCrises, simulateCrisis, vedaGetPortfolioRisk } from "../api";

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
function CrisisSimulator({ holdings }) {
  const [crises, setCrises] = useState([]);
  const [active, setActive] = useState(null);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => { listCrises().then(setCrises).catch(() => {}); }, []);

  async function run(key) {
    setActive(key); setLoading(true); setResult(null);
    try {
      setResult(await simulateCrisis(key, holdings.map(h => ({ ticker: h.ticker, shares: h.shares }))));
    } catch { setResult({ available: false, headline: "Couldn't run the simulation" }); }
    finally { setLoading(false); }
  }

  if (crises.length === 0) return null;
  const dd = result?.max_drawdown_pct;

  return (
    <div className="glass-panel" style={{ padding: 16, border: "1px solid var(--line)" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
        <ShieldAlert size={16} style={{ color: "var(--amber, #e8a13a)" }} />
        <div className="serif" style={{ fontSize: 15, fontWeight: 600, color: "var(--ink)" }}>Crisis simulator</div>
      </div>
      <p style={{ fontSize: 11.5, color: "var(--ink-3)", margin: "0 0 12px", lineHeight: 1.5 }}>
        Replay your current holdings through a real historical crash. Historical arithmetic on prices we
        archive — not a forecast.
      </p>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: result ? 14 : 0 }}>
        {crises.map(c => (
          <button key={c.key} onClick={() => run(c.key)}
            style={{
              fontSize: 11.5, padding: "6px 12px", borderRadius: 8, cursor: "pointer",
              border: "1px solid", borderColor: active === c.key ? "var(--amber, #e8a13a)" : "var(--line-strong)",
              background: active === c.key ? "var(--panel-2)" : "var(--card-bg)", color: "var(--ink)",
            }}>{c.name}</button>
        ))}
      </div>

      {loading && <div className="eyebrow" style={{ color: "var(--ink-4)" }}>Running…</div>}
      {result && !loading && (
        result.available ? (
          <div>
            <div style={{ display: "flex", gap: 24, flexWrap: "wrap", marginBottom: 8 }}>
              <div>
                <div className="mono" style={{ fontSize: 22, fontWeight: 600, color: "var(--down)" }}>
                  {dd != null ? `${dd.toFixed(0)}%` : "—"}
                </div>
                <div className="eyebrow">worst drawdown</div>
              </div>
              <div>
                <div className="mono" style={{ fontSize: 22, fontWeight: 600, color: result.recovered ? "var(--up)" : "var(--ink)" }}>
                  {result.recovered ? "Recovered" : "No recovery"}
                </div>
                <div className="eyebrow">{result.recovered ? `by ${result.recovery_date}` : "in the window"}</div>
              </div>
              {result.worst_holding && (
                <div>
                  <div className="mono" style={{ fontSize: 18, fontWeight: 600, color: "var(--ink)" }}>
                    {result.worst_holding.replace(/\.(NS|BO)$/, "")}
                  </div>
                  <div className="eyebrow">hardest hit</div>
                </div>
              )}
            </div>
            <p style={{ fontSize: 11.5, color: "var(--ink-3)", lineHeight: 1.5, margin: 0 }}>{result.detail}</p>
            {result.excluded?.length > 0 && (
              <p style={{ fontSize: 10.5, color: "var(--ink-4)", margin: "6px 0 0" }}>
                No archive data for: {result.excluded.map(t => t.replace(/\.(NS|BO)$/, "")).join(", ")}
              </p>
            )}
          </div>
        ) : (
          <p style={{ fontSize: 12, color: "var(--ink-4)", margin: 0 }}>{result.headline}. {result.detail || ""}</p>
        )
      )}
    </div>
  );
}

export default function Portfolio({ onNavigate }) {
  const [holdings, setHoldings] = useState(getPortfolio);
  const [quotes, setQuotes] = useState({});
  const [loading, setLoading] = useState(false);
  const [vedaIntel, setVedaIntel] = useState(null);
  const [vedaRisk, setVedaRisk] = useState(null);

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

  // Fetch portfolio intelligence from VEDA backend (separate from local portfolio)
  useEffect(() => {
    let alive = true;
    fetch(`${API_BASE}/veda/portfolio`)
      .then(r => r.ok ? r.json() : null)
      .then(d => { if (alive && d?.intelligence) setVedaIntel(d.intelligence); })
      .catch(() => {});
    vedaGetPortfolioRisk()
      .then(d => { if (alive && d?.available) setVedaRisk(d); })
      .catch(() => {});
    return () => { alive = false; };
  }, []);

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

      {/* Portfolio Intelligence */}
      {vedaIntel && (
        <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
          className="glass-panel" style={{ padding: 16 }}>
          <div className="eyebrow" style={{ marginBottom: 12 }}>Portfolio Intelligence</div>

          {/* Headline: weighted score + verdict mix */}
          <div style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 14, flexWrap: "wrap" }}>
            {vedaIntel.weighted_orve_score != null && (
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span style={{ fontSize: 10, color: "var(--ink-4)", letterSpacing: "0.06em" }}>WEIGHTED ORVE</span>
                <span className="mono" style={{
                  fontSize: 16, fontWeight: 700,
                  color: vedaIntel.weighted_orve_score >= 70 ? "var(--up)" : vedaIntel.weighted_orve_score >= 50 ? "var(--warn)" : "var(--down)",
                }}>
                  {Math.round(vedaIntel.weighted_orve_score)}
                </span>
              </div>
            )}
            {vedaIntel.verdict_mix && (
              <div style={{ display: "flex", gap: 8 }}>
                {Object.entries(vedaIntel.verdict_mix).map(([v, n]) => n > 0 && (
                  <span key={v} style={{
                    fontSize: 11, fontWeight: 600, padding: "2px 8px", borderRadius: 4,
                    background: v === "BUY" ? "rgba(71,226,102,0.10)" : v === "WATCH" ? "rgba(229,192,123,0.10)" : "rgba(250,84,87,0.10)",
                    border: `1px solid ${v === "BUY" ? "rgba(71,226,102,0.25)" : v === "WATCH" ? "rgba(229,192,123,0.25)" : "rgba(250,84,87,0.25)"}`,
                    color: v === "BUY" ? "var(--up)" : v === "WATCH" ? "var(--warn)" : "var(--down)",
                  }}>
                    {n} {v}
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* Concentration warnings */}
          {vedaIntel.concentration?.length > 0 && (
            <div style={{ marginBottom: 10 }}>
              <div style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 6 }}>Concentration</div>
              {vedaIntel.concentration.map((c, i) => (
                <div key={i} style={{ fontSize: 12, color: "var(--down)", padding: "4px 0", display: "flex", gap: 6 }}>
                  <span>⚠</span>
                  <span>{c.weight_pct}% in {c.company_name || c.ticker}</span>
                </div>
              ))}
            </div>
          )}

          {/* Sector concentration */}
          {vedaIntel.sector_concentration?.length > 0 && (
            <div style={{ marginBottom: 10 }}>
              <div style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 6 }}>Sector Exposure</div>
              {vedaIntel.sector_concentration.map((sc, i) => (
                <div key={i} style={{ fontSize: 12, color: "var(--warn)", padding: "4px 0", display: "flex", gap: 6 }}>
                  <span>⚠</span>
                  <span>{sc.weight_pct}% in {sc.sector}</span>
                </div>
              ))}
            </div>
          )}

          {/* Weak links */}
          {vedaIntel.weak_links?.length > 0 && (
            <div style={{ marginBottom: 10 }}>
              <div style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 6 }}>Weak Links</div>
              {vedaIntel.weak_links.map((w, i) => (
                <div key={i} style={{ fontSize: 12, color: "var(--ink-3)", padding: "5px 0", borderBottom: i < vedaIntel.weak_links.length - 1 ? "1px solid var(--line)" : "none",
                  display: "flex", alignItems: "center", gap: 8, cursor: "pointer" }}
                  onClick={() => onNavigate?.(w.ticker)}>
                  <span className="mono" style={{ fontWeight: 600, color: w.verdict === "AVOID" ? "var(--down)" : "var(--warn)" }}>
                    {w.ticker.replace(".NS","")}
                  </span>
                  <span style={{ fontSize: 10, color: "var(--ink-4)" }}>· {Math.round(w.orve_score)}</span>
                  <span style={{
                    fontSize: 9, padding: "1px 5px", borderRadius: 3, fontWeight: 600,
                    background: w.verdict === "AVOID" ? "rgba(250,84,87,0.12)" : "rgba(229,192,123,0.12)",
                    color: w.verdict === "AVOID" ? "var(--down)" : "var(--warn)",
                  }}>{w.verdict}</span>
                  <span style={{ fontSize: 10, color: "var(--ink-4)", marginLeft: "auto" }}>{w.weight_pct}%</span>
                </div>
              ))}
            </div>
          )}

          {/* Aggregate risk flags */}
          {vedaIntel.aggregate_risk_flags?.length > 0 && (
            <div>
              <div style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 6 }}>Risk Flags</div>
              {vedaIntel.aggregate_risk_flags.map((rf, i) => (
                <div key={i} style={{ fontSize: 11.5, color: "var(--ink-3)", padding: "3px 0", display: "flex", gap: 6 }}>
                  <span style={{ color: "var(--down)" }}>·</span>
                  <span>{rf}</span>
                </div>
              ))}
            </div>
          )}

          {/* Correlation & risk contribution — a small position can dominate
              portfolio risk while looking harmless by capital weight alone. */}
          {vedaRisk && (
            <div style={{ marginTop: 10, paddingTop: 10, borderTop: "1px solid var(--line)" }}>
              <div style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 6 }}>
                Risk Contribution (not just capital weight)
              </div>
              {vedaRisk.headline && (
                <div style={{ fontSize: 12, color: "var(--warn)", padding: "4px 0", marginBottom: 6, display: "flex", gap: 6 }}>
                  <span>⚠</span>
                  <span>{vedaRisk.headline}</span>
                </div>
              )}
              {vedaRisk.positions?.map((p, i) => (
                <div key={i} style={{ fontSize: 12, color: "var(--ink-3)", padding: "4px 0", display: "flex", alignItems: "center", gap: 8 }}>
                  <span className="mono" style={{ fontWeight: 600, color: "var(--ink-2)", minWidth: 90 }}>{p.ticker.replace(".NS", "")}</span>
                  <span style={{ fontSize: 10, color: "var(--ink-4)" }}>capital {p.capital_weight_pct}%</span>
                  <span style={{ fontSize: 10, color: p.risk_vs_capital_gap_pct > 3 ? "var(--warn)" : "var(--ink-4)" }}>
                    · risk {p.risk_weight_pct}%
                  </span>
                </div>
              ))}
              {vedaRisk.high_correlation_pairs?.length > 0 && (
                <div style={{ marginTop: 8 }}>
                  {vedaRisk.high_correlation_pairs.map((pair, i) => (
                    <div key={i} style={{ fontSize: 11, color: "var(--ink-4)", padding: "3px 0" }}>
                      {pair.a.replace(".NS", "")} and {pair.b.replace(".NS", "")} move together (correlation {pair.correlation})
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </motion.div>
      )}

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

      {/* Crisis simulator */}
      <CrisisSimulator holdings={holdings} />

      {/* Add form */}
      <AddHoldingForm onAdd={addHolding} />

      <div style={{ fontSize: 10, color: "var(--ink-4)", textAlign: "right" }}>
        Prices delayed ~5 min · Saved to this browser · Click any row to open stock
      </div>
    </div>
  );
}
