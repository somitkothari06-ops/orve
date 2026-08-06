import { useEffect, useState, useCallback, useMemo } from "react";
import { AlertTriangle, RefreshCw, Users, ChevronUp, ChevronDown, SlidersHorizontal, X } from "lucide-react";
import { motion, AnimatePresence } from "./motion";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api";

async function fetchPeers(ticker) {
  const res = await fetch(`${API_BASE}/peers/${ticker}`);
  if (!res.ok) throw new Error(`Peer fetch failed: ${res.status}`);
  return res.json();
}

async function fetchSimilar(ticker) {
  const res = await fetch(`${API_BASE}/peers/${ticker}/similar?top_n=5&cross_sector_only=true`);
  if (!res.ok) throw new Error(`Similarity fetch failed: ${res.status}`);
  return res.json();
}

// "Businesses like this one" — fundamentals-fingerprint similarity (value/
// quality/moat/safety/growth pillar distance), not sector matching. Only
// renders when the backend has enough pillar-snapshot coverage to be
// meaningful (grows as the nightly Top Picks batch touches more tickers).
function SimilarBusinesses({ ticker }) {
  const [result, setResult] = useState(null);

  useEffect(() => {
    let alive = true;
    fetchSimilar(ticker).then(d => { if (alive) setResult(d); }).catch(() => {});
    return () => { alive = false; };
  }, [ticker]);

  if (!result?.available || !result.similar?.length) return null;

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }} className="glass-panel" style={{ padding: 16 }}>
      <div style={{ fontSize: 11, letterSpacing: "0.1em", color: "var(--ink-4)", marginBottom: 4 }}>
        BUSINESSES LIKE THIS ONE
      </div>
      <div style={{ fontSize: 11, color: "var(--ink-5)", marginBottom: 12 }}>
        Matched by fundamentals (value, quality, moat, safety, growth) — not sector tag.
        Cross-sector matches only, so this surfaces names the sector-peer table above won't show.
      </div>
      {result.similar.map((s, i) => (
        <div key={i} style={{ display: "flex", alignItems: "center", gap: 10, padding: "7px 0",
          borderBottom: i < result.similar.length - 1 ? "1px solid var(--line)" : "none" }}>
          <span className="mono" style={{ fontWeight: 600, color: "var(--ink-2)", minWidth: 100 }}>
            {s.ticker.replace(".NS", "").replace(".BO", "")}
          </span>
          <span style={{ fontSize: 11, color: "var(--ink-4)", flex: 1 }}>{s.company_name}</span>
          <span style={{ fontSize: 10, color: "var(--ink-5)" }}>{s.sector}</span>
        </div>
      ))}
    </motion.div>
  );
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function fmtMcap(v) {
  if (v == null) return "—";
  const cr = v / 1e7;
  if (cr >= 100000) return `₹${(cr / 100000).toFixed(1)}L Cr`;
  if (cr >= 1000) return `₹${(cr / 1000).toFixed(1)}K Cr`;
  return `₹${Math.round(cr).toLocaleString("en-IN")} Cr`;
}

function fmtVal(val, suffix = "") {
  if (val == null) return "—";
  return `${val}${suffix}`;
}

function RankBadge({ rank, total }) {
  if (rank == null || total == null) return null;
  const pct = rank / total;
  const color = pct <= 0.33 ? "var(--up)" : pct <= 0.66 ? "#f59e0b" : "var(--down)";
  return (
    <span title={`Ranked #${rank} of ${total}`} style={{
      fontSize: 9, fontWeight: 700, color, fontFamily: "var(--mono)",
      background: `color-mix(in srgb, ${color} 12%, transparent)`,
      border: `1px solid color-mix(in srgb, ${color} 30%, transparent)`,
      borderRadius: 999, padding: "1px 5px", flexShrink: 0, whiteSpace: "nowrap",
    }}>
      #{rank}/{total}
    </span>
  );
}

// ─── Metrics config ───────────────────────────────────────────────────────────

const ALL_METRICS = [
  { key: "pe",              label: "Trailing P/E",  suffix: "x",  higherBetter: false, group: "Valuation" },
  { key: "forward_pe",      label: "Fwd P/E",       suffix: "x",  higherBetter: false, group: "Valuation" },
  { key: "pb",              label: "P/B",            suffix: "x",  higherBetter: false, group: "Valuation" },
  { key: "ev_ebitda",       label: "EV/EBITDA",     suffix: "x",  higherBetter: false, group: "Valuation" },
  { key: "roe",             label: "ROE",            suffix: "%",  higherBetter: true,  group: "Quality"   },
  { key: "op_margin",       label: "Op. Margin",    suffix: "%",  higherBetter: true,  group: "Quality"   },
  { key: "revenue_growth",  label: "Rev. Growth",   suffix: "%",  higherBetter: true,  group: "Growth"    },
  { key: "earnings_growth", label: "EPS Growth",    suffix: "%",  higherBetter: true,  group: "Growth"    },
  { key: "debt_equity",     label: "D/E",            suffix: "x",  higherBetter: false, group: "Risk"      },
];

const DEFAULT_TABLE_COLS = new Set(["pe", "forward_pe", "pb", "roe", "op_margin", "revenue_growth", "earnings_growth", "debt_equity"]);
const DEFAULT_BAR_METRICS = ["pe", "roe", "op_margin", "revenue_growth", "pb"];

// ─── Sector Summary Card ──────────────────────────────────────────────────────

function VsSectorBar({ label, vsVal }) {
  if (vsVal == null) return null;
  const isPositive = vsVal >= 0;
  const barPct = Math.min(Math.abs(vsVal), 60);

  return (
    <div style={{ display: "grid", gridTemplateColumns: "100px 1fr 90px", alignItems: "center", gap: 10 }}>
      <div style={{ fontSize: 11, color: "var(--ink-4)", textAlign: "right" }}>{label}</div>
      <div style={{ position: "relative", height: 6, background: "var(--line)", borderRadius: 3 }}>
        <div style={{
          position: "absolute",
          left: isPositive ? "50%" : `${50 - barPct / 2}%`,
          width: `${barPct / 2}%`,
          height: "100%",
          background: isPositive ? "var(--up)" : "var(--down)",
          borderRadius: 3,
          transition: "all 0.35s ease",
        }} />
        <div style={{ position: "absolute", left: "50%", top: -2, width: 1, height: 10,
          background: "var(--ink-4)", transform: "translateX(-50%)" }} />
      </div>
      <div style={{ fontSize: 11, fontFamily: "var(--mono)",
        color: isPositive ? "var(--up)" : "var(--down)", whiteSpace: "nowrap" }}>
        {isPositive ? "+" : ""}{vsVal.toFixed(1)}% vs med
      </div>
    </div>
  );
}

function SectorSummaryCard({ subject, sectorMedians, vsMedian, ranks, total, sector, industry, barMetrics, onConfigureBar }) {
  const avgPercentile = Object.entries(ranks)
    .filter(([, r]) => r != null)
    .reduce((acc, [, r], _, arr) => acc + r / total / arr.length, 0);

  const overallLabel = !avgPercentile ? null
    : avgPercentile <= 0.33 ? { text: "Top tier in sector", color: "var(--up)" }
    : avgPercentile <= 0.66 ? { text: "Mid-tier in sector", color: "#f59e0b" }
    : { text: "Below sector median", color: "var(--down)" };

  const barItems = ALL_METRICS.filter(m => barMetrics.includes(m.key));

  return (
    <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.22 }}
      className="glass-panel" style={{ padding: 16 }}>
      <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", marginBottom: 14, gap: 12 }}>
        <div>
          <div className="eyebrow" style={{ marginBottom: 4 }}>Sector Standing</div>
          <div style={{ fontSize: 12, color: "var(--ink-4)" }}>{sector} / {industry} · {total} companies</div>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          {overallLabel && (
            <div style={{ padding: "5px 12px", borderRadius: 999,
              background: `color-mix(in srgb, ${overallLabel.color} 12%, transparent)`,
              border: `1px solid color-mix(in srgb, ${overallLabel.color} 30%, transparent)`,
              fontSize: 11, fontWeight: 700, color: overallLabel.color, whiteSpace: "nowrap" }}>
              {overallLabel.text}
            </div>
          )}
          <button onClick={onConfigureBar} title="Customise metrics" style={{
            display: "flex", alignItems: "center", gap: 4, padding: "5px 10px", borderRadius: 999,
            border: "1px solid var(--line)", background: "transparent", color: "var(--ink-4)",
            fontSize: 11, cursor: "pointer",
          }}>
            <SlidersHorizontal size={11} /> Customise
          </button>
        </div>
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        {barItems.map(m => (
          <VsSectorBar key={m.key} label={m.label} vsVal={vsMedian[m.key]} />
        ))}
      </div>

      <div style={{ marginTop: 14, padding: "8px 12px", background: "var(--bg-elev)",
        borderRadius: "var(--radius)", border: "1px solid var(--line)",
        display: "flex", gap: 20, flexWrap: "wrap", alignItems: "center" }}>
        <span style={{ fontSize: 10, color: "var(--ink-4)", fontWeight: 600, textTransform: "uppercase",
          letterSpacing: "0.06em" }}>Sector median</span>
        {barItems.map(m => sectorMedians[m.key] != null && (
          <div key={m.key} style={{ fontSize: 11 }}>
            <span style={{ color: "var(--ink-4)" }}>{m.label} </span>
            <span className="mono" style={{ color: "var(--ink-3)" }}>{sectorMedians[m.key]}{m.suffix}</span>
          </div>
        ))}
      </div>
    </motion.div>
  );
}

// ─── Customise panel ──────────────────────────────────────────────────────────

function CustomisePanel({ barMetrics, setBarMetrics, tableCols, setTableCols, onClose }) {
  const groups = [...new Set(ALL_METRICS.map(m => m.group))];

  return (
    <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.18 }}
      className="glass-panel"
      style={{ padding: 16, border: "1px solid var(--cyan)", borderRadius: "var(--radius)" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 14 }}>
        <span style={{ fontSize: 12, fontWeight: 600, color: "var(--ink)" }}>Customise view</span>
        <button onClick={onClose} style={{ background: "none", border: "none", color: "var(--ink-4)",
          cursor: "pointer", display: "flex" }}><X size={14} /></button>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
        {/* Bar chart metrics */}
        <div>
          <div style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase",
            letterSpacing: "0.06em", marginBottom: 10 }}>Divergence bars (pick up to 6)</div>
          {groups.map(g => (
            <div key={g} style={{ marginBottom: 10 }}>
              <div style={{ fontSize: 10, color: "var(--ink-4)", marginBottom: 4 }}>{g}</div>
              <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                {ALL_METRICS.filter(m => m.group === g).map(m => {
                  const on = barMetrics.includes(m.key);
                  const disabled = !on && barMetrics.length >= 6;
                  return (
                    <label key={m.key} style={{ display: "flex", alignItems: "center", gap: 8,
                      opacity: disabled ? 0.4 : 1, cursor: disabled ? "not-allowed" : "pointer" }}>
                      <input type="checkbox" checked={on} disabled={disabled}
                        onChange={() => setBarMetrics(prev =>
                          on ? prev.filter(k => k !== m.key) : [...prev, m.key]
                        )}
                        style={{ accentColor: "var(--cyan)", width: 13, height: 13 }} />
                      <span style={{ fontSize: 12, color: "var(--ink-3)" }}>{m.label}</span>
                    </label>
                  );
                })}
              </div>
            </div>
          ))}
        </div>

        {/* Table columns */}
        <div>
          <div style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase",
            letterSpacing: "0.06em", marginBottom: 10 }}>Table columns</div>
          {groups.map(g => (
            <div key={g} style={{ marginBottom: 10 }}>
              <div style={{ fontSize: 10, color: "var(--ink-4)", marginBottom: 4 }}>{g}</div>
              <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                {ALL_METRICS.filter(m => m.group === g).map(m => {
                  const on = tableCols.has(m.key);
                  return (
                    <label key={m.key} style={{ display: "flex", alignItems: "center", gap: 8, cursor: "pointer" }}>
                      <input type="checkbox" checked={on}
                        onChange={() => setTableCols(prev => {
                          const next = new Set(prev);
                          on ? next.delete(m.key) : next.add(m.key);
                          return next;
                        })}
                        style={{ accentColor: "var(--cyan)", width: 13, height: 13 }} />
                      <span style={{ fontSize: 12, color: "var(--ink-3)" }}>{m.label}</span>
                    </label>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </div>
    </motion.div>
  );
}

// ─── Table ────────────────────────────────────────────────────────────────────

function cellColor(val, allVals, higherBetter) {
  if (val == null) return "var(--ink-4)";
  const valid = allVals.filter(v => v != null);
  if (valid.length < 2) return "var(--ink-2)";
  const sorted = [...valid].sort((a, b) => higherBetter ? b - a : a - b);
  if (val === sorted[0]) return "var(--up)";
  if (val === sorted[sorted.length - 1]) return "var(--down)";
  return "var(--ink-3)";
}

function SortIcon({ active, direction }) {
  if (!active) return <span style={{ opacity: 0.2, fontSize: 10 }}>↕</span>;
  return direction === "asc" ? <ChevronUp size={11} /> : <ChevronDown size={11} />;
}

function ComparisonTable({ subject, peers, ranks, total, sortKey, sortDir, onSort, tableCols }) {
  const visibleMetrics = ALL_METRICS.filter(m => tableCols.has(m.key));
  const allRows = [{ ...subject, _isSubject: true }, ...peers];
  const allValsMap = useMemo(() => {
    const map = {};
    for (const m of visibleMetrics) {
      map[m.key] = allRows.map(r => r[m.key]);
    }
    return map;
  }, [peers, visibleMetrics]);

  return (
    <div style={{ overflowX: "auto" }}>
      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
        <thead>
          <tr>
            <th style={{ textAlign: "left", padding: "7px 12px", color: "var(--ink-4)", fontWeight: 500,
              borderBottom: "1px solid var(--line)", whiteSpace: "nowrap", minWidth: 150,
              position: "sticky", left: 0, background: "var(--card-bg)", zIndex: 2 }}>
              Company
            </th>
            <th onClick={() => onSort("market_cap")} style={{ textAlign: "right", padding: "7px 10px",
              color: sortKey === "market_cap" ? "var(--ink)" : "var(--ink-4)", fontWeight: 500,
              borderBottom: "1px solid var(--line)", whiteSpace: "nowrap", cursor: "pointer", userSelect: "none" }}>
              Mkt Cap <SortIcon active={sortKey === "market_cap"} direction={sortDir} />
            </th>
            {visibleMetrics.map(m => (
              <th key={m.key} onClick={() => onSort(m.key)} style={{
                textAlign: "right", padding: "7px 10px",
                color: sortKey === m.key ? "var(--ink)" : "var(--ink-4)",
                fontWeight: 500, borderBottom: "1px solid var(--line)", whiteSpace: "nowrap",
                cursor: "pointer", userSelect: "none",
              }}>
                {m.label} <SortIcon active={sortKey === m.key} direction={sortDir} />
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {allRows.map(row => {
            const isSubject = row._isSubject;
            return (
              <tr key={row.ticker} style={{
                background: isSubject ? "rgba(100,200,255,0.05)" : "transparent",
                borderBottom: "1px solid var(--line)",
              }}>
                <td style={{ padding: "8px 12px", whiteSpace: "nowrap", position: "sticky", left: 0,
                  background: isSubject ? "rgba(100,200,255,0.05)" : "var(--card-bg)", zIndex: 1 }}>
                  <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
                    <span style={{ fontSize: 12, fontWeight: isSubject ? 700 : 500,
                      color: isSubject ? "var(--cyan)" : "var(--ink-2)" }}>{row.name}</span>
                    <span style={{ fontSize: 10, color: "var(--ink-4)", fontFamily: "var(--mono)" }}>
                      {row.ticker.replace(/\.(NS|BO)$/, "")}
                    </span>
                  </div>
                </td>
                <td style={{ padding: "8px 10px", textAlign: "right", fontFamily: "var(--mono)",
                  color: "var(--ink-3)", fontSize: 11 }}>{fmtMcap(row.market_cap)}</td>
                {visibleMetrics.map(m => {
                  const val = row[m.key];
                  const color = cellColor(val, allValsMap[m.key], m.higherBetter);
                  return (
                    <td key={m.key} style={{ padding: "8px 10px", textAlign: "right",
                      fontFamily: "var(--mono)", color: isSubject ? color : "var(--ink-3)",
                      fontWeight: isSubject ? 600 : 400 }}>
                      {fmtVal(val, m.suffix)}
                      {isSubject && ranks[m.key] != null && (
                        <span style={{ marginLeft: 5 }}>
                          <RankBadge rank={ranks[m.key]} total={total} />
                        </span>
                      )}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

// ─── Main ─────────────────────────────────────────────────────────────────────

const LIMIT_OPTIONS = [5, 10, 15, 20, "All"];

export default function Peers({ data }) {
  const [peerData, setPeerData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [limit, setLimit] = useState(10);
  const [sortKey, setSortKey] = useState("market_cap");
  const [sortDir, setSortDir] = useState("desc");
  const [showCustomise, setShowCustomise] = useState(false);
  const [barMetrics, setBarMetrics] = useState(DEFAULT_BAR_METRICS);
  const [tableCols, setTableCols] = useState(DEFAULT_TABLE_COLS);

  const load = useCallback(async (signal) => {
    setLoading(true);
    setError(null);
    try {
      const result = await fetchPeers(data.ticker);
      if (!signal?.aborted) setPeerData(result);
    } catch (e) {
      if (!signal?.aborted) setError(e.message || "Failed to load peer comparison");
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [data.ticker]);

  useEffect(() => {
    const ctrl = new AbortController();
    load(ctrl.signal);
    return () => ctrl.abort();
  }, [load]);

  function handleSort(key) {
    if (sortKey === key) {
      setSortDir(d => d === "asc" ? "desc" : "asc");
    } else {
      setSortKey(key);
      const m = ALL_METRICS.find(m => m.key === key);
      setSortDir(m ? (m.higherBetter ? "desc" : "asc") : "desc");
    }
  }

  const displayedPeers = useMemo(() => {
    if (!peerData) return [];
    const sorted = [...peerData.peers].sort((a, b) => {
      const av = a[sortKey] ?? (sortDir === "asc" ? Infinity : -Infinity);
      const bv = b[sortKey] ?? (sortDir === "asc" ? Infinity : -Infinity);
      return sortDir === "asc" ? av - bv : bv - av;
    });
    return limit === "All" ? sorted : sorted.slice(0, limit);
  }, [peerData, sortKey, sortDir, limit]);

  if (loading) {
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        <div style={{ height: 180, background: "var(--panel-2)", borderRadius: "var(--radius)",
          animation: "shimmer 1s ease infinite alternate" }} />
        {[1,2,3,4,5].map(i => (
          <div key={i} style={{ height: 44, background: "var(--panel-2)", borderRadius: "var(--radius)",
            animation: "shimmer 1s ease infinite alternate", opacity: 1 - i * 0.15 }} />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 8,
        padding: 40, color: "var(--ink-4)", fontSize: 13 }}>
        <AlertTriangle size={20} style={{ color: "var(--down)" }} />
        <span>{error}</span>
        <button onClick={load} style={{ marginTop: 8, padding: "6px 14px", borderRadius: 999,
          border: "1px solid var(--line)", background: "transparent", color: "var(--ink-3)",
          fontSize: 12, cursor: "pointer" }}>Retry</button>
      </div>
    );
  }

  if (!peerData) return null;

  const { subject, peers, ranks, total_in_group, sector, industry, sector_medians, vs_sector } = peerData;

  if (peers.length === 0) {
    const reason = peerData.no_peers_reason;
    return (
      <div style={{ padding: 32, textAlign: "center", color: "var(--ink-4)", fontSize: 13,
        background: "var(--panel-2)", borderRadius: "var(--radius)", border: "1px solid var(--line)" }}>
        <div style={{ marginBottom: 8, color: "var(--ink-3)", fontWeight: 500 }}>
          No peer data available for <strong>{sector} / {industry}</strong>
        </div>
        {reason && <div style={{ fontSize: 11, color: "var(--ink-4)" }}>{reason}</div>}
        <div style={{ fontSize: 11, color: "var(--ink-4)", marginTop: 6 }}>
          This sector will be added to the curated peer map in the next update.
        </div>
      </div>
    );
  }

  const effectiveLimit = limit === "All" ? peers.length : limit;
  const atMax = effectiveLimit >= peers.length;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {/* Header bar */}
      <motion.div initial={{ opacity: 0, y: -4 }} animate={{ opacity: 1, y: 0 }}
        style={{ display: "flex", alignItems: "center", justifyContent: "space-between",
          padding: "10px 14px", background: "var(--bg-elev)", border: "1px solid var(--line)",
          borderRadius: "var(--radius)", gap: 12, flexWrap: "wrap" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Users size={14} style={{ color: "var(--cyan)" }} />
          <span style={{ fontSize: 12, color: "var(--ink-3)" }}>
            <span style={{ color: "var(--ink)", fontWeight: 600 }}>{subject.name}</span>
            {" vs "}
            <span style={{ color: "var(--ink-4)" }}>{peers.length} sector peers</span>
            {" · "}
            <span style={{ color: "var(--ink-4)" }}>{sector} / {industry}</span>
          </span>
        </div>
        <button onClick={load} style={{ background: "none", border: "none", color: "var(--ink-4)",
          cursor: "pointer", display: "flex", alignItems: "center", gap: 4, fontSize: 11 }}>
          <RefreshCw size={12} /> Refresh
        </button>
      </motion.div>

      {/* Sector standing card */}
      <SectorSummaryCard
        subject={subject}
        sectorMedians={sector_medians}
        vsMedian={vs_sector}
        ranks={ranks}
        total={total_in_group}
        sector={sector}
        industry={industry}
        barMetrics={barMetrics}
        onConfigureBar={() => setShowCustomise(v => !v)}
      />

      {/* Customise panel (animated) */}
      <AnimatePresence>
        {showCustomise && (
          <CustomisePanel
            barMetrics={barMetrics}
            setBarMetrics={setBarMetrics}
            tableCols={tableCols}
            setTableCols={setTableCols}
            onClose={() => setShowCustomise(false)}
          />
        )}
      </AnimatePresence>

      {/* Table controls */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
        <span className="eyebrow">Full Comparison Table</span>
        <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
          <span style={{ fontSize: 11, color: "var(--ink-4)" }}>Show</span>
          {LIMIT_OPTIONS.map(opt => {
            // Disable a limit that can't show anything new — e.g. "10" when the
            // sector only has 5 peers. Makes it obvious the button isn't broken,
            // there just aren't more companies. "All" and 5 stay enabled.
            const availablePeers = peerData?.peers?.length ?? 0;
            const redundant = opt !== "All" && opt !== 5 && opt > availablePeers;
            return (
              <button key={opt} onClick={() => !redundant && setLimit(opt)} disabled={redundant} style={{
                padding: "3px 10px", borderRadius: 999, fontSize: 11, cursor: redundant ? "not-allowed" : "pointer",
                border: `1px solid ${limit === opt ? "var(--cyan)" : "var(--line)"}`,
                background: limit === opt ? "rgba(100,200,255,0.1)" : "transparent",
                color: redundant ? "var(--ink-5, #3a3a3a)" : limit === opt ? "var(--cyan)" : "var(--ink-4)",
                opacity: redundant ? 0.4 : 1,
                fontWeight: limit === opt ? 600 : 400,
              }} title={redundant ? `Only ${availablePeers} peers in this sector` : undefined}>{opt}</button>
            );
          })}
          <span style={{ fontSize: 11, color: atMax ? "var(--ink-4)" : "var(--amber, #f59e0b)" }}>
            · showing {displayedPeers.length + 1} of {total_in_group}
            {!atMax && <span style={{ color: "#f59e0b" }}> (only {total_in_group} in sector)</span>}
          </span>
        </div>
      </div>

      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25 }} className="glass-panel" style={{ padding: 0, overflow: "hidden" }}>
        <ComparisonTable
          subject={subject}
          peers={displayedPeers}
          ranks={ranks}
          total={total_in_group}
          sortKey={sortKey}
          sortDir={sortDir}
          onSort={handleSort}
          tableCols={tableCols}
        />
        <div style={{ padding: "8px 16px", fontSize: 10, color: "var(--ink-4)",
          borderTop: "1px solid var(--line)", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 4 }}>
          <span>Green = best in group · Red = worst · Rank badge shows subject's position</span>
          <span>Mkt cap filter 0.1× – 10× subject · Source: NSE via yfinance</span>
        </div>
      </motion.div>

      <SimilarBusinesses ticker={data.ticker} />
    </div>
  );
}
