import { useEffect, useState, useCallback, useMemo, useRef } from "react";
import {
  Filter, Download, TrendingUp, TrendingDown, Search, RefreshCw,
  BarChart3, Grid3x3, ChevronLeft, ChevronRight, Layers, X,
} from "lucide-react";
import { motion, AnimatePresence } from "../motion";
import {
  vedaGetRanking, vedaGetUniverse, vedaRemoveFromUniverse,
  vedaTriggerBatchAnalysis, vedaBatchStatus,
} from "../../api";
import { fmtNum, fmtPct } from "../../format";

const PAGE_SIZE = 25;
const LS_KEY = "oracle_ranking_runid";
const LS_SORT_KEY = "oracle_ranking_sort";

const GATE_META = {
  "Simple business model":        { label: "BIZ",   hint: "Understandable single/multi-segment business" },
  "Profit uptrend (positive FCF)": { label: "FCF+",  hint: "Positive free cash flow" },
  "Profit uptrend (positive PAT)": { label: "PAT+",  hint: "Positive profit after tax" },
  "Profit uptrend":                { label: "PROF",  hint: "Positive PAT or FCF" },
  "TTM PE vs sector range":        { label: "PE",    hint: "Trailing P/E within reasonable range" },
  "Futuristic sector":             { label: "FUTR",  hint: "Company in a high-growth industry" },
  "Institutional / promoter interest": { label: "INST", hint: "Liquid + signals not bearish" },
  "Special situation / MoS":       { label: "MOS",   hint: "Clears 40% margin-of-safety" },
  "Forward catalysts / upside":    { label: "CAT",   hint: "Upside to fair value" },
};

function gateMeta(name) {
  return GATE_META[name] ?? { label: name.slice(0, 4).toUpperCase(), hint: name };
}

export default function RankingTable({ userId, runId: externalRunId, onSelectTicker, sectorFilter: externalSectorFilter } = {}) {
  const [stocks, setStocks] = useState([]);
  const [runId, setRunId] = useState(externalRunId ?? localStorage.getItem(LS_KEY));
  const [sortBy, setSortBy] = useState(() => {
    try { return JSON.parse(localStorage.getItem(LS_SORT_KEY))?.[0] ?? "screen_score"; }
    catch { return "screen_score"; }
  });
  const [sortDir, setSortDir] = useState(() => {
    try { return JSON.parse(localStorage.getItem(LS_SORT_KEY))?.[1] ?? "desc"; }
    catch { return "desc"; }
  });
  const [loading, setLoading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [runStatus, setRunStatus] = useState(null);
  const [sectorFilter, setSectorFilter] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [universe, setUniverse] = useState([]);
  const [page, setPage] = useState(0);

  const sectors = useMemo(() =>
    [...new Set(stocks.map((s) => s.sector).filter(Boolean))].sort(),
  [stocks]);

  const loadRanking = useCallback(async () => {
    if (!runId) return;
    setLoading(true);
    try {
      const data = await vedaGetRanking(runId, sortBy, sortDir, null, sectorFilter || undefined);
      setStocks(data.stocks ?? []);
    } catch {
      setStocks([]);
    }
    setLoading(false);
  }, [runId, sortBy, sortDir, sectorFilter]);

  const loadUniverse = useCallback(async () => {
    try {
      setUniverse(await vedaGetUniverse(userId));
    } catch {
      setUniverse([]);
    }
  }, [userId]);

  useEffect(() => { loadUniverse(); }, [loadUniverse]);
  useEffect(() => { loadRanking(); }, [loadRanking]);
  useEffect(() => { setPage(0); }, [sortBy, sortDir, sectorFilter, searchQuery]);

  // Sync runId to localStorage and re-load ranking when external runId changes
  useEffect(() => {
    if (externalRunId && externalRunId !== runId) {
      setRunId(externalRunId);
    }
  }, [externalRunId]);

  useEffect(() => {
    if (runId) localStorage.setItem(LS_KEY, runId);
  }, [runId]);

  useEffect(() => {
    if (externalSectorFilter !== undefined) setSectorFilter(externalSectorFilter);
  }, [externalSectorFilter]);

  async function handleRemoveFromUniverse(ticker) {
    try {
      await vedaRemoveFromUniverse(ticker, userId);
      await loadUniverse();
    } catch { /* best-effort */ }
  }

  async function runBatch() {
    setAnalyzing(true);
    try {
      const { run_id } = await vedaTriggerBatchAnalysis(userId);
      setRunId(run_id);
      const poll = setInterval(async () => {
        try {
          const status = await vedaBatchStatus(run_id);
          setRunStatus(status);
          if (status.status === "done") {
            clearInterval(poll);
            setAnalyzing(false);
            setRunStatus(null);
            await Promise.all([loadRanking(), loadUniverse()]);
          }
        } catch {
          clearInterval(poll);
          setAnalyzing(false);
        }
      }, 1500);
    } catch {
      setAnalyzing(false);
    }
  }

  function toggleSort(col) {
    let newDir = "desc";
    let newBy = col;
    if (sortBy === col) {
      newDir = sortDir === "desc" ? "asc" : "desc";
      newBy = sortBy;
    }
    setSortBy(newBy);
    setSortDir(newDir);
    localStorage.setItem(LS_SORT_KEY, JSON.stringify([newBy, newDir]));
  }

  const sortArrow = (col) => {
    if (sortBy !== col) return "";
    return sortDir === "desc" ? " ▾" : " ▴";
  };

  // Filter by search query
  const filtered = useMemo(() => {
    if (!searchQuery) return stocks;
    const q = searchQuery.toLowerCase();
    return stocks.filter(
      (s) => s.ticker?.toLowerCase().includes(q) || s.company_name?.toLowerCase().includes(q),
    );
  }, [stocks, searchQuery]);

  const totalPages = Math.ceil(filtered.length / PAGE_SIZE) || 1;
  const paged = filtered.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);
  const from = page * PAGE_SIZE + 1;
  const to = Math.min((page + 1) * PAGE_SIZE, filtered.length);

  // Universe skew data: bin screen scores
  const skewBins = useMemo(() => {
    const bins = [];
    const scores = filtered.map((s) => s.screen_score ?? 50).filter((v) => v != null);
    if (scores.length === 0) return [];
    const min = 0, max = 100;
    const step = 10;
    for (let lo = min; lo < max; lo += step) {
      const hi = lo + step;
      const count = scores.filter((v) => v >= lo && v < hi).length;
      bins.push({ range: `${lo}–${hi}`, count, pct: count / scores.length });
    }
    return bins;
  }, [filtered]);

  const maxBinCount = Math.max(...skewBins.map((b) => b.count), 1);

  // Heatmap: sector → average screen score
  const heatmap = useMemo(() => {
    const map = {};
    filtered.forEach((s) => {
      const sec = s.sector ?? "Other";
      if (!map[sec]) map[sec] = { count: 0, totalScore: 0, totalUpside: 0 };
      map[sec].count += 1;
      map[sec].totalScore += s.screen_score ?? 50;
      map[sec].totalUpside += s.upside_pct ?? 0;
    });
    return Object.entries(map).map(([sector, d]) => ({
      sector,
      count: d.count,
      avgScore: d.totalScore / d.count,
      avgUpside: d.totalUpside / d.count,
    }));
  }, [filtered]);

  const maxHeatScore = Math.max(...heatmap.map((h) => h.avgScore), 1);

  // Hero metrics
  const medianScore = useMemo(() => {
    const scores = filtered.map((s) => s.screen_score).filter((v) => v != null).sort((a, b) => a - b);
    if (scores.length === 0) return null;
    const mid = Math.floor(scores.length / 2);
    return scores.length % 2 ? scores[mid] : (scores[mid - 1] + scores[mid]) / 2;
  }, [filtered]);

  const isEmptyUniverse = universe.length === 0 && !loading;
  const needsAnalysis = stocks.length === 0 && universe.length > 0 && !loading && !analyzing;

  // Auto-run batch if last analysis is >12h stale
  const autoBatchTriggered = useRef(false);
  useEffect(() => {
    if (autoBatchTriggered.current || analyzing || !runId || stocks.length === 0) return;
    const m = runId.match(/run_(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})/);
    if (!m) return;
    const then = new Date(+m[1], +m[2]-1, +m[3], +m[4], +m[5], +m[6]);
    const hours = (Date.now() - then.getTime()) / 3600000;
    if (hours > 12) {
      autoBatchTriggered.current = true;
      runBatch();
    }
  }, [runId, stocks.length]);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>

      {/* ── Hero metrics row ── */}
      <div style={{
        display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 12,
        gridTemplateRows: "auto",
      }}>
        <div className="glass-panel" style={{ padding: "18px 20px" }}>
          <div className="eyebrow" style={{ marginBottom: 4 }}>Universe Coverage</div>
          <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
            <span className="mono" style={{ fontSize: 28, fontWeight: 600, color: "var(--ink)" }}>
              {fmtNum(universe.length, 0)}
            </span>
            <span style={{ fontSize: 12, color: "var(--ink-4)" }}>stocks</span>
          </div>
        </div>

        <div className="glass-panel" style={{ padding: "18px 20px" }}>
          <div className="eyebrow" style={{ marginBottom: 4 }}>Median Screen Score</div>
          <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
            <span className="mono" style={{ fontSize: 28, fontWeight: 600, color: "var(--ink)" }}>
              {medianScore != null ? fmtNum(medianScore, 1) : "—"}
            </span>
            <span style={{ fontSize: 12, color: "var(--ink-4)" }}>/ 100</span>
          </div>
        </div>

        <div className="glass-panel" style={{ padding: "18px 20px" }}>
          <div className="eyebrow" style={{ marginBottom: 4 }}>Sector Dispersion</div>
          <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
            <span className="mono" style={{ fontSize: 28, fontWeight: 600, color: "var(--ink-3)" }}>
              {heatmap.length > 0
                ? fmtPct(
                    Math.sqrt(
                      heatmap.reduce((s, h) => s + (h.avgUpside - heatmap.reduce((a, hh) => a + hh.avgUpside, 0) / heatmap.length) ** 2, 0) /
                        heatmap.length,
                    ),
                    1,
                  )
                : "—"}
            </span>
            <span style={{ fontSize: 12, color: "var(--ink-4)" }}>σ (sector)</span>
          </div>
        </div>

      </div>

      {/* ── Toolbar ── */}
      <div style={{
        display: "flex", alignItems: "center", justifyContent: "space-between",
        flexWrap: "wrap", gap: 10,
      }}>
        <div className="veda-toolbar">
          <button className="veda-btn" onClick={runBatch} disabled={analyzing || universe.length === 0}>
            {analyzing ? (
              <><RefreshCw size={14} className="spin" style={{ animation: "spin 1s linear infinite" }} /> Analyzing…</>
            ) : (
              <><Layers size={14} /> Run Batch</>
            )}
          </button>

          <select
            value={sectorFilter}
            onChange={(e) => setSectorFilter(e.target.value)}
            style={{
              padding: "6px 10px", border: "1px solid var(--line-strong)", borderRadius: 6,
              background: "var(--card-bg)", color: "var(--ink)", fontSize: 12,
            }}
          >
            <option value="">All Sectors</option>
            {sectors.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>

          <div style={{
            display: "flex", alignItems: "center", gap: 6,
            padding: "4px 10px", border: "1px solid var(--line-strong)", borderRadius: 6,
            background: "var(--card-bg)",
          }}>
            <Search size={13} style={{ color: "var(--ink-4)", flexShrink: 0 }} />
            <input
              type="text"
              placeholder="Search ticker..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              style={{
                border: 0, outline: 0, background: "transparent", color: "var(--ink)",
                fontSize: 12, fontFamily: "var(--mono)", width: 120,
              }}
            />
          </div>
        </div>

        {runId && !analyzing && (
          <span className="mono" style={{ fontSize: 9, color: "var(--ink-4)" }}>
            {(() => {
              const m = runId.match(/run_(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})/);
              if (!m) return "";
              const then = new Date(+m[1], +m[2]-1, +m[3], +m[4], +m[5], +m[6]);
              const hours = (Date.now() - then.getTime()) / 3600000;
              return `Last batch: ${hours < 1 ? "<1h" : hours < 24 ? `${Math.round(hours)}h` : `${Math.round(hours / 24)}d`} ago`;
            })()}
          </span>
        )}
        {analyzing && (
          <span style={{ fontSize: 10, color: "var(--warn)", display: "flex", alignItems: "center", gap: 4 }}>
            <RefreshCw size={10} style={{ animation: "spin 1s linear infinite" }} />
            Analysing…
          </span>
        )}
        <div style={{ display: "flex", gap: 6 }}>
          <button className="veda-btn" style={{ fontSize: 11 }} title="Export CSV" onClick={() => {
            const headers = ["Rank", "Ticker", "Company", "Sector", "Score", "Upside %", "YTD %", "Valuation", "Gates"];
            const rows = filtered.map((s, i) => [
              i + 1,
              s.ticker ?? "",
              `"${(s.company_name ?? "").replace(/"/g, '""')}"`,
              s.sector ?? "",
              s.screen_score ?? "",
              s.upside_pct != null ? s.upside_pct.toFixed(1) : "",
              s.ytd_return != null ? s.ytd_return.toFixed(1) : "",
              (s.valuation_band ?? s.band) != null ? String(s.valuation_band ?? s.band) : "",
              (s.sovrenn?.checks ?? []).map((c) => c.name).join("; "),
            ]);
            const csv = [headers.join(","), ...rows.map(r => r.join(","))].join("\n");
            const blob = new Blob([csv], { type: "text/csv" });
            const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "ranking.csv"; a.click();
            URL.revokeObjectURL(a.href);
          }}>
            <Download size={13} /> Export
          </button>
        </div>
      </div>

      {/* ── Analysis progress ── */}
      <AnimatePresence>
        {analyzing && runStatus && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            style={{
              overflow: "hidden", borderRadius: "var(--radius)",
              border: "1px solid var(--line)", background: "var(--panel)",
            }}
          >
            <div style={{ padding: "10px 16px" }}>
              <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 6 }}>
                <span style={{ fontSize: 11, color: "var(--ink-4)" }}>Batch Analysis</span>
                <span className="mono" style={{ fontSize: 11, color: "var(--ink-3)" }}>
                  {runStatus.done ?? 0} / {runStatus.total ?? 0}
                  {runStatus.current ? ` — ${runStatus.current}` : ""}
                </span>
              </div>
              <div style={{ height: 4, background: "var(--panel-2)", borderRadius: 999, overflow: "hidden" }}>
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${((runStatus.done ?? 0) / (runStatus.total ?? 1)) * 100}%` }}
                  style={{ height: "100%", background: "var(--up)", borderRadius: 999 }}
                />
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── Empty states ── */}
      {isEmptyUniverse && (
        <div className="veda-empty">
          <Layers size={24} />
          <span>Universe is empty. Add stocks via the search bar to begin ranking.</span>
        </div>
      )}

      {needsAnalysis && (
        <div className="veda-empty">
          <TrendingUp size={24} />
          <span style={{ marginBottom: 8 }}>No analysis data yet.</span>
          <button className="veda-btn" onClick={runBatch}>
            <Layers size={14} /> Run Batch Analysis
          </button>
        </div>
      )}

      {loading && (
        <div className="veda-empty">
          <RefreshCw size={20} className="spin" style={{ animation: "spin 1s linear infinite" }} />
          <span>Loading ranking…</span>
        </div>
      )}

      {/* ── Ranking Table ── */}
      <AnimatePresence>
        {paged.length > 0 && (
          <motion.div
            key="ranking-table"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            style={{ display: "flex", flexDirection: "column", gap: 8 }}
          >
            {/* Quality gate legend */}
            <div style={{ display: "flex", flexDirection: "column", gap: 4, padding: "4px 2px", fontSize: 9, color: "var(--ink-4)" }}>
              <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                <span style={{ fontWeight: 600 }}>Quality Gates (Sovrenn 7-point):</span>
                {Object.entries(GATE_META).map(([name, g]) => (
                  <span key={name} title={name} style={{ cursor: "help" }}>
                    <span style={{ color: "var(--ink-2)", fontWeight: 600 }}>{g.label}</span> — {g.hint}
                  </span>
                ))}
              </div>
            </div>
            <div style={{
              overflowX: "auto", borderRadius: "var(--radius)",
              border: "1px solid var(--line)",
            }}>
              <table className="veda-table">
                <thead>
                  <tr>
                    <th style={{ width: 48, textAlign: "center" }}>Rank</th>
                    <th onClick={() => toggleSort("ticker")} className="sortable" style={{ cursor: "pointer" }}>
                      Ticker{sortArrow("ticker")}
                    </th>
                    <th>Quality Gates</th>
                    <th onClick={() => toggleSort("screen_score")} className="sortable" style={{ cursor: "pointer" }}>
                      Screen Score{sortArrow("screen_score")}
                    </th>
                    <th>Valuation Band</th>
                    <th onClick={() => toggleSort("ytd_return")} className="sortable" style={{ cursor: "pointer" }}>
                      YTD %{sortArrow("ytd_return")}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {paged.map((s, i) => {
                    const rank = page * PAGE_SIZE + i + 1;
                    const checks = s.sovrenn?.checks ?? [];
                    const ytd = s.ytd_return ?? s.ytd ?? null;
                    const band = s.valuation_band ?? 50;

                    // Normalize band to 0-100 for progress bar
                    const bandPct = typeof band === "number"
                      ? Math.min(Math.max(band, 0), 100)
                      : typeof band === "string"
                        ? band === "undervalued" ? 20 : band === "fair" ? 50 : 80
                        : 50;

                    const bandLabel = typeof band === "number"
                      ? bandPct <= 33 ? "Undervalued" : bandPct <= 67 ? "Fair" : "Overvalued"
                      : typeof band === "string"
                        ? band.charAt(0).toUpperCase() + band.slice(1)
                        : "—";

                    const bandColor = bandPct <= 33 ? "var(--up)" : bandPct <= 67 ? "var(--ink-3)" : "var(--down)";

                    return (
                      <motion.tr
                        key={s.ticker}
                        initial={{ opacity: 0, y: 8 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: i * 0.025, duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
                        onClick={() => onSelectTicker?.(s.ticker)}
                        style={{ cursor: onSelectTicker ? "pointer" : "default" }}
                      >
                        {/* Rank */}
                        <td style={{ textAlign: "center", fontFamily: "var(--mono)", fontSize: 11, color: "var(--ink-4)" }}>
                          {rank}
                        </td>

                        {/* Ticker */}
                        <td>
                          <div className="ticker-cell">
                            <div className="ticker-box">{s.ticker?.slice(0, 3).toUpperCase() ?? "?"}</div>
                            <div>
                              <div style={{ fontWeight: 600, fontSize: 13, lineHeight: 1.3 }}>{s.ticker}</div>
                              {s.company_name && (
                                <div style={{ fontSize: 10, color: "var(--ink-4)", lineHeight: 1.3, maxWidth: 160, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                                  {s.company_name}
                                </div>
                              )}
                              {s.analyzed_at && (
                                <div style={{ fontSize: 9, color: "var(--ink-4)", marginTop: 1 }}>
                                  {(() => {
                                    const hours = (Date.now() - new Date(s.analyzed_at).getTime()) / 3600000;
                                    return hours < 1 ? "<1h ago" : hours < 24 ? `${Math.round(hours)}h ago` : `${Math.round(hours / 24)}d ago`;
                                  })()}
                                </div>
                              )}
                            </div>
                            <button
                              onClick={(e) => { e.stopPropagation(); handleRemoveFromUniverse(s.ticker); }}
                              title="Remove from universe"
                              style={{
                                marginLeft: "auto", border: "none", background: "transparent",
                                color: "var(--ink-4)", cursor: "pointer", padding: "2px 4px",
                                borderRadius: 4, opacity: 0, transition: "opacity 0.15s",
                              }}
                              className="remove-btn"
                            >
                              <X size={11} />
                            </button>
                          </div>
                        </td>

                        {/* Quality Gates — labeled pills from sovrenn screen checks */}
                        <td>
                          <div style={{ display: "flex", gap: 2, flexWrap: "wrap", alignItems: "center" }}>
                            {checks.length === 0 && (
                              <span style={{ fontSize: 10, color: "var(--ink-4)" }}>—</span>
                            )}
                            {checks.map((c, ci) => {
                              const meta = gateMeta(c.name);
                              const passed = c.result === "pass";
                              const na = c.result === "n_a";
                              const color = passed ? "var(--up)" : na ? "var(--ink-4)" : "var(--down)";
                              const bg = passed ? "rgba(71,226,102,0.12)" : na ? "rgba(255,255,255,0.03)" : "rgba(255,180,171,0.12)";
                              return (
                                <span
                                  key={ci}
                                  title={`${meta.hint}: ${c.detail}`}
                                  style={{
                                    fontSize: 9, fontWeight: 600, padding: "1px 5px",
                                    borderRadius: 4, background: bg, color,
                                    border: `1px solid ${color}33`,
                                    whiteSpace: "nowrap",
                                  }}
                                >
                                  {meta.label}
                                </span>
                              );
                            })}
                            {checks.length > 0 && (
                              <span style={{ fontSize: 9, color: "var(--ink-4)", marginLeft: 2 }}>
                                {checks.filter(c => c.result === "pass").length}/{checks.filter(c => c.result !== "n_a").length}
                              </span>
                            )}
                          </div>
                        </td>

                        {/* Screen Score */}
                        <td>
                          <span className="mono" style={{
                            fontSize: 18, fontWeight: 700,
                            color: s.screen_score >= 70 ? "var(--up)" : s.screen_score >= 40 ? "var(--ink)" : "var(--ink-4)",
                            lineHeight: 1,
                          }}>
                            {s.screen_score != null ? fmtNum(s.screen_score, 0) : "—"}
                          </span>
                        </td>

                        {/* Valuation Band */}
                        <td>
                          <div style={{ display: "flex", flexDirection: "column", gap: 4, minWidth: 100 }}>
                            <div style={{ height: 4, background: "var(--panel-2)", borderRadius: 999, overflow: "hidden" }}>
                              <div style={{
                                width: `${bandPct}%`, height: "100%",
                                background: `linear-gradient(90deg, var(--up), ${bandColor})`,
                                borderRadius: 999, transition: "width 0.4s ease",
                              }} />
                            </div>
                            <span style={{ fontSize: 10, color: bandColor, fontFamily: "var(--mono)", fontWeight: 600 }}>
                              {bandLabel}
                            </span>
                          </div>
                        </td>

                        {/* YTD % */}
                        <td>
                          {ytd != null ? (
                            <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
                              {ytd >= 0
                                ? <TrendingUp size={13} style={{ color: "var(--up)", flexShrink: 0 }} />
                                : <TrendingDown size={13} style={{ color: "var(--down)", flexShrink: 0 }} />
                              }
                              <span className="mono" style={{ fontWeight: 600, color: ytd >= 0 ? "var(--up)" : "var(--down)" }}>
                                {ytd >= 0 ? "+" : ""}{ytd.toFixed(1)}%
                              </span>
                            </div>
                          ) : (
                            <span style={{ fontSize: 11, color: "var(--ink-4)" }}>—</span>
                          )}
                        </td>
                      </motion.tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {/* ── Pagination ── */}
            <div style={{
              display: "flex", alignItems: "center", justifyContent: "space-between",
              padding: "8px 4px",
            }}>
              <span className="mono" style={{ fontSize: 11, color: "var(--ink-4)" }}>
                {from}–{to} of {fmtNum(filtered.length, 0)} results
              </span>
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <button
                  className="veda-btn"
                  disabled={page === 0}
                  onClick={() => setPage((p) => p - 1)}
                  style={{ padding: "4px 10px" }}
                >
                  <ChevronLeft size={14} />
                </button>
                <span className="mono" style={{ fontSize: 11, color: "var(--ink-4)", minWidth: 40, textAlign: "center" }}>
                  {page + 1} / {totalPages}
                </span>
                <button
                  className="veda-btn"
                  disabled={page >= totalPages - 1}
                  onClick={() => setPage((p) => p + 1)}
                  style={{ padding: "4px 10px" }}
                >
                  <ChevronRight size={14} />
                </button>
              </div>
            </div>

            {/* ── Bottom Charts Row ── */}
            <div style={{
              display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16,
              marginTop: 8,
            }}>
              {/* Universe Skew */}
              <div className="glass-panel" style={{ padding: 18 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 14 }}>
                  <BarChart3 size={14} style={{ color: "var(--ink-4)" }} />
                  <span className="eyebrow">Universe Skew — Screen Score Distribution</span>
                </div>
                {skewBins.length === 0 ? (
                  <div style={{ padding: "20px 0", textAlign: "center", color: "var(--ink-4)", fontSize: 11 }}>
                    No data
                  </div>
                ) : (
                  <div style={{ display: "flex", alignItems: "flex-end", gap: 4, height: 120 }}>
                    {skewBins.map((bin) => (
                      <div
                        key={bin.range}
                        style={{
                          flex: 1, display: "flex", flexDirection: "column",
                          alignItems: "center", justifyContent: "flex-end",
                          height: "100%",
                        }}
                      >
                        <motion.div
                          initial={{ height: 0 }}
                          animate={{ height: `${(bin.count / maxBinCount) * 100}%` }}
                          transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
                          style={{
                            width: "70%", maxWidth: 28,
                            background: `linear-gradient(180deg, var(--up), rgba(71,226,102,0.3))`,
                            borderRadius: "3px 3px 0 0",
                          }}
                        />
                        <span style={{
                          fontSize: 9, color: "var(--ink-4)", marginTop: 4,
                          fontFamily: "var(--mono)",
                        }}>
                          {bin.range}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Volatility Map */}
              <div className="glass-panel" style={{ padding: 18 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 14 }}>
                  <Grid3x3 size={14} style={{ color: "var(--ink-4)" }} />
                  <span className="eyebrow">Volatility Map — Sector Heat</span>
                </div>
                {heatmap.length === 0 ? (
                  <div style={{ padding: "20px 0", textAlign: "center", color: "var(--ink-4)", fontSize: 11 }}>
                    No data
                  </div>
                ) : (
                  <div style={{
                    display: "grid",
                    gridTemplateColumns: `repeat(${Math.min(heatmap.length, 4)}, 1fr)`,
                    gap: 6,
                  }}>
                    {heatmap.map((h) => {
                      const intensity = h.avgScore / maxHeatScore;
                      const r = Math.round(20 + intensity * 50);
                      const g = Math.round(27 + intensity * 60);
                      const b = Math.round(27 + intensity * 50);
                      return (
                        <div
                          key={h.sector}
                          style={{
                            padding: "10px 8px",
                            borderRadius: 6,
                            background: `rgb(${r}, ${g}, ${b})`,
                            border: `1px solid rgba(255,255,255,${0.03 + intensity * 0.06})`,
                          }}
                          title={`${h.sector} — Score: ${h.avgScore.toFixed(1)}`}
                        >
                          <div style={{ fontSize: 9, color: "rgba(255,255,255,0.6)", marginBottom: 2, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                            {h.sector}
                          </div>
                          <div className="mono" style={{ fontSize: 13, fontWeight: 600, color: "var(--ink)" }}>
                            {h.avgScore.toFixed(0)}
                          </div>
                          <div style={{ fontSize: 9, color: h.avgUpside >= 0 ? "var(--up)" : "var(--down)", fontFamily: "var(--mono)" }}>
                            {h.avgUpside >= 0 ? "+" : ""}{h.avgUpside.toFixed(1)}%
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
