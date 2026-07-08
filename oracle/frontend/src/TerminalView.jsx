import { useEffect, useRef, useState } from "react";
import {
  Gauge, BarChart3, Scale, LineChart, Layers,
  Search, Globe, Star, Brain, BookOpen, Sparkles,
} from "lucide-react";
import { motion, AnimatePresence } from "motion/react";
import { analyze, DEFAULT_WEIGHTS, getSettings, saveSettings, searchTickers, markScoreAlertSeen, getDataStatus, getUserId } from "./api";
import { supabase } from "./lib/supabase";
import Snapshot from "./components/Snapshot";
import Overview from "./components/Overview";
import Fundamentals from "./components/Fundamentals";
import Valuation from "./components/Valuation";
import Weights from "./components/Weights";
import Technicals from "./components/Technicals";
import Narrative from "./components/Narrative";
import MacroContext from "./components/MacroContext";
import Peers from "./components/Peers";
import Earnings from "./components/Earnings";
import VEDA from "./components/VEDA";
import Watchlist, { WatchlistStar } from "./components/Watchlist";
import Portfolio from "./components/Portfolio";
import Options from "./components/Options";
import PriceAlerts, { AlertToast, AlertBell } from "./components/PriceAlerts";
import Intelligence from "./components/Intelligence";
import TrackRecord from "./components/TrackRecord";
import Journal, { LogModal } from "./components/Journal";
import TopPicks from "./components/TopPicks";
import { PageTransition, StaggerSet, Float, EASE, SPRING } from "./design-system";
import SectionTabs from "./components/ui/SectionTabs";



function curSym(currency) {
  return currency === "INR" ? "₹" : (currency || "₹");
}

const NAV = [
  { key: "Snapshot",     label: "Snapshot",     icon: Gauge },
  { key: "Intelligence", label: "Intelligence", icon: Brain },
  { key: "Fundamentals", label: "Fundamentals", icon: BarChart3 },
  { key: "Trends",       label: "Trends",       icon: LineChart },
  { key: "Workbench",    label: "Workbench",    icon: Scale },
  { key: "Context",      label: "Context",      icon: Globe },
  { key: "TopPicks",     label: "Top Picks",    icon: Sparkles },
  { key: "MyStocks",     label: "My Stocks",    icon: Star },
  { key: "Journal",      label: "Journal",      icon: BookOpen },
  { key: "VEDA",         label: "VEDA",         icon: Layers },
];

// Backward-compat map: old tab keys → new tab + optional section
const TAB_ALIASES = {
  Range:       { tab: "Snapshot" },
  Story:       { tab: "Snapshot" },
  Blend:       { tab: "Workbench" },
  Peers:       { tab: "Fundamentals" },
  Macro:       { tab: "Context",  section: "Macro" },
  Earnings:    { tab: "Context",  section: "Earnings" },
  Options:     { tab: "Context",  section: "Options" },
  Watchlist:   { tab: "MyStocks", section: "Watchlist" },
  Portfolio:   { tab: "MyStocks", section: "Portfolio" },
  Alerts:      { tab: "MyStocks", section: "Alerts" },
  TrackRecord: { tab: "Journal",  section: "TrackRecord" },
  Discover:    { tab: "Snapshot" },
};
function resolveTab(key) { return TAB_ALIASES[key] ?? { tab: key }; }

function LoadingSkeleton({ ticker }) {
  const rows = 5;
  const items = 3;
  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="loading-state" style={{ flexDirection: "column", minHeight: 400, gap: 16, padding: "40px 20px" }}>
      <div style={{ textAlign: "center", marginBottom: 8 }}>
        <div className="serif" style={{ fontSize: 15, color: "var(--ink-3)", marginBottom: 4 }}>{ticker}</div>
        <div style={{ height: 10, width: 120, margin: "0 auto", borderRadius: 4, background: "var(--panel-2)", animation: "shimmer 1.5s ease-in-out infinite" }} />
      </div>
      {Array.from({ length: rows }).map((_, r) => (
        <div key={r} style={{ display: "flex", gap: 12, width: "100%", maxWidth: 720, margin: "0 auto" }}>
          {Array.from({ length: items }).map((_, c) => (
            <div key={c} style={{
              flex: 1, height: r === 0 ? 80 : r === 1 ? 100 : r === 2 ? 60 : r === 3 ? 44 : 120,
              borderRadius: 10, background: "var(--panel)", border: "1px solid var(--line)",
              display: "flex", flexDirection: "column", gap: 8, padding: 14,
            }}>
              <div style={{ height: 8, width: "50%", borderRadius: 4, background: "var(--panel-2)", animation: "shimmer 1.5s ease-in-out infinite" }} />
              <div style={{ height: 14, width: "70%", borderRadius: 4, background: "var(--panel-2)", animation: "shimmer 1.5s ease-in-out infinite", animationDelay: "0.2s" }} />
              {r > 1 && <div style={{ height: 8, width: "30%", borderRadius: 4, background: "var(--panel-2)", animation: "shimmer 1.5s ease-in-out infinite", animationDelay: "0.4s" }} />}
            </div>
          ))}
        </div>
      ))}
      <style>{`
        @keyframes shimmer {
          0% { opacity: 0.4; }
          50% { opacity: 0.8; }
          100% { opacity: 0.4; }
        }
      `}</style>
    </motion.div>
  );
}

function TickerSearch({ onSearch, onOpenChange }) {
  const [value, setValue] = useState("");
  const [suggestions, setSuggestions] = useState([]);
  const [open, setOpen] = useState(false);
  const [highlighted, setHighlighted] = useState(0);
  const debounceRef = useRef(null);
  const boxRef = useRef(null);

  useEffect(() => { onOpenChange?.(open); }, [open, onOpenChange]);

  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    if (value.trim().length < 2) { setSuggestions([]); setOpen(false); return; }
    debounceRef.current = setTimeout(async () => {
      try {
        const results = await searchTickers(value.trim());
        setSuggestions(results);
        setOpen(results.length > 0);
        setHighlighted(0);
      } catch { setSuggestions([]); }
    }, 250);
    return () => clearTimeout(debounceRef.current);
  }, [value]);

  useEffect(() => {
    function onClickOutside(e) { if (boxRef.current && !boxRef.current.contains(e.target)) setOpen(false); }
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  function pick(symbol) { onSearch(symbol); setValue(""); setSuggestions([]); setOpen(false); }
  function onKeyDown(e) {
    if (!open || suggestions.length === 0) return;
    if (e.key === "ArrowDown") { e.preventDefault(); setHighlighted(h => (h + 1) % suggestions.length); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setHighlighted(h => (h - 1 + suggestions.length) % suggestions.length); }
    else if (e.key === "Enter") { e.preventDefault(); pick(suggestions[highlighted].symbol); }
    else if (e.key === "Escape") { setOpen(false); }
  }

  return (
    <div ref={boxRef} style={{ position: "relative", zIndex: 9999 }}>
      <form className="obsidian-search" onSubmit={e => { e.preventDefault(); if (value.trim()) pick(value.trim().toUpperCase()); }}>
        <Search size={14} />
        <input value={value} onChange={e => setValue(e.target.value)} onKeyDown={onKeyDown}
          onFocus={() => suggestions.length > 0 && setOpen(true)}
          placeholder="Search NSE/BSE stocks..." aria-label="Search stocks" spellCheck={false} />
      </form>
      {open && (
        <motion.ul initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }}
          transition={SPRING.precision}
          style={{ position: "absolute", top: "calc(100% + 4px)", left: 0, right: 0, zIndex: 9999,
            background: "var(--bg-deep)", border: "1px solid var(--line-strong)", borderRadius: 8,
            margin: 0, padding: 4, listStyle: "none", maxHeight: 260, overflowY: "auto" }}>
          {suggestions.map((s, i) => (
            <motion.li key={s.symbol} role="option" aria-selected={i === highlighted}
              onMouseEnter={() => setHighlighted(i)} onMouseDown={e => e.preventDefault()}
              onClick={() => pick(s.symbol)}
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: i * 0.03, ...SPRING.machina }}
              style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12,
                padding: "8px 10px", borderRadius: 5, cursor: "pointer",
                background: i === highlighted ? "var(--panel-hover)" : "transparent",
                color: "var(--ink)", fontSize: 13, transition: "background 0.12s" }}>
              <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{s.name}</span>
              <span className="mono" style={{ fontSize: 11, color: "var(--ink-4)", flexShrink: 0 }}>{s.symbol}</span>
            </motion.li>
          ))}
        </motion.ul>
      )}
    </div>
  );
}

function NeuralBackground() {
  const canvasRef = useRef(null);
  const mouseRef = useRef({ x: -9999, y: -9999 });

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    let anim;

    function resize() {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    }
    resize();

    const NODE_COUNT = 60;
    const nodes = Array.from({ length: NODE_COUNT }, () => ({
      x: Math.random() * canvas.width,
      y: Math.random() * canvas.height,
      vx: (Math.random() - 0.5) * 0.3,
      vy: (Math.random() - 0.5) * 0.3,
      r: 1.2 + Math.random() * 1.8,
      alpha: 0.15 + Math.random() * 0.35,
    }));

    const onMouse = (e) => {
      mouseRef.current.x = e.clientX;
      mouseRef.current.y = e.clientY;
    };

    window.addEventListener("resize", resize);
    window.addEventListener("mousemove", onMouse);

    function draw() {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      for (const n of nodes) {
        const dxm = n.x - mouseRef.current.x;
        const dym = n.y - mouseRef.current.y;
        const distM = Math.sqrt(dxm * dxm + dym * dym);
        if (distM < 150) {
          const force = (1 - distM / 150) * 1.2;
          n.vx += (dxm / distM) * force;
          n.vy += (dym / distM) * force;
        }
        n.vx += (Math.random() - 0.5) * 0.04;
        n.vy += (Math.random() - 0.5) * 0.04;
        n.vx *= 0.99;
        n.vy *= 0.99;
        n.x += n.vx; n.y += n.vy;
        if (n.x < 10) n.vx += 0.05;
        if (n.x > canvas.width - 10) n.vx -= 0.05;
        if (n.y < 10) n.vy += 0.05;
        if (n.y > canvas.height - 10) n.vy -= 0.05;
        n.x = Math.max(0, Math.min(canvas.width, n.x));
        n.y = Math.max(0, Math.min(canvas.height, n.y));
      }
      for (let i = 0; i < NODE_COUNT; i++) {
        const dxm = nodes[i].x - mouseRef.current.x;
        const dym = nodes[i].y - mouseRef.current.y;
        const distM = Math.sqrt(dxm * dxm + dym * dym);
        if (distM < 180) {
          ctx.beginPath();
          ctx.moveTo(nodes[i].x, nodes[i].y);
          ctx.lineTo(mouseRef.current.x, mouseRef.current.y);
          ctx.strokeStyle = `rgba(255,255,255,${(1 - distM / 180) * 0.25})`;
          ctx.lineWidth = 1.5;
          ctx.stroke();
        }
        for (let j = i + 1; j < NODE_COUNT; j++) {
          const dx = nodes[i].x - nodes[j].x;
          const dy = nodes[i].y - nodes[j].y;
          const dist = Math.sqrt(dx * dx + dy * dy);
          if (dist < 200) {
            ctx.beginPath();
            ctx.moveTo(nodes[i].x, nodes[i].y);
            ctx.lineTo(nodes[j].x, nodes[j].y);
            ctx.strokeStyle = `rgba(255,255,255,${(1 - dist / 200) * 0.08})`;
            ctx.lineWidth = 1;
            ctx.stroke();
          }
        }
        ctx.beginPath();
        ctx.arc(nodes[i].x, nodes[i].y, nodes[i].r, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(255,255,255,${nodes[i].alpha})`;
        ctx.fill();
      }
      if (mouseRef.current.x > 0 && mouseRef.current.x < canvas.width &&
          mouseRef.current.y > 0 && mouseRef.current.y < canvas.height) {
        ctx.beginPath();
        ctx.arc(mouseRef.current.x, mouseRef.current.y, 3, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(255,255,255,0.6)";
        ctx.fill();
      }
      anim = requestAnimationFrame(draw);
    }
    anim = requestAnimationFrame(draw);
    return () => { cancelAnimationFrame(anim); window.removeEventListener("resize", resize); window.removeEventListener("mousemove", onMouse); };
  }, []);

  return (
    <canvas ref={canvasRef} style={{
      position: "fixed", inset: 0, zIndex: 0, pointerEvents: "none",
      width: "100vw", height: "100vh",
    }} />
  );
}

// Global data provenance + freshness chip — reads /api/data-status once on
// mount. Shows the source (green "NSE official close" once the own-data pipeline
// is live) and the last exchange close ingested. Silent until data is reporting.
function DataFreshness() {
  const [status, setStatus] = useState(null);
  useEffect(() => {
    let alive = true;
    getDataStatus()
      .then(d => { if (alive) setStatus(d ?? null); })
      .catch(() => {});
    return () => { alive = false; };
  }, []);
  const asOf = status?.last_ingested_date;
  const official = !!status?.official;
  const source = status?.source;
  if (!asOf && !source) return null;
  let label = asOf;
  try {
    if (asOf) label = new Date(asOf + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short" });
  } catch { /* keep ISO */ }
  const dot = official ? "var(--up)" : "var(--ink-4)";
  const tip = official
    ? `Prices sourced directly from NSE's official end-of-day bhavcopy${asOf ? `, as of ${asOf} close` : ""}. Not a third-party feed.`
    : `Live market data${asOf ? `, as of ${asOf}` : ""}.`;
  return (
    <span title={tip}
      style={{
        display: "inline-flex", alignItems: "center", gap: 6,
        fontSize: 11, fontFamily: "var(--mono)", color: "var(--ink-4)",
        letterSpacing: "0.04em", whiteSpace: "nowrap", cursor: "help",
      }}>
      <span style={{ width: 6, height: 6, borderRadius: "50%", background: dot, display: "inline-block" }} />
      {official && source ? source : "Data"}{label ? ` · as of ${label}` : ""}
    </span>
  );
}

function MarketBanner({ data }) {
  const items = data
    ? [
        ["FAIR", `${curSym(data.currency)}${Math.round(data.blended.base).toLocaleString("en-IN")}`, "up"],
        ["BEAR", `${curSym(data.currency)}${Math.round(data.blended.bear).toLocaleString("en-IN")}`, "down"],
        ["BULL", `${curSym(data.currency)}${Math.round(data.blended.bull).toLocaleString("en-IN")}`, "up"],
        ["VOL", data.volatility_cone?.annualized_volatility != null ? `${(data.volatility_cone.annualized_volatility * 100).toFixed(1)}%` : "--", "flat"],
        ["P/E", data.fundamentals.trailing_pe?.toFixed(1) ?? "--", "flat"],
        ["RSI", data.signals.find(s => s.name.startsWith("RSI"))?.value ?? "--", "flat"],
      ]
    : [["FAIR", "--", "flat"], ["BEAR", "--", "flat"], ["BULL", "--", "flat"], ["VOL", "--", "flat"]];
  return (
    <div className="market-banner">
      {items.map(([label, value, tone], i) => (
        <motion.span key={i} className="market-banner-item"
          initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 + i * 0.03, ...SPRING.machina }}>
          <span>{label}</span>
          <strong className={tone}>{value}</strong>
        </motion.span>
      ))}
    </div>
  );
}

function StockHeader({ data, ticker, active, loading, error, alerts = [], scoreUnseen = 0 }) {
  const up = data ? (data.blended.upside_pct_base == null || data.blended.upside_pct_base >= 0) : true;
  const title = data ? data.company_name : loading ? "Loading..." : ticker;
  return (
    <motion.div className="stock-header"
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, ease: EASE.machina }}>
      <div>
        <motion.div className="eyebrow"
          initial={{ opacity: 0, x: -12 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.1, ...SPRING.machina }}>
          ORVE / {active}
        </motion.div>
        <h1 className="serif" style={{ display: "flex", alignItems: "baseline", gap: 12 }}>
          <motion.span
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.15, duration: 0.5, ease: EASE.machina }}>
            {title}
          </motion.span>
          {data && <motion.span
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.3, duration: 0.3 }}
            style={{ color: "var(--ink-4)", fontFamily: "var(--mono)", fontSize: 13 }}>{data.ticker}</motion.span>}
          {!data && error && <span style={{ color: "var(--ink-4)", fontFamily: "var(--mono)", fontSize: 13 }}>{ticker}</span>}
          {ticker && active !== "MyStocks" && <WatchlistStar ticker={ticker} size={15} />}
          {ticker && active !== "MyStocks" && <AlertBell alerts={alerts} onClick={() => {}} scoreUnseen={scoreUnseen} />}
        </h1>
      </div>
      <motion.div className="price-block"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.25, duration: 0.6, ease: EASE.void }}>
        <div className="price">
          {data && data.current_price != null
            ? `${curSym(data.currency)}${data.current_price.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`
            : "--"}
        </div>
        <div className="change">
          vs fair: <Float amplitude={3} speed={0.8}>
            <span className={up ? "up" : "down"} style={{ fontFamily: "var(--mono)" }}>
              {up ? "\u25B2" : "\u25BC"} {data ? `${Math.abs(data.blended.upside_pct_base).toFixed(1)}%` : "--"}
            </span>
          </Float>
        </div>
      </motion.div>
    </motion.div>
  );
}

export default function TerminalView() {
  const urlParams = new URLSearchParams(window.location.search);
  const [ticker, setTicker] = useState(urlParams.get("ticker") || null);
  const _initResolved = resolveTab(urlParams.get("tab") || "Snapshot");
  const [active, setActive] = useState(_initResolved.tab);
  const [contextSection, setContextSection] = useState(urlParams.get("section") || _initResolved.section || "Macro");
  const [myStocksSection, setMyStocksSection] = useState(urlParams.get("section") || _initResolved.section || "Watchlist");
  const [journalSection, setJournalSection] = useState(urlParams.get("section") || _initResolved.section || "Journal");
  const [weights, setWeights] = useState(DEFAULT_WEIGHTS);
  const [data, setData] = useState(null);
  // Start loading=false when no ticker in the URL; the loadTicker call will set
  // it to true before any async work begins. This prevents AnimatePresence from
  // seeing a key="loading" child that immediately exits on cache-hit (BUG-024).
  const [loading, setLoading] = useState(!!urlParams.get("ticker"));
  const curStocks = useRef(0);
  const TRENDING = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "WIPRO.NS", "ITC.NS", "SBIN.NS", "BHARTIARTL.NS", "ICICIBANK.NS", "TATAMOTORS.NS"];
  const [alerts, setAlerts] = useState([]);
  const [scoreAlerts, setScoreAlerts] = useState([]);

  // Poll alerts globally (every 30s) so the bell badge + toast work on any tab
  useEffect(() => {
    async function pollAlerts() {
      try {
        const res = await fetch((import.meta.env.VITE_API_BASE_URL ?? "/api") + "/alerts?user_id=" + encodeURIComponent(getUserId()));
        if (res.ok) setAlerts(await res.json());
      } catch { /* silent */ }
    }
    async function pollScoreAlerts() {
      try {
        const res = await fetch((import.meta.env.VITE_API_BASE_URL ?? "/api") + "/intelligence/alerts");
        if (res.ok) { const d = await res.json(); setScoreAlerts(d.alerts || []); }
      } catch { /* silent */ }
    }
    pollAlerts();
    pollScoreAlerts();
    const id = setInterval(() => { pollAlerts(); pollScoreAlerts(); }, 30_000);
    return () => clearInterval(id);
  }, []);

  const scoreAlertUnseen = scoreAlerts.filter(a => !a.seen).length;

  // Mark score alerts seen (called when the user opens the Alerts tab). Optimistic
  // local update + fire-and-forget server calls so the bell badge clears.
  const markScoreAlertsSeen = (ids) => {
    if (!ids || !ids.length) return;
    setScoreAlerts(prev => prev.map(a => ids.includes(a.id) ? { ...a, seen: true } : a));
    ids.forEach(id => { markScoreAlertSeen(id).catch(() => {}); });
  };

  // Allow child components to switch tabs via custom event (supports old + new keys)
  useEffect(() => {
    const handler = (e) => {
      const resolved = resolveTab(e.detail);
      setActive(resolved.tab);
      if (resolved.section) {
        setContextSection(s => resolved.tab === "Context"  ? resolved.section : s);
        setMyStocksSection(s => resolved.tab === "MyStocks" ? resolved.section : s);
        setJournalSection(s => resolved.tab === "Journal"  ? resolved.section : s);
      }
    };
    window.addEventListener("orve:switch-tab", handler);
    return () => window.removeEventListener("orve:switch-tab", handler);
  }, []);
  const [error, setError] = useState(null);
  const [searchOpen, setSearchOpen] = useState(false);
  const [dockHover, setDockHover] = useState(null);
  const [journalModal, setJournalModal] = useState(false);
  const debounceRef = useRef(null);
  const loadAbortRef = useRef(null);

  // Per-ticker cache: switching back to a seen stock is instant, no server call.
  // Seeded from localStorage so recent tickers survive page reloads.
  // Bump the version suffix whenever the analyze response shape changes so
  // stale entries from an older deploy are dropped instead of rendered.
  const LS_CACHE_KEY = "orve_ticker_cache_v5";
  const LS_MAX = 5; // keep the 5 most-recently-used tickers
  const LS_TTL_MS = 6 * 60 * 60 * 1000; // 6h — re-fetch anything older
  const tickerCache = useRef((() => {
    try {
      const stored = localStorage.getItem(LS_CACHE_KEY);
      if (stored) {
        const now = Date.now();
        const fresh = JSON.parse(stored).filter(
          ([, entry]) => entry?.ts && now - entry.ts < LS_TTL_MS
        );
        return new Map(fresh);
      }
      // Drop poisoned caches from older deploys (v1 had no TTL; v2 predates
      // the screener financials fields — EPS/EBITDA/debt/enterprise value).
      localStorage.removeItem("orve_ticker_cache_v1");
      localStorage.removeItem("orve_ticker_cache_v2");
      localStorage.removeItem("orve_ticker_cache_v3");
      localStorage.removeItem("orve_ticker_cache_v4");
    } catch { /* corrupt storage — start fresh */ }
    return new Map();
  })());

  function _persistCache() {
    try {
      // Trim to most-recent LS_MAX entries (Map preserves insertion order)
      const entries = [...tickerCache.current.entries()];
      const trimmed = entries.slice(-LS_MAX);
      localStorage.setItem(LS_CACHE_KEY, JSON.stringify(trimmed));
    } catch { /* localStorage full or unavailable — silently skip */ }
  }

  async function loadTicker(nextTicker, { force = false } = {}) {
    const clean = nextTicker.trim().toUpperCase();
    if (!clean) return;
    setTicker(clean); setError(null);

    // Serve from cache if available, fresh, and not a forced refresh
    if (!force && tickerCache.current.has(clean)) {
      const entry = tickerCache.current.get(clean);
      if (entry?.ts && Date.now() - entry.ts < LS_TTL_MS) {
        setLoading(true);
        setData(null);
        // Defer one animation frame so AnimatePresence registers the loading state
        // before we transition to content — prevents the cache-hit deadlock (BUG-024).
        requestAnimationFrame(() => {
          setData(entry.data);
          setWeights(entry.weights);
          setLoading(false);
        });
        return;
      }
      tickerCache.current.delete(clean); // stale — fall through to re-fetch
    }

    // Cancel any in-flight load before starting a new one
    if (loadAbortRef.current) loadAbortRef.current.abort();
    const ctrl = new AbortController();
    loadAbortRef.current = ctrl;

    setLoading(true); setData(null);
    try {
      const savedWeights = await getSettings(clean);
      if (ctrl.signal.aborted) return;
      setWeights(savedWeights);
      const result = await analyze(clean, savedWeights);
      if (ctrl.signal.aborted) return;
      setData(result);
      tickerCache.current.set(clean, { data: result, weights: savedWeights, ts: Date.now() });
      _persistCache();
      } catch (e) {
        if (ctrl.signal.aborted) return;
        const msg = e?.message ?? "";
        const isTimeout = msg.includes("timeout") || msg.includes("30");
        const isNetwork = msg.includes("Network Error") || msg.includes("ERR_CONNECTION");
        const friendly = isNetwork
          ? `Unable to connect to the analysis service. Please try again in a moment.`
          : isTimeout
            ? `Request timed out. The backend might be starting up or yfinance is slow.`
            : msg.includes("No data") || msg.includes("404")
              ? `No data found for ${clean}. Check the ticker symbol.`
              : msg.includes("429") || msg.includes("rate")
                ? "Data provider is rate-limited. Try again in a moment."
                : `Couldn't load ${clean}.`;
        setError(friendly);
      } finally {
        // Clear loading on both success and error. Skip if this load was
        // superseded — a newer loadTicker owns the loading state now.
        if (!ctrl.signal.aborted) setLoading(false);
      }
  }

  // Load ticker from URL params on mount
  const initialLoadDone = useRef(false);
  useEffect(() => {
    if (initialLoadDone.current) return;
    initialLoadDone.current = true;
    const p = new URLSearchParams(window.location.search);
    const urlTicker = p.get("ticker");
    if (urlTicker) loadTicker(urlTicker);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Sync ticker + active tab + section to URL
  useEffect(() => {
    if (!ticker) return;
    const p = new URLSearchParams(window.location.search);
    p.set("ticker", ticker);
    p.set("tab", active);
    const sectionByTab = { Context: contextSection, MyStocks: myStocksSection, Journal: journalSection };
    const currentSection = sectionByTab[active];
    const defaultSection = { Context: "Macro", MyStocks: "Watchlist", Journal: "Journal" }[active];
    if (currentSection && currentSection !== defaultSection) {
      p.set("section", currentSection);
    } else {
      p.delete("section");
    }
    const qs = p.toString();
    if (window.location.search !== `?${qs}`) {
      window.history.replaceState({}, "", `?${qs}`);
    }
  }, [ticker, active, contextSection, myStocksSection, journalSection]);

  function handleWeightsChange(next) {
    setWeights(next);
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(async () => {
      try { setData(await analyze(ticker, next)); await saveSettings(ticker, next); }
      catch (e) { setError(e?.message || "Failed to recompute"); }
    }, 350);
  }

  if (!ticker) {
    return (
      <div className="app-shell" style={{ display: "flex", alignItems: "center", justifyContent: "center", minHeight: "100vh" }}>
        <NeuralBackground />
        <button
          onClick={async () => { await supabase.auth.signOut(); window.location.href = '/signin'; }}
          style={{
            position: "fixed", top: 20, right: 24, zIndex: 10,
            background: 'none', border: '1px solid rgba(255,255,255,0.12)',
            color: 'var(--ink-3)', fontFamily: 'var(--mono)', fontSize: '0.7rem',
            letterSpacing: '0.08em', textTransform: 'uppercase',
            padding: '0.35rem 0.8rem', cursor: 'pointer', borderRadius: '4px',
            transition: 'border-color 0.2s, color 0.2s',
          }}
          onMouseEnter={e => { e.currentTarget.style.borderColor = 'rgba(255,255,255,0.3)'; e.currentTarget.style.color = 'var(--ink)'; }}
          onMouseLeave={e => { e.currentTarget.style.borderColor = 'rgba(255,255,255,0.12)'; e.currentTarget.style.color = 'var(--ink-3)'; }}
        >
          Sign out
        </button>
        <motion.div
          initial={{ opacity: 1, y: 0 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, ease: EASE.void }}
          style={{ position: "relative", zIndex: 1, textAlign: "center", maxWidth: 720, width: "100%", padding: 20 }}
        >
          <div className="sans" style={{ fontSize: 96, fontWeight: 900, color: "var(--ink)", marginBottom: 8, letterSpacing: "-0.04em" }}>
            ORVE
          </div>
          <div style={{ width: 60, height: 3, background: "linear-gradient(90deg, var(--ink-4), var(--accent), var(--ink-4))", borderRadius: 2, margin: "0 auto 14px", opacity: 0.7 }} />
          <div style={{ fontSize: 18, color: "var(--ink-4)", marginBottom: 52, fontWeight: 400, letterSpacing: "0.02em" }}>
            Indian Equities Research Terminal
          </div>
          <div style={{ maxWidth: 640, margin: "0 auto" }}>
            <TickerSearch onSearch={loadTicker} onOpenChange={setSearchOpen} />
          </div>
          <div style={{ display: "flex", justifyContent: "center", gap: 24, marginTop: 24 }}>
            {[
              { label: "Browse Trending", action: () => { const s = TRENDING[curStocks.current++ % TRENDING.length]; loadTicker(s); setActive("Snapshot"); } },
              { label: "Top Stories", action: () => { const s = TRENDING[curStocks.current++ % TRENDING.length]; loadTicker(s); setActive("Snapshot"); } },
              { label: "VEDA Universe", action: () => { setTicker("NSE"); setLoading(false); setActive("VEDA"); window.history.replaceState({}, "", "?ticker=NSE&tab=VEDA"); } },
            ].map(({ label, action }) => (
              <span key={label} onClick={action}
                style={{ fontSize: 13, color: "var(--ink-4)", cursor: "pointer", transition: "color 0.15s", borderBottom: "1px solid transparent" }}
                onMouseEnter={e => { e.currentTarget.style.color = "var(--ink)"; e.currentTarget.style.borderBottomColor = "var(--ink-3)"; }}
                onMouseLeave={e => { e.currentTarget.style.color = "var(--ink-4)"; e.currentTarget.style.borderBottomColor = "transparent"; }}>
                {label}
              </span>
            ))}
          </div>
          <div style={{ position: "fixed", bottom: 24, left: 0, right: 0, textAlign: "center", fontSize: 11, color: "var(--ink-4)", opacity: 0.4, letterSpacing: "0.08em" }}>
            ORACLE RESEARCH & VALUATION ENGINE
          </div>
        </motion.div>
      </div>
    );
  }

  return (
    <motion.div className="app-shell"
      initial={{ opacity: 1 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.4, ease: EASE.void }}>
      <nav className="top-nav" style={{ backdropFilter: "blur(12px)", WebkitBackdropFilter: "blur(12px)", zIndex: 100 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 32 }}>
          <motion.span className="top-nav-brand"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.6, ease: EASE.void }}
            style={{ fontWeight: 800, cursor: "pointer" }}
            onClick={() => {
              if (loadAbortRef.current) loadAbortRef.current.abort();
              setTicker(null); setData(null); setError(null); setLoading(false);
              window.history.replaceState({}, "", window.location.pathname);
            }}>
            ORVE
          </motion.span>
          <DataFreshness />
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <TickerSearch onSearch={loadTicker} onOpenChange={setSearchOpen} />
          <button
            onClick={async () => { await supabase.auth.signOut(); window.location.href = '/signin'; }}
            style={{
              background: 'none', border: '1px solid rgba(255,255,255,0.12)',
              color: 'var(--ink-3)', fontFamily: 'var(--mono)', fontSize: '0.7rem',
              letterSpacing: '0.08em', textTransform: 'uppercase',
              padding: '0.35rem 0.8rem', cursor: 'pointer', borderRadius: '4px',
              whiteSpace: 'nowrap', transition: 'border-color 0.2s, color 0.2s',
            }}
            onMouseEnter={e => { e.currentTarget.style.borderColor = 'rgba(255,255,255,0.3)'; e.currentTarget.style.color = 'var(--ink)'; }}
            onMouseLeave={e => { e.currentTarget.style.borderColor = 'rgba(255,255,255,0.12)'; e.currentTarget.style.color = 'var(--ink-3)'; }}
          >
            Sign out
          </button>
        </div>
      </nav>

      <motion.div animate={{ opacity: searchOpen ? 0 : 1 }} transition={{ duration: searchOpen ? 0.12 : 0.4 }} style={{ pointerEvents: searchOpen ? "none" : "auto" }}>
        <MarketBanner data={data} />
      </motion.div>

      <StockHeader data={data} ticker={ticker} active={active} loading={loading} error={error} alerts={alerts} scoreUnseen={scoreAlertUnseen} />

      <main className="workspace">
        <AnimatePresence mode="wait">
          {loading && (
            <PageTransition key="loading" mode="void">
              <LoadingSkeleton ticker={ticker} />
            </PageTransition>
          )}
          {error && (
            <PageTransition key="error" mode="kinetic">
              <motion.div className="error-state">
                <div style={{ display: "flex", flexDirection: "column", gap: 6, maxWidth: 480 }}>
                  <span style={{ fontWeight: 600 }}>
                    {error.toLowerCase().includes("rate") || error.toLowerCase().includes("429")
                      ? "Market data is temporarily busy"
                      : error.toLowerCase().includes("not found") || error.toLowerCase().includes("no data")
                      ? `No data found for "${ticker}"`
                      : "Something went wrong"}
                  </span>
                  <span style={{ fontSize: 12, color: "var(--ink-4)", fontWeight: 400 }}>
                    {error.toLowerCase().includes("rate") || error.toLowerCase().includes("429")
                      ? "Yahoo Finance briefly limits requests when many stocks are loaded at once. It clears in 1–2 minutes — just retry."
                      : error.toLowerCase().includes("not found") || error.toLowerCase().includes("no data")
                      ? "Check the ticker symbol and try again. NSE tickers should end with .NS (e.g. INFY.NS)."
                      : error}
                  </span>
                </div>
                <motion.button onClick={() => loadTicker(ticker)}
                  whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}>
                  Retry
                </motion.button>
              </motion.div>
            </PageTransition>
          )}
          {/* Tabs that work without data */}
          {active === "VEDA" && !loading && (
            <PageTransition key="VEDA" mode="stack">
              <VEDA onSelectTicker={t => { setTicker(t); loadTicker(t); setActive("Snapshot"); }} />
            </PageTransition>
          )}
          {active === "TopPicks" && !loading && (
            <PageTransition key="TopPicks" mode="stack">
              <div style={{ padding: "0 0 120px" }}>
                <TopPicks onSelectTicker={t => { setTicker(t); loadTicker(t); setActive("Snapshot"); }} />
              </div>
            </PageTransition>
          )}
          {active === "MyStocks" && (
            <PageTransition key="MyStocks" mode="stack">
              <div style={{ padding: "0 0 120px" }}>
                <SectionTabs
                  sections={[{ key: "Watchlist", label: "Watchlist" }, { key: "Portfolio", label: "Portfolio" }, { key: "Alerts", label: "Alerts" }]}
                  active={myStocksSection}
                  onChange={setMyStocksSection}
                />
                {myStocksSection === "Watchlist" && <Watchlist onNavigate={t => { loadTicker(t); setActive("Snapshot"); }} />}
                {myStocksSection === "Portfolio" && <Portfolio onNavigate={t => { loadTicker(t); setActive("Snapshot"); }} />}
                {myStocksSection === "Alerts" && (
                  <PriceAlerts currentTicker={ticker} onAlertsChange={setAlerts} scoreAlerts={scoreAlerts} onScoreAlertsSeen={markScoreAlertsSeen} onNavigate={t => { loadTicker(t); setActive("Intelligence"); }} />
                )}
              </div>
            </PageTransition>
          )}
          {active === "Journal" && (
            <PageTransition key="Journal" mode="stack">
              <div style={{ padding: "0 0 120px" }}>
                <SectionTabs
                  sections={[{ key: "Journal", label: "Journal" }, { key: "TrackRecord", label: "Track Record" }]}
                  active={journalSection}
                  onChange={setJournalSection}
                />
                {journalSection === "Journal" && <Journal onSelectTicker={(t) => { loadTicker(t); setActive("Intelligence"); }} />}
                {journalSection === "TrackRecord" && <TrackRecord onSelectTicker={(t) => { loadTicker(t); setActive("Snapshot"); }} />}
              </div>
            </PageTransition>
          )}
          {/* Tabs that require data */}
          {data && !loading && active === "Snapshot" && (
            <PageTransition key="Snapshot" mode="kinetic">
              <StaggerSet stagger={0.04}>
                <Snapshot data={data} onSeeDetails={() => setActive("Workbench")} />
                <div style={{ margin: "32px 0 8px", paddingLeft: 4 }}>
                  <span className="eyebrow" style={{ fontSize: 10, color: "var(--ink-3)", letterSpacing: "0.1em" }}>VALUATION RANGE</span>
                </div>
                <Overview data={data} />
                <div style={{ margin: "32px 0 8px", paddingLeft: 4 }}>
                  <span className="eyebrow" style={{ fontSize: 10, color: "var(--ink-3)", letterSpacing: "0.1em" }}>THE STORY</span>
                </div>
                <Narrative data={data} />
              </StaggerSet>
            </PageTransition>
          )}
          {data && !loading && active === "Intelligence" && (
            <PageTransition key="Intelligence" mode="kinetic">
              <StaggerSet stagger={0.04}>
                <Intelligence data={data} ticker={data?.ticker} />
                <button
                  onClick={() => setJournalModal(true)}
                  style={{
                    position: "fixed", bottom: 28, right: 28, zIndex: 50,
                    display: "flex", alignItems: "center", gap: 7,
                    fontSize: 12, fontWeight: 600, padding: "10px 18px",
                    background: "var(--ink)", border: "none",
                    borderRadius: 10, cursor: "pointer", color: "var(--bg)",
                    boxShadow: "0 4px 20px rgba(0,0,0,0.35)",
                  }}
                >
                  <BookOpen size={14} /> Log Decision
                </button>
              </StaggerSet>
            </PageTransition>
          )}
          {data && !loading && active === "Fundamentals" && (
            <PageTransition key="Fundamentals" mode="kinetic">
              <StaggerSet stagger={0.04}>
                <Fundamentals data={data} />
                <div style={{ margin: "32px 0 8px", paddingLeft: 4 }}>
                  <span className="eyebrow" style={{ fontSize: 10, color: "var(--ink-3)", letterSpacing: "0.1em" }}>PEER COMPARISON</span>
                </div>
                <Peers data={data} />
              </StaggerSet>
            </PageTransition>
          )}
          {data && !loading && active === "Trends" && (
            <PageTransition key="Trends" mode="kinetic">
              <StaggerSet stagger={0.04}>
                <Technicals data={data} />
              </StaggerSet>
            </PageTransition>
          )}
          {data && !loading && active === "Workbench" && (
            <PageTransition key="Workbench" mode="kinetic">
              <StaggerSet stagger={0.04}>
                <Valuation
                  ticker={data.ticker}
                  orveScore={data.intelligence?.orve_score}
                  marginOfSafety={data.intelligence?.margin_of_safety_pct}
                />
                <div style={{ margin: "32px 0 8px", paddingLeft: 4 }}>
                  <span className="eyebrow" style={{ fontSize: 10, color: "var(--ink-3)", letterSpacing: "0.1em" }}>BLEND WEIGHTS</span>
                </div>
                <Weights data={data} weights={weights} onChange={handleWeightsChange} />
              </StaggerSet>
            </PageTransition>
          )}
          {data && !loading && active === "Context" && (
            <PageTransition key="Context" mode="kinetic">
              <div style={{ padding: "0 0 120px" }}>
                <SectionTabs
                  sections={[{ key: "Macro", label: "Macro" }, { key: "Earnings", label: "Earnings" }, { key: "Options", label: "Options" }]}
                  active={contextSection}
                  onChange={setContextSection}
                />
                {contextSection === "Macro" && <MacroContext data={data} />}
                {contextSection === "Earnings" && <Earnings data={data} />}
                {contextSection === "Options" && <Options data={data} />}
              </div>
            </PageTransition>
          )}
        </AnimatePresence>
      </main>

      <AlertToast
        alerts={alerts}
        onDismiss={id => setAlerts(prev => prev.map(a => a.id === id ? { ...a, seen: true } : a))}
      />

      {journalModal && data && (
        <LogModal
          ticker={data.ticker}
          companyName={data.company_name}
          prefill={{
            price_at_decision: data.current_price,
            orve_score: data.intelligence?.orve_score,
            verdict: data.intelligence?.verdict,
            fair_value: data.intelligence?.valuation?.fair_value,
            margin_of_safety_pct: data.intelligence?.valuation?.margin_of_safety,
            drivers: data.intelligence?.thesis?.drivers,
            triggers: data.intelligence?.thesis?.triggers,
            pillars: data.intelligence?.pillars,
          }}
          onClose={() => setJournalModal(false)}
          onSaved={() => setJournalModal(false)}
        />
      )}

      <motion.nav className="frosted-dock"
        initial={{ y: 80, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ delay: 0.4, type: "spring", stiffness: 260, damping: 24, mass: 1.2 }}>
        {NAV.map((n, i) => {
          const Icon = n.icon;
          const isHover = dockHover === n.key;
          const isActive = n.key === active;
          return (
            <motion.button key={n.key}
              className={`dock-btn${isActive ? " active" : ""}`}
              onClick={() => setActive(n.key)}
              onMouseEnter={() => setDockHover(n.key)}
              onMouseLeave={() => setDockHover(null)}
              aria-label={n.label} title={n.label}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.5 + i * 0.05, ...SPRING.kinetic }}
              whileHover={{ y: -4, scale: 1.06 }}
              whileTap={{ scale: 0.94 }}>
              <motion.div animate={isHover ? { rotate: [0, -8, 8, 0] } : {}}
                transition={{ duration: 0.4 }}>
                <Icon size={18} />
              </motion.div>
              <span>{n.label}</span>
            </motion.button>
          );
        })}
      </motion.nav>
    </motion.div>
  );
}
