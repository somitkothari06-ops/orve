import { useEffect, useState, useCallback } from "react";
import { Star, TrendingUp, TrendingDown, RefreshCw, Search, Trash2, ExternalLink } from "lucide-react";
import { motion, AnimatePresence } from "./motion";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api";

function fmtPrice(n, currency = "₹") {
  if (n == null) return "—";
  return `${currency === "INR" ? "₹" : currency}${n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}
function fmtMcap(n) {
  if (n == null) return "—";
  const cr = n / 1e7;
  if (cr >= 1e5) return `₹${(cr / 1e5).toFixed(1)} L Cr`;
  if (cr >= 1e3) return `₹${(cr / 1e3).toFixed(1)}K Cr`;
  return `₹${cr.toFixed(0)} Cr`;
}

// ── localStorage helpers ────────────────────────────────────────────────────
const LS_KEY = "orve_watchlist";
export function getWatchlist() {
  try { return JSON.parse(localStorage.getItem(LS_KEY) || "[]"); } catch { return []; }
}
export function addToWatchlist(ticker) {
  const list = getWatchlist();
  if (!list.includes(ticker)) localStorage.setItem(LS_KEY, JSON.stringify([...list, ticker]));
}
export function removeFromWatchlist(ticker) {
  localStorage.setItem(LS_KEY, JSON.stringify(getWatchlist().filter(t => t !== ticker)));
}
export function isInWatchlist(ticker) {
  return getWatchlist().includes(ticker);
}

// ── WatchlistStar — drop-in button for any other tab ───────────────────────
export function WatchlistStar({ ticker, size = 16 }) {
  const [saved, setSaved] = useState(() => isInWatchlist(ticker));
  useEffect(() => { setSaved(isInWatchlist(ticker)); }, [ticker]);

  function toggle(e) {
    e.stopPropagation();
    if (saved) { removeFromWatchlist(ticker); setSaved(false); }
    else        { addToWatchlist(ticker);    setSaved(true); }
    window.dispatchEvent(new CustomEvent("watchlist-changed"));
  }

  return (
    <motion.button
      onClick={toggle}
      whileTap={{ scale: 0.85 }}
      title={saved ? "Remove from watchlist" : "Add to watchlist"}
      style={{
        background: "none", border: "none", cursor: "pointer", padding: 4,
        color: saved ? "#f6ad55" : "var(--ink-4)",
        transition: "color 0.2s",
      }}
    >
      <Star size={size} fill={saved ? "#f6ad55" : "none"} />
    </motion.button>
  );
}

// ── QuoteRow — one stock in the watchlist table ─────────────────────────────
function QuoteRow({ quote, onNavigate, onRemove }) {
  if (!quote) return null;
  const up = (quote.day_change_pct ?? 0) >= 0;
  const cur = quote.currency === "INR" ? "₹" : quote.currency;

  // 52-week position bar (0-100%)
  const rangePct = quote.week_52_high && quote.week_52_low && quote.price
    ? Math.min(Math.max((quote.price - quote.week_52_low) / (quote.week_52_high - quote.week_52_low) * 100, 0), 100)
    : null;

  return (
    <motion.tr
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, x: -20 }}
      style={{ borderBottom: "1px solid var(--line)", cursor: "pointer" }}
      onClick={() => onNavigate(quote.ticker)}
    >
      {/* Company */}
      <td style={{ padding: "12px 16px" }}>
        <div style={{ fontWeight: 500, fontSize: 13, color: "var(--ink)" }}>
          {quote.company_name || quote.ticker}
        </div>
        <div style={{ fontSize: 10, color: "var(--ink-4)", fontFamily: "monospace", marginTop: 2 }}>
          {quote.ticker}
        </div>
      </td>

      {/* Price + day change */}
      <td style={{ padding: "12px 16px", textAlign: "right" }}>
        <div className="mono" style={{ fontSize: 14, fontWeight: 600, color: "var(--ink)" }}>
          {fmtPrice(quote.price, quote.currency)}
        </div>
        {quote.day_change_pct != null && (
          <div style={{ fontSize: 11, fontWeight: 500, color: up ? "var(--up)" : "var(--down)", marginTop: 2, fontFamily: "monospace" }}>
            {up ? "▲" : "▼"} {Math.abs(quote.day_change_pct).toFixed(2)}%
          </div>
        )}
      </td>

      {/* 52-week range bar */}
      <td style={{ padding: "12px 16px", minWidth: 140 }}>
        {rangePct != null ? (
          <div>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 9, color: "var(--ink-4)", marginBottom: 3, fontFamily: "monospace" }}>
              <span>₹{quote.week_52_low?.toFixed(0)}</span>
              <span>₹{quote.week_52_high?.toFixed(0)}</span>
            </div>
            <div style={{ position: "relative", height: 4, background: "var(--panel-2)", borderRadius: 999 }}>
              <div style={{ position: "absolute", left: 0, top: 0, height: "100%", width: `${rangePct}%`, background: up ? "var(--up)" : "var(--down)", borderRadius: 999 }} />
              <div style={{ position: "absolute", top: -2, left: `${rangePct}%`, transform: "translateX(-50%)", width: 8, height: 8, borderRadius: "50%", background: up ? "var(--up)" : "var(--down)", border: "2px solid var(--bg)" }} />
            </div>
            <div style={{ textAlign: "center", fontSize: 9, color: "var(--ink-4)", marginTop: 3 }}>
              {rangePct.toFixed(0)}% of 52-week range
            </div>
          </div>
        ) : <span style={{ color: "var(--ink-4)", fontSize: 11 }}>—</span>}
      </td>

      {/* P/E */}
      <td style={{ padding: "12px 16px", textAlign: "right" }}>
        <span className="mono" style={{ fontSize: 13, color: "var(--ink-2)" }}>
          {quote.trailing_pe != null ? `${quote.trailing_pe.toFixed(1)}x` : "—"}
        </span>
      </td>

      {/* Market cap */}
      <td style={{ padding: "12px 16px", textAlign: "right" }}>
        <span className="mono" style={{ fontSize: 12, color: "var(--ink-3)" }}>
          {fmtMcap(quote.market_cap)}
        </span>
      </td>

      {/* Actions */}
      <td style={{ padding: "12px 8px", textAlign: "right" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 4, justifyContent: "flex-end" }}>
          <motion.button
            whileTap={{ scale: 0.85 }}
            onClick={(e) => { e.stopPropagation(); onNavigate(quote.ticker); }}
            title="Open stock"
            style={{ background: "none", border: "none", cursor: "pointer", color: "var(--ink-4)", padding: 4 }}
          >
            <ExternalLink size={13} />
          </motion.button>
          <motion.button
            whileTap={{ scale: 0.85 }}
            onClick={(e) => { e.stopPropagation(); onRemove(quote.ticker); }}
            title="Remove from watchlist"
            style={{ background: "none", border: "none", cursor: "pointer", color: "var(--ink-4)", padding: 4 }}
          >
            <Trash2 size={13} />
          </motion.button>
        </div>
      </td>
    </motion.tr>
  );
}

// ── Main Watchlist component ────────────────────────────────────────────────
export default function Watchlist({ onNavigate }) {
  const [tickers, setTickers] = useState(getWatchlist);
  const [quotes, setQuotes] = useState({});
  const [loading, setLoading] = useState(false);
  const [addInput, setAddInput] = useState("");

  // Re-sync from localStorage when another tab modifies it
  useEffect(() => {
    const handler = () => setTickers(getWatchlist());
    window.addEventListener("watchlist-changed", handler);
    return () => window.removeEventListener("watchlist-changed", handler);
  }, []);

  const fetchQuotes = useCallback(async (list) => {
    if (list.length === 0) return;
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/quotes`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tickers: list }),
      });
      const data = await res.json();
      setQuotes(data);
    } catch { /* silent — rows stay as loading */ }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { fetchQuotes(tickers); }, [tickers, fetchQuotes]);

  function handleAdd(e) {
    e.preventDefault();
    const t = addInput.trim().toUpperCase();
    if (!t) return;
    const ticker = t.includes(".") ? t : `${t}.NS`;
    addToWatchlist(ticker);
    setTickers(getWatchlist());
    setAddInput("");
    window.dispatchEvent(new CustomEvent("watchlist-changed"));
  }

  function handleRemove(ticker) {
    removeFromWatchlist(ticker);
    setTickers(getWatchlist());
    window.dispatchEvent(new CustomEvent("watchlist-changed"));
  }

  function handleNavigate(ticker) {
    onNavigate(ticker);
  }

  if (tickers.length === 0) return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", minHeight: 320, gap: 16 }}>
      <Star size={36} style={{ color: "var(--ink-4)" }} />
      <div style={{ textAlign: "center" }}>
        <div style={{ fontSize: 16, fontWeight: 500, color: "var(--ink-2)", marginBottom: 6 }}>Your watchlist is empty</div>
        <div style={{ fontSize: 13, color: "var(--ink-4)" }}>Star any stock to save it here, or add one below</div>
      </div>
      <form onSubmit={handleAdd} style={{ display: "flex", gap: 8, marginTop: 8 }}>
        <input
          value={addInput}
          onChange={e => setAddInput(e.target.value)}
          placeholder="INFY or INFY.NS"
          style={{
            background: "var(--panel-2)", border: "1px solid var(--line)", borderRadius: "var(--radius)",
            color: "var(--ink)", padding: "8px 14px", fontSize: 13, fontFamily: "monospace", outline: "none", width: 180,
          }}
        />
        <button type="submit" style={{
          background: "var(--ink)", color: "var(--bg)", border: "none", borderRadius: "var(--radius)",
          padding: "8px 16px", fontSize: 12, fontWeight: 600, cursor: "pointer",
        }}>
          Add
        </button>
      </form>
    </div>
  );

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {/* Toolbar */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
        <form onSubmit={handleAdd} style={{ display: "flex", gap: 8 }}>
          <input
            value={addInput}
            onChange={e => setAddInput(e.target.value)}
            placeholder="Add ticker (INFY or INFY.NS)"
            style={{
              background: "var(--panel-2)", border: "1px solid var(--line)", borderRadius: "var(--radius)",
              color: "var(--ink)", padding: "7px 12px", fontSize: 12, fontFamily: "monospace", outline: "none", width: 220,
            }}
          />
          <button type="submit" style={{
            background: "var(--ink)", color: "var(--bg)", border: "none", borderRadius: "var(--radius)",
            padding: "7px 14px", fontSize: 12, fontWeight: 600, cursor: "pointer",
          }}>
            + Add
          </button>
        </form>
        <motion.button
          whileTap={{ scale: 0.9 }}
          onClick={() => fetchQuotes(tickers)}
          disabled={loading}
          style={{ background: "none", border: "1px solid var(--line)", borderRadius: "var(--radius)", cursor: "pointer", color: "var(--ink-4)", padding: "7px 12px", display: "flex", alignItems: "center", gap: 6, fontSize: 12 }}
        >
          <RefreshCw size={13} style={{ animation: loading ? "spin 1s linear infinite" : "none" }} />
          Refresh
        </motion.button>
      </div>

      {/* Table */}
      <div className="glass-panel" style={{ padding: 0, overflow: "hidden" }}>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ borderBottom: "1px solid var(--line)" }}>
              {["Company", "Price / Change", "52-Week Range", "P/E", "Market Cap", ""].map(h => (
                <th key={h} style={{ padding: "10px 16px", textAlign: h === "Company" ? "left" : "right", fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", fontWeight: 600, whiteSpace: "nowrap" }}>
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <AnimatePresence>
              {tickers.map(t => (
                <QuoteRow
                  key={t}
                  quote={quotes[t]}
                  onNavigate={handleNavigate}
                  onRemove={handleRemove}
                />
              ))}
            </AnimatePresence>
          </tbody>
        </table>
      </div>

      <div style={{ fontSize: 10, color: "var(--ink-4)", textAlign: "right" }}>
        Prices delayed ~5 min · Saved to this browser · Click any row to open
      </div>
    </div>
  );
}
