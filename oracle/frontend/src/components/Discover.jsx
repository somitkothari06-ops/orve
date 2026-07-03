/**
 * Discover tab — filter + rank the analysed universe by ORVE Score.
 * Lets the user answer "which stocks should I even look at?" rather
 * than only "is this specific stock good?"
 */
import { useEffect, useState, useCallback } from "react";
import { Search, SlidersHorizontal, Brain, TrendingUp, TrendingDown, Minus, ChevronRight } from "lucide-react";
import { motion, AnimatePresence } from "./motion";
import { screenerSearch } from "../api";
import { fmtNum, fmtPct } from "../format";

const VERDICT_COLOR = {
  BUY:   { fg: "var(--up)",   bg: "rgba(34,197,94,0.10)",   border: "rgba(34,197,94,0.30)"   },
  WATCH: { fg: "var(--warn)", bg: "rgba(251,191,36,0.10)",  border: "rgba(251,191,36,0.30)"  },
  AVOID: { fg: "var(--down)", bg: "rgba(239,68,68,0.10)",   border: "rgba(239,68,68,0.30)"   },
};

function ScoreBadge({ score }) {
  if (score == null) return <span style={{ color: "var(--ink-5)" }}>—</span>;
  const color = score >= 70 ? "var(--up)" : score >= 50 ? "var(--warn)" : "var(--down)";
  return <span className="mono" style={{ fontWeight: 700, color, fontSize: 15 }}>{Math.round(score)}</span>;
}

function VerdictChip({ verdict }) {
  const c = VERDICT_COLOR[verdict] || VERDICT_COLOR.WATCH;
  return (
    <span style={{
      padding: "2px 8px", borderRadius: 99, fontSize: 10, fontWeight: 700,
      letterSpacing: "0.1em", color: c.fg, background: c.bg, border: `1px solid ${c.border}`,
    }}>{verdict}</span>
  );
}

function FilterRow({ label, children }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
      <div style={{ fontSize: 10, letterSpacing: "0.08em", color: "var(--ink-4)" }}>{label}</div>
      {children}
    </div>
  );
}

function Select({ value, onChange, options, placeholder }) {
  return (
    <select
      value={value || ""}
      onChange={(e) => onChange(e.target.value || null)}
      style={{
        background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 6,
        color: "var(--ink-2)", fontSize: 12, padding: "5px 8px", outline: "none", cursor: "pointer",
      }}
    >
      <option value="">{placeholder || "Any"}</option>
      {options.map((o) => (
        <option key={typeof o === "string" ? o : o.value} value={typeof o === "string" ? o : o.value}>
          {typeof o === "string" ? o : o.label}
        </option>
      ))}
    </select>
  );
}

function NumInput({ value, onChange, placeholder, min, max, step = 1 }) {
  return (
    <input
      type="number"
      value={value ?? ""}
      onChange={(e) => onChange(e.target.value === "" ? null : Number(e.target.value))}
      placeholder={placeholder}
      min={min}
      max={max}
      step={step}
      style={{
        background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 6,
        color: "var(--ink-2)", fontSize: 12, padding: "5px 8px", outline: "none", width: "100%",
      }}
    />
  );
}

const SORT_OPTIONS = [
  { value: "orve_score", label: "ORVE Score" },
  { value: "upside_pct", label: "Upside %" },
  { value: "moat_score", label: "Moat Score" },
  { value: "value_score", label: "Value Score" },
  { value: "safety_score", label: "Safety Score" },
  { value: "roe", label: "ROE %" },
  { value: "roce", label: "ROCE %" },
];

export default function Discover({ onSelectTicker }) {
  const [filters, setFilters] = useState({});
  const [sortBy, setSortBy] = useState("orve_score");
  const [sortDir, setSortDir] = useState("desc");
  const [results, setResults] = useState(null);
  const [sectors, setSectors] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [showFilters, setShowFilters] = useState(false);

  const runSearch = useCallback(async (f = filters, sb = sortBy, sd = sortDir) => {
    setLoading(true);
    setError(null);
    try {
      const params = { sort_by: sb, sort_dir: sd, limit: 100 };
      if (f.verdict) params.verdict = f.verdict;
      if (f.sector) params.sector = f.sector;
      if (f.min_score != null) params.min_score = f.min_score;
      if (f.max_score != null) params.max_score = f.max_score;
      if (f.min_upside != null) params.min_upside = f.min_upside;
      if (f.max_de != null) params.max_de = f.max_de;
      if (f.min_roe != null) params.min_roe = f.min_roe;
      if (f.min_roce != null) params.min_roce = f.min_roce;
      const data = await screenerSearch(params);
      setResults(data);
      if (data.sectors?.length) setSectors(data.sectors);
    } catch (e) {
      setError(e?.message || "Screener unavailable");
      setResults(null);
    } finally {
      setLoading(false);
    }
  }, [filters, sortBy, sortDir]);

  // Run on first mount
  useEffect(() => { runSearch(); }, []); // eslint-disable-line

  const set = (key, val) => {
    const next = { ...filters, [key]: val };
    if (val == null) delete next[key];
    setFilters(next);
    runSearch(next, sortBy, sortDir);
  };

  const setSort = (sb) => {
    const sd = sb === sortBy && sortDir === "desc" ? "asc" : "desc";
    setSortBy(sb);
    setSortDir(sd);
    runSearch(filters, sb, sd);
  };

  const stocks = results?.stocks || [];
  const total = results?.total ?? 0;
  const hasResults = stocks.length > 0;
  const hasUniverse = results !== null;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>

      {/* ── Header ─────────────────────────────────────────────────── */}
      <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8, flex: 1 }}>
          <Brain size={16} style={{ color: "var(--accent)" }} />
          <span style={{ fontSize: 13, color: "var(--ink-2)", fontWeight: 600 }}>
            Stock Discovery
          </span>
          {hasUniverse && (
            <span style={{ fontSize: 11, color: "var(--ink-4)" }}>
              {total} stocks{Object.keys(filters).length > 0 ? " (filtered)" : " in universe"}
            </span>
          )}
        </div>
        <button
          onClick={() => setShowFilters(!showFilters)}
          style={{
            display: "flex", alignItems: "center", gap: 6, background: "var(--surface)",
            border: "1px solid var(--line)", borderRadius: 6, padding: "6px 12px",
            color: "var(--ink-3)", fontSize: 12, cursor: "pointer",
          }}
        >
          <SlidersHorizontal size={12} />
          Filters {Object.keys(filters).length > 0 ? `(${Object.keys(filters).length})` : ""}
        </button>
        <Select
          value={sortBy}
          onChange={(v) => setSort(v || "orve_score")}
          options={SORT_OPTIONS}
          placeholder="Sort by…"
        />
      </div>

      {/* ── Quick verdict pills ─────────────────────────────────────── */}
      <div style={{ display: "flex", gap: 8 }}>
        {["BUY", "WATCH", "AVOID"].map((v) => {
          const c = VERDICT_COLOR[v];
          const active = filters.verdict === v;
          return (
            <button
              key={v}
              onClick={() => set("verdict", active ? null : v)}
              style={{
                padding: "5px 14px", borderRadius: 99, fontSize: 11, fontWeight: 700,
                letterSpacing: "0.1em", cursor: "pointer",
                color: c.fg,
                background: active ? c.bg : "transparent",
                border: `1px solid ${active ? c.border : "var(--line)"}`,
                transition: "all 0.15s",
              }}
            >
              {v}
            </button>
          );
        })}
        {Object.keys(filters).length > 0 && (
          <button
            onClick={() => { setFilters({}); runSearch({}, sortBy, sortDir); }}
            style={{ padding: "5px 12px", borderRadius: 99, fontSize: 11, color: "var(--ink-4)",
              background: "transparent", border: "1px solid var(--line)", cursor: "pointer" }}
          >
            Clear all
          </button>
        )}
      </div>

      {/* ── Expanded filters ────────────────────────────────────────── */}
      <AnimatePresence>
        {showFilters && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            style={{ overflow: "hidden" }}
          >
            <div style={{
              display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(140px, 1fr))",
              gap: 12, padding: "14px 16px", background: "var(--surface)",
              border: "1px solid var(--line)", borderRadius: 8,
            }}>
              <FilterRow label="SECTOR">
                <Select value={filters.sector} onChange={(v) => set("sector", v)}
                  options={sectors} placeholder="All sectors" />
              </FilterRow>
              <FilterRow label="MIN SCORE">
                <NumInput value={filters.min_score} onChange={(v) => set("min_score", v)} placeholder="e.g. 60" min={0} max={100} />
              </FilterRow>
              <FilterRow label="MAX SCORE">
                <NumInput value={filters.max_score} onChange={(v) => set("max_score", v)} placeholder="e.g. 100" min={0} max={100} />
              </FilterRow>
              <FilterRow label="MIN UPSIDE %">
                <NumInput value={filters.min_upside} onChange={(v) => set("min_upside", v)} placeholder="e.g. 20" step={5} />
              </FilterRow>
              <FilterRow label="MAX D/E">
                <NumInput value={filters.max_de} onChange={(v) => set("max_de", v)} placeholder="e.g. 1.0" step={0.1} />
              </FilterRow>
              <FilterRow label="MIN ROE %">
                <NumInput value={filters.min_roe} onChange={(v) => set("min_roe", v)} placeholder="e.g. 15" step={5} />
              </FilterRow>
              <FilterRow label="MIN ROCE %">
                <NumInput value={filters.min_roce} onChange={(v) => set("min_roce", v)} placeholder="e.g. 15" step={5} />
              </FilterRow>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── Empty / loading states ──────────────────────────────────── */}
      {loading && (
        <div style={{ padding: 24, textAlign: "center", color: "var(--ink-4)", fontSize: 13 }}>
          Searching universe…
        </div>
      )}

      {!loading && error && (
        <div style={{ padding: 24, color: "var(--warn)", fontSize: 13 }}>
          {error}
          {error.includes("unavailable") && (
            <div style={{ marginTop: 8, fontSize: 11.5, color: "var(--ink-4)", lineHeight: 1.6 }}>
              The screener reads from VEDA's analysed universe. Run a batch analysis in the VEDA tab first
              to populate it, then come back here.
            </div>
          )}
        </div>
      )}

      {!loading && !error && hasUniverse && !hasResults && (
        <div style={{ padding: 32, textAlign: "center", color: "var(--ink-4)", fontSize: 13 }}>
          {Object.keys(filters).length > 0
            ? "No stocks match these filters — try loosening the criteria."
            : "No scored stocks in the universe yet. Run a VEDA batch analysis first."}
        </div>
      )}

      {/* ── Results table ───────────────────────────────────────────── */}
      {!loading && hasResults && (
        <div style={{ background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 8, overflow: "hidden" }}>
          {/* Table header */}
          <div style={{
            display: "grid",
            gridTemplateColumns: "minmax(130px,1fr) 52px 70px 52px 52px 52px 52px 52px 32px",
            padding: "8px 16px", borderBottom: "1px solid var(--line)",
            fontSize: 10, letterSpacing: "0.08em", color: "var(--ink-4)",
          }}>
            <span>COMPANY</span>
            <span style={{ textAlign: "right", cursor: "pointer" }} onClick={() => setSort("orve_score")}>SCORE {sortBy === "orve_score" ? (sortDir === "desc" ? "↓" : "↑") : ""}</span>
            <span style={{ textAlign: "center" }}>VERDICT</span>
            <span style={{ textAlign: "right", cursor: "pointer" }} onClick={() => setSort("upside_pct")}>UPSIDE {sortBy === "upside_pct" ? (sortDir === "desc" ? "↓" : "↑") : ""}</span>
            <span style={{ textAlign: "right", cursor: "pointer" }} onClick={() => setSort("roe")}>ROE {sortBy === "roe" ? (sortDir === "desc" ? "↓" : "↑") : ""}</span>
            <span style={{ textAlign: "right", cursor: "pointer" }} onClick={() => setSort("roce")}>ROCE {sortBy === "roce" ? (sortDir === "desc" ? "↓" : "↑") : ""}</span>
            <span style={{ textAlign: "right", cursor: "pointer" }} onClick={() => setSort("moat_score")}>MOAT {sortBy === "moat_score" ? (sortDir === "desc" ? "↓" : "↑") : ""}</span>
            <span style={{ textAlign: "right" }}>D/E</span>
            <span />
          </div>

          {/* Rows */}
          {stocks.map((s, i) => (
            <motion.div
              key={s.ticker}
              initial={{ opacity: 0, x: -6 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.18, delay: Math.min(i * 0.03, 0.3) }}
              onClick={() => onSelectTicker?.(s.ticker)}
              style={{
                display: "grid",
                gridTemplateColumns: "minmax(130px,1fr) 52px 70px 52px 52px 52px 52px 52px 32px",
                padding: "10px 16px", borderBottom: "1px solid var(--line)",
                cursor: "pointer", transition: "background 0.1s",
                alignItems: "center",
              }}
              whileHover={{ backgroundColor: "var(--bg-elev)" }}
            >
              <div>
                <div style={{ fontSize: 12.5, fontWeight: 600, color: "var(--ink-2)" }}>{s.company_name || s.ticker}</div>
                <div style={{ fontSize: 10, color: "var(--ink-4)", marginTop: 1 }}>
                  <span className="mono">{s.ticker}</span>
                  {s.sector && <> · {s.sector}</>}
                </div>
                {s.green_flags?.length > 0 && (
                  <div style={{ fontSize: 10, color: "var(--up)", marginTop: 2, lineHeight: 1.4 }}>
                    ✓ {s.green_flags[0]}
                  </div>
                )}
                {s.red_flags?.length > 0 && (
                  <div style={{ fontSize: 10, color: "var(--down)", marginTop: 2, lineHeight: 1.4 }}>
                    ⚠ {s.red_flags[0]}
                  </div>
                )}
              </div>
              <div style={{ textAlign: "right" }}>
                <ScoreBadge score={s.orve_score} />
              </div>
              <div style={{ textAlign: "center" }}>
                <VerdictChip verdict={s.verdict} />
              </div>
              <div className="mono" style={{ textAlign: "right", fontSize: 12,
                color: s.upside_pct == null ? "var(--ink-5)" : s.upside_pct >= 0 ? "var(--up)" : "var(--down)" }}>
                {s.upside_pct != null ? `${s.upside_pct >= 0 ? "+" : ""}${fmtNum(s.upside_pct, 0)}%` : "—"}
              </div>
              <div className="mono" style={{ textAlign: "right", fontSize: 12, color: "var(--ink-3)" }}>
                {s.roe != null ? `${fmtNum(s.roe, 0)}%` : "—"}
              </div>
              <div className="mono" style={{ textAlign: "right", fontSize: 12, color: "var(--ink-3)" }}>
                {s.roce != null ? `${fmtNum(s.roce, 0)}%` : "—"}
              </div>
              <div className="mono" style={{ textAlign: "right", fontSize: 12,
                color: s.moat_score == null ? "var(--ink-5)" : s.moat_score >= 70 ? "var(--up)" : s.moat_score >= 50 ? "var(--warn)" : "var(--down)" }}>
                {s.moat_score != null ? Math.round(s.moat_score) : "—"}
              </div>
              <div className="mono" style={{ textAlign: "right", fontSize: 12, color: "var(--ink-3)" }}>
                {s.de_ratio != null ? fmtNum(s.de_ratio, 1) : "—"}
              </div>
              <ChevronRight size={12} style={{ color: "var(--ink-5)", justifySelf: "end" }} />
            </motion.div>
          ))}
        </div>
      )}

      {!loading && hasResults && (
        <div style={{ fontSize: 11, color: "var(--ink-5)", padding: "0 4px", lineHeight: 1.6 }}>
          Click any row to analyse that stock. Data from the last VEDA batch run — scores update when you re-run the batch.
        </div>
      )}
    </div>
  );
}
