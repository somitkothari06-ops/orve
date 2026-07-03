import { useEffect, useState } from "react";
import { TrendingUp, TrendingDown, Download, Filter, Verified, FileText, Info, Gift, Scissors, ChevronDown, ChevronUp, Sparkles, Users, Layers, PieChart, TrendingDown as TrendDown, ArrowUpDown, RefreshCw } from "lucide-react";
import { motion, AnimatePresence } from "./motion";
import { fmtNum, fmtPct } from "../format";
import { getCorporateActions, getBusinessSummary, getShareholding, getBulkDeals } from "../api";

const MISSING = "—";

function fmtMoney(n, currency = "₹") {
  if (n === null || n === undefined) return MISSING;
  const abs = Math.abs(n);
  // 1 crore = 1e7 rupees; 1 lakh-crore = 1e5 crore = 1e12 rupees.
  if (abs >= 1e12) return `${currency}${(n / 1e12).toFixed(2)}L Cr`;  // e.g. ₹17.64L Cr
  if (abs >= 1e7) return `${currency}${(n / 1e7).toLocaleString("en-IN", { maximumFractionDigits: 0 })}Cr`;
  if (abs >= 1e5) return `${currency}${(n / 1e5).toFixed(1)}L`;
  return `${currency}${n.toLocaleString("en-IN")}`;
}

/** True when a value should render as the bare "no data" dash with no
 * prefix/suffix — i.e. it's null/undefined or already the em-dash placeholder.
 * Centralising this here kills the whole "—x" / "—%" bug class: no call site
 * can accidentally staple a unit onto a missing value. */
function isMissing(value) {
  return value === null || value === undefined || value === "" || value === MISSING;
}

function MetricCard({ label, value, prefix, suffix, tone, icon: Icon }) {
  const missing = isMissing(value);
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className="glass-panel"
      style={{ padding: 16, display: "flex", flexDirection: "column", gap: 4 }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 2 }}>
        {Icon && <Icon size={12} style={{ color: "var(--ink-4)" }} />}
        <span className="eyebrow" style={{ fontSize: 10, color: "var(--ink-4)" }}>{label}</span>
      </div>
      <span className="mono" style={{
        fontSize: 22, fontWeight: 500,
        color: missing ? "var(--ink-4)" : tone === "up" ? "var(--up)" : tone === "down" ? "var(--down)" : "var(--ink)",
      }}>
        {missing ? MISSING : <>{prefix}{value}{suffix}</>}
      </span>
    </motion.div>
  );
}

function ValueBar({ label, value, maxValue, suffix, color }) {
  const pct = maxValue > 0 ? Math.min(value / maxValue, 1) : 0;
  return (
    <div style={{ marginBottom: 4 }}>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, marginBottom: 3 }}>
        <span style={{ color: "var(--ink-3)" }}>{label}</span>
        <span className="mono" style={{ color: "var(--ink)" }}>{suffix}</span>
      </div>
      <div style={{ height: 4, background: "var(--panel-2)", borderRadius: 999, overflow: "hidden" }}>
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${pct * 100}%` }}
          transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
          style={{ height: "100%", background: color || "var(--ink)", borderRadius: 999 }}
        />
      </div>
    </div>
  );
}

// Colour palette for revenue driver chips — cycles through these
const CHIP_COLORS = [
  { bg: "rgba(99,179,237,0.12)", border: "rgba(99,179,237,0.35)", text: "#63b3ed" },
  { bg: "rgba(154,230,180,0.12)", border: "rgba(154,230,180,0.35)", text: "#9ae6b4" },
  { bg: "rgba(246,173,85,0.12)", border: "rgba(246,173,85,0.35)", text: "#f6ad55" },
  { bg: "rgba(183,148,246,0.12)", border: "rgba(183,148,246,0.35)", text: "#b794f6" },
  { bg: "rgba(252,129,129,0.12)", border: "rgba(252,129,129,0.35)", text: "#fc8181" },
];

function BusinessAtAGlance({ ticker, rawDescription, sector, industry }) {
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [showRaw, setShowRaw] = useState(false);

  useEffect(() => {
    setLoading(true);
    setSummary(null);
    getBusinessSummary(ticker)
      .then(setSummary)
      .catch(() => setSummary(null))
      .finally(() => setLoading(false));
  }, [ticker]);

  if (loading) return (
    <div style={{ marginTop: 12 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12 }}>
        <Sparkles size={13} style={{ color: "var(--ink-4)" }} />
        <span style={{ fontSize: 11, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em" }}>
          Business at a Glance
        </span>
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        {[1,2].map(i => (
          <div key={i} style={{ height: 14, borderRadius: 6, background: "var(--panel-2)", width: i === 1 ? "85%" : "60%", animation: "pulse 1.4s ease-in-out infinite" }} />
        ))}
        <div style={{ display: "flex", gap: 8, marginTop: 4 }}>
          {[1,2,3,4].map(i => (
            <div key={i} style={{ height: 26, width: 80, borderRadius: 999, background: "var(--panel-2)", animation: "pulse 1.4s ease-in-out infinite" }} />
          ))}
        </div>
      </div>
    </div>
  );

  if (!summary) {
    // Fallback to 2-sentence text if LLM fails
    const sentences = (rawDescription || "").match(/[^.!?]+[.!?]+/g) || [rawDescription];
    return (
      <p style={{ marginTop: 10, fontSize: 13, lineHeight: 1.7, color: "var(--ink-3)" }}>
        {sentences.slice(0, 2).join(" ").trim()}
      </p>
    );
  }

  return (
    <div style={{ marginTop: 12 }}>
      {/* Section label */}
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 10 }}>
        <Sparkles size={13} style={{ color: "var(--ink-4)" }} />
        <span style={{ fontSize: 11, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em" }}>
          Business at a Glance
        </span>
      </div>

      {/* Tagline */}
      <p style={{ fontSize: 15, fontWeight: 500, color: "var(--ink)", lineHeight: 1.5, margin: "0 0 14px 0" }}>
        {summary.tagline}
      </p>

      {/* Revenue drivers */}
      {summary.revenue_drivers?.length > 0 && (
        <div style={{ marginBottom: 14 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 8 }}>
            <Layers size={11} style={{ color: "var(--ink-4)" }} />
            <span style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em" }}>
              How they make money
            </span>
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            {summary.revenue_drivers.map((driver, i) => {
              const c = CHIP_COLORS[i % CHIP_COLORS.length];
              return (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, scale: 0.9 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ duration: 0.2, delay: i * 0.06 }}
                  title={driver.detail}
                  style={{
                    padding: "5px 12px", borderRadius: 999,
                    background: c.bg, border: `1px solid ${c.border}`,
                    fontSize: 12, fontWeight: 500, color: c.text,
                    cursor: "default",
                  }}
                >
                  {driver.label}
                </motion.div>
              );
            })}
          </div>
          {/* Show details below chips */}
          <div style={{ marginTop: 10, display: "flex", flexDirection: "column", gap: 4 }}>
            {summary.revenue_drivers.map((driver, i) => {
              const c = CHIP_COLORS[i % CHIP_COLORS.length];
              return (
                <div key={i} style={{ display: "flex", gap: 8, alignItems: "flex-start" }}>
                  <span style={{ fontSize: 11, fontWeight: 600, color: c.text, minWidth: 110 }}>{driver.label}</span>
                  <span style={{ fontSize: 11, color: "var(--ink-4)", lineHeight: 1.5 }}>{driver.detail}</span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Serves */}
      {summary.serves && (
        <div style={{ display: "flex", alignItems: "flex-start", gap: 8 }}>
          <Users size={11} style={{ color: "var(--ink-4)", marginTop: 2, flexShrink: 0 }} />
          <span style={{ fontSize: 11, color: "var(--ink-4)", lineHeight: 1.5 }}>
            <span style={{ color: "var(--ink-3)", fontWeight: 500 }}>Serves: </span>
            {summary.serves}
          </span>
        </div>
      )}

      {/* Raw description toggle */}
      {rawDescription && (
        <button
          onClick={() => setShowRaw(s => !s)}
          style={{
            marginTop: 12, display: "inline-flex", alignItems: "center", gap: 4,
            fontSize: 11, color: "var(--ink-4)", background: "none", border: "none",
            cursor: "pointer", padding: 0, textDecoration: "underline", textUnderlineOffset: 3,
          }}
        >
          {showRaw ? <><ChevronUp size={12} /> Hide full description</> : <><ChevronDown size={12} /> Read full description</>}
        </button>
      )}
      {showRaw && (
        <p style={{ marginTop: 8, fontSize: 12, lineHeight: 1.7, color: "var(--ink-4)" }}>
          {rawDescription}
        </p>
      )}
    </div>
  );
}

function CompanyProfile({ f, companyName, ticker }) {
  const hasMeta = f.sector || f.industry || f.long_business_summary;
  if (!hasMeta) return null;
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }}
      className="glass-panel"
      style={{ padding: "18px 20px" }}
    >
      <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 16, marginBottom: 12 }}>
        <div>
          <h2 className="serif" style={{ fontSize: 18, fontWeight: 500, color: "var(--ink)", margin: 0, letterSpacing: "-0.02em" }}>
            {companyName || ticker}
          </h2>
          <div style={{ display: "flex", gap: 8, marginTop: 6, flexWrap: "wrap" }}>
            {f.sector && (
              <span style={{ fontSize: 11, padding: "2px 8px", borderRadius: 999, background: "var(--panel-2)", color: "var(--ink-3)", border: "1px solid var(--line)" }}>
                {f.sector}
              </span>
            )}
            {f.industry && (
              <span style={{ fontSize: 11, padding: "2px 8px", borderRadius: 999, background: "var(--panel-2)", color: "var(--ink-4)", border: "1px solid var(--line)" }}>
                {f.industry}
              </span>
            )}
            {f.country && (
              <span style={{ fontSize: 11, color: "var(--ink-4)" }}>{f.city ? `${f.city}, ` : ""}{f.country}</span>
            )}
          </div>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 4, alignItems: "flex-end", flexShrink: 0 }}>
          {f.full_time_employees && (
            <span style={{ fontSize: 11, color: "var(--ink-4)" }}>
              <span className="mono" style={{ color: "var(--ink-3)" }}>{f.full_time_employees.toLocaleString("en-IN")}</span> employees
            </span>
          )}
          {f.website && (
            <a href={f.website} target="_blank" rel="noopener noreferrer" style={{ fontSize: 11, color: "var(--cyan)", textDecoration: "none", fontFamily: "monospace" }}>
              {f.website.replace(/^https?:\/\//, "").replace(/\/$/, "")}
            </a>
          )}
        </div>
      </div>
      {f.long_business_summary && (
        <BusinessAtAGlance
          ticker={ticker}
          rawDescription={f.long_business_summary}
          sector={f.sector}
          industry={f.industry}
        />
      )}
    </motion.div>
  );
}

function CorporateActions({ ticker, currentPrice }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getCorporateActions(ticker).then(setData).catch(() => setData(null)).finally(() => setLoading(false));
  }, [ticker]);

  if (loading) return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="glass-panel" style={{ padding: 16 }}>
      <div className="eyebrow" style={{ marginBottom: 14 }}>Corporate Actions</div>
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        {[80, 60].map((w, i) => (
          <div key={i} style={{ height: 40, borderRadius: 6, background: "var(--panel-2)", width: `${w}%`, animation: "pulse 1.4s ease-in-out infinite" }} />
        ))}
      </div>
    </motion.div>
  );
  if (!data || (data.dividends.length === 0 && data.splits.length === 0)) return null;

  const cur = data.currency === "INR" ? "₹" : data.currency;

  // Trailing twelve-month dividend yield
  let ttmYield = null;
  if (currentPrice != null && data.dividends.length > 0) {
    const oneYearAgo = new Date();
    oneYearAgo.setFullYear(oneYearAgo.getFullYear() - 1);
    const ttm = data.dividends.filter(d => new Date(d.date) >= oneYearAgo).reduce((s, d) => s + (d.amount || 0), 0);
    if (ttm > 0) ttmYield = (ttm / currentPrice) * 100;
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, delay: 0.25 }}
      className="glass-panel"
      style={{ padding: 16 }}
    >
      <div className="eyebrow" style={{ marginBottom: 14, display: "flex", alignItems: "center", gap: 10 }}>
        Corporate Actions
        {ttmYield != null && (
          <span className="mono" style={{ fontSize: 11, color: "var(--up)", fontWeight: 600 }}>
            TTM Yield {ttmYield.toFixed(2)}%
          </span>
        )}
      </div>

      {data.splits.length > 0 && (
        <div style={{ marginBottom: 16 }}>
          <div style={{ fontSize: 11, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 8, display: "flex", alignItems: "center", gap: 6 }}>
            <Gift size={12} /> Bonus & Splits
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {data.splits.map((s, i) => (
              <div key={i} style={{ display: "flex", justifyContent: "space-between", alignItems: "center",
                padding: "8px 12px", background: "var(--panel-2)", borderRadius: "var(--radius)",
                border: "1px solid var(--line)" }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <span style={{ fontSize: 11, padding: "1px 8px", borderRadius: 999,
                    background: "rgba(71,226,102,0.12)", border: "1px solid var(--up)",
                    color: "var(--up)", fontWeight: 600 }}>
                    BONUS
                  </span>
                  <span style={{ fontSize: 13, color: "var(--ink-2)" }}>{s.label}</span>
                </div>
                <span className="mono" style={{ fontSize: 12, color: "var(--ink-4)" }}>{s.date}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {data.dividends.length > 0 && (
        <div>
          <div style={{ fontSize: 11, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 8, display: "flex", alignItems: "center", gap: 6 }}>
            <TrendingUp size={12} /> Dividend History
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))", gap: 6 }}>
            {data.dividends.slice(0, 10).map((d, i) => (
              <div key={i} style={{ padding: "8px 10px", background: "var(--panel-2)", borderRadius: "var(--radius)",
                border: "1px solid var(--line)", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontSize: 11, color: "var(--ink-4)" }}>{d.date}</span>
                <span className="mono" style={{ fontSize: 13, color: "var(--up)", fontWeight: 600 }}>
                  {d.amount != null ? `${cur}${d.amount}` : (d.label || "—")}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </motion.div>
  );
}

// Colours for each ownership category — consistent across donut + trend lines
const HOLDER_COLORS = {
  Promoters: { fill: "#f6ad55", bg: "rgba(246,173,85,0.15)", border: "rgba(246,173,85,0.4)" },
  FIIs:      { fill: "#63b3ed", bg: "rgba(99,179,237,0.15)",  border: "rgba(99,179,237,0.4)" },
  DIIs:      { fill: "#9ae6b4", bg: "rgba(154,230,180,0.15)", border: "rgba(154,230,180,0.4)" },
  Public:    { fill: "#b794f6", bg: "rgba(183,148,246,0.15)", border: "rgba(183,148,246,0.4)" },
  Others:    { fill: "#718096", bg: "rgba(113,128,150,0.15)", border: "rgba(113,128,150,0.4)" },
};

const HOLDER_LABELS = {
  Promoters: "Promoters",
  FIIs: "Foreign Institutions (FIIs)",
  DIIs: "Indian Institutions (DIIs)",
  Public: "Public & Retail",
  Others: "Others",
};

// Simple SVG donut chart — no library needed
function DonutChart({ current }) {
  const entries = Object.entries(current).filter(([, v]) => v > 0);
  const total = entries.reduce((s, [, v]) => s + v, 0);
  const R = 54; const cx = 64; const cy = 64; const strokeW = 18;
  let cumAngle = -90; // start from top

  const arcs = entries.map(([key, val]) => {
    const pct = val / total;
    // Cap at 359.99° — a full 360° arc collapses to a point in SVG
    const angle = Math.min(pct * 360, 359.99);
    const startRad = (cumAngle * Math.PI) / 180;
    const endRad = ((cumAngle + angle) * Math.PI) / 180;
    const x1 = cx + R * Math.cos(startRad);
    const y1 = cy + R * Math.sin(startRad);
    const x2 = cx + R * Math.cos(endRad);
    const y2 = cy + R * Math.sin(endRad);
    const largeArc = angle > 180 ? 1 : 0;
    const path = `M ${x1} ${y1} A ${R} ${R} 0 ${largeArc} 1 ${x2} ${y2}`;
    cumAngle += angle;
    return { key, val, path, color: HOLDER_COLORS[key]?.fill || "#718096" };
  });

  return (
    <svg viewBox="0 0 128 128" style={{ width: 128, height: 128, flexShrink: 0 }}>
      {arcs.map(({ key, path, color }) => (
        <path key={key} d={path} fill="none" stroke={color} strokeWidth={strokeW} strokeLinecap="butt" />
      ))}
      <text x={cx} y={cy - 6} textAnchor="middle" style={{ fontSize: 11, fill: "var(--ink-4)", fontFamily: "inherit" }}>Total</text>
      <text x={cx} y={cy + 10} textAnchor="middle" style={{ fontSize: 14, fill: "var(--ink)", fontWeight: 600, fontFamily: "inherit" }}>100%</text>
    </svg>
  );
}

// Mini sparkline for one category's 12-quarter trend
function TrendSparkline({ series, color }) {
  if (!series || series.length < 2) return null;
  const vals = series.map(d => d.value);
  const min = Math.min(...vals); const max = Math.max(...vals);
  const range = max - min || 1;
  const W = 80; const H = 24;
  const pts = vals.map((v, i) => {
    const x = (i / (vals.length - 1)) * W;
    const y = H - ((v - min) / range) * H;
    return `${x},${y}`;
  }).join(" ");

  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: W, height: H }}>
      <polyline points={pts} fill="none" stroke={color} strokeWidth={1.5} strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  );
}

const HISTORY_PAGE_SIZE = 8;

function ShareholdingPattern({ ticker }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [showHistory, setShowHistory] = useState(false);
  const [histPage, setHistPage] = useState(0);

  useEffect(() => {
    setLoading(true);
    setData(null);
    setHistPage(0);
    const ctrl = new AbortController();
    getShareholding(ticker)
      .then(d => { if (!ctrl.signal.aborted) setData(d); })
      .catch(() => { if (!ctrl.signal.aborted) setData({ fetch_failed: true, fetch_failed_reason: "Could not load shareholding data." }); })
      .finally(() => { if (!ctrl.signal.aborted) setLoading(false); });
    return () => ctrl.abort();
  }, [ticker]);

  if (loading) return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="glass-panel" style={{ padding: 16 }}>
      <div className="eyebrow" style={{ marginBottom: 12 }}>Who Owns This Stock</div>
      <div style={{ display: "flex", gap: 16, alignItems: "center" }}>
        <div style={{ width: 128, height: 128, borderRadius: "50%", background: "var(--panel-2)", animation: "pulse 1.4s ease-in-out infinite" }} />
        <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 8 }}>
          {[90, 70, 80, 60].map(w => (
            <div key={w} style={{ height: 12, borderRadius: 6, background: "var(--panel-2)", width: `${w}%`, animation: "pulse 1.4s ease-in-out infinite" }} />
          ))}
        </div>
      </div>
    </motion.div>
  );

  if (!data || data.fetch_failed) return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="glass-panel" style={{ padding: 16 }}>
      <div className="eyebrow" style={{ marginBottom: 8 }}>Who Owns This Stock</div>
      <p style={{ fontSize: 12, color: "var(--ink-4)", margin: 0 }}>
        {data?.fetch_failed_reason || "Shareholding data unavailable for this stock."}
      </p>
    </motion.div>
  );

  const { current, history, qoq_change, latest_period } = data;
  const categories = Object.keys(current);

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }}
      className="glass-panel"
      style={{ padding: 16 }}
    >
      {/* Header */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
        <div className="eyebrow">Who Owns This Stock</div>
        {latest_period && (
          <span style={{ fontSize: 10, color: "var(--ink-4)", fontFamily: "monospace" }}>
            As of {latest_period}
          </span>
        )}
      </div>

      {/* Donut + breakdown */}
      <div style={{ display: "flex", gap: 20, alignItems: "center", flexWrap: "wrap" }}>
        <DonutChart current={current} />

        {/* Category rows */}
        <div style={{ flex: 1, minWidth: 200, display: "flex", flexDirection: "column", gap: 10 }}>
          {categories.map(cat => {
            const val = current[cat];
            const c = HOLDER_COLORS[cat] || HOLDER_COLORS.Others;
            const change = qoq_change?.[cat];
            const changeUp = change > 0;
            const changeDown = change < 0;
            const series = history?.[cat];

            return (
              <div key={cat}>
                {/* Label + value + change */}
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 4 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <div style={{ width: 10, height: 10, borderRadius: 2, background: c.fill, flexShrink: 0 }} />
                    <span style={{ fontSize: 12, color: "var(--ink-2)" }}>{HOLDER_LABELS[cat] || cat}</span>
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    {series && <TrendSparkline series={series} color={c.fill} />}
                    <span className="mono" style={{ fontSize: 13, fontWeight: 600, color: "var(--ink)" }}>{val}%</span>
                    {change !== undefined && change !== 0 && (
                      <span style={{
                        fontSize: 10, fontWeight: 600, fontFamily: "monospace",
                        color: changeUp ? "var(--up)" : changeDown ? "var(--down)" : "var(--ink-4)",
                        minWidth: 40, textAlign: "right",
                      }}>
                        {changeUp ? "▲" : "▼"} {Math.abs(change).toFixed(2)}%
                      </span>
                    )}
                  </div>
                </div>
                {/* Bar */}
                <div style={{ height: 4, background: "var(--panel-2)", borderRadius: 999, overflow: "hidden" }}>
                  <motion.div
                    initial={{ width: 0 }}
                    animate={{ width: `${val}%` }}
                    transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
                    style={{ height: "100%", background: c.fill, borderRadius: 999 }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Quarterly history table toggle */}
      {history && Object.keys(history).length > 0 && (
        <div style={{ marginTop: 16 }}>
          <button
            onClick={() => setShowHistory(s => !s)}
            style={{
              display: "inline-flex", alignItems: "center", gap: 4,
              fontSize: 11, color: "var(--ink-4)", background: "none", border: "none",
              cursor: "pointer", padding: 0, textDecoration: "underline", textUnderlineOffset: 3,
            }}
          >
            {showHistory ? <><ChevronUp size={12} /> Hide quarterly history</> : <><ChevronDown size={12} /> View quarterly history</>}
          </button>

          {showHistory && (
            <motion.div
              initial={{ opacity: 0, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              style={{ marginTop: 12, overflowX: "auto" }}
            >
              <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 11 }}>
                <thead>
                  <tr>
                    <td style={{ padding: "4px 8px", color: "var(--ink-4)", fontWeight: 600 }}>Category</td>
                    {(history[categories[0]] || []).map(d => (
                      <td key={d.period} style={{ padding: "4px 8px", color: "var(--ink-4)", textAlign: "right", fontFamily: "monospace", whiteSpace: "nowrap" }}>
                        {d.period}
                      </td>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {categories.map((cat, ri) => {
                    const c = HOLDER_COLORS[cat] || HOLDER_COLORS.Others;
                    const series = history[cat] || [];
                    return (
                      <tr key={cat} style={{ borderTop: "1px solid var(--line)" }}>
                        <td style={{ padding: "6px 8px", display: "flex", alignItems: "center", gap: 6 }}>
                          <div style={{ width: 8, height: 8, borderRadius: 2, background: c.fill }} />
                          <span style={{ color: "var(--ink-3)" }}>{cat}</span>
                        </td>
                        {series.map((d, ci) => {
                          const prev = series[ci - 1];
                          const diff = prev ? d.value - prev.value : null;
                          return (
                            <td key={d.period} style={{ padding: "6px 8px", textAlign: "right", fontFamily: "monospace" }}>
                              <span style={{ color: "var(--ink)" }}>{d.value}%</span>
                              {diff !== null && Math.abs(diff) >= 0.1 && (
                                <span style={{ fontSize: 9, marginLeft: 3, color: diff > 0 ? "var(--up)" : "var(--down)" }}>
                                  {diff > 0 ? "▲" : "▼"}{Math.abs(diff).toFixed(1)}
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
            </motion.div>
          )}
        </div>
      )}

      {/* Source note */}
      <div style={{ marginTop: 12, fontSize: 10, color: "var(--ink-4)" }}>
        Source: Screener.in · QoQ change vs previous quarter
      </div>
    </motion.div>
  );
}

// ── BulkDeals ───────────────────────────────────────────────────────────────
const DEALS_PAGE_SIZE = 10;

function BulkDeals({ ticker }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(0);

  useEffect(() => {
    setLoading(true);
    setData(null);
    setPage(0);
    const ctrl = new AbortController();
    getBulkDeals(ticker)
      .then(d => { if (!ctrl.signal.aborted) setData(d); })
      .catch(() => { if (!ctrl.signal.aborted) setData({ fetch_failed: true, deals: [] }); })
      .finally(() => { if (!ctrl.signal.aborted) setLoading(false); });
    return () => ctrl.abort();
  }, [ticker]);

  const sectionStyle = {
    padding: 16,
    borderRadius: "var(--radius)",
    background: "var(--bg-elev)",
    border: "1px solid var(--line)",
  };

  if (loading) return (
    <div style={sectionStyle}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12 }}>
        <ArrowUpDown size={14} style={{ color: "var(--ink-4)" }} />
        <span style={{ fontSize: 11, fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.07em", color: "var(--ink-4)" }}>Bulk Deals</span>
      </div>
      <div style={{ height: 40, background: "var(--panel-2)", borderRadius: 6, animation: "pulse 1.5s ease-in-out infinite" }} />
    </div>
  );

  const deals = data?.deals ?? [];
  const dateStr = data?.date;
  const totalMarket = data?.total_market_deals ?? 0;
  const totalPages = Math.ceil(deals.length / DEALS_PAGE_SIZE);
  const pagedDeals = deals.slice(page * DEALS_PAGE_SIZE, (page + 1) * DEALS_PAGE_SIZE);

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, delay: 0.2 }}
      style={sectionStyle}
    >
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 10 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <ArrowUpDown size={14} style={{ color: "var(--ink-3)" }} />
          <span className="eyebrow">Bulk Deals · Today</span>
          {dateStr && <span style={{ fontSize: 10, color: "var(--ink-4)", fontFamily: "monospace" }}>{dateStr}</span>}
        </div>
        <span style={{ fontSize: 10, color: "var(--ink-4)" }}>{totalMarket} total market deals today</span>
      </div>

      {data?.fetch_failed ? (
        <div style={{ fontSize: 12, color: "var(--ink-4)", textAlign: "center", padding: "12px 0" }}>
          Could not fetch bulk deals. NSE data may be unavailable.
        </div>
      ) : deals.length === 0 ? (
        <div style={{ fontSize: 12, color: "var(--ink-4)", textAlign: "center", padding: "12px 0" }}>
          No bulk deals recorded for this stock today.
        </div>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
            <thead>
              <tr style={{ borderBottom: "1px solid var(--line)" }}>
                {["Client", "Side", "Quantity", "Price"].map(h => (
                  <th key={h} style={{ padding: "6px 10px", textAlign: h === "Client" ? "left" : "right", fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.05em", fontWeight: 600 }}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {pagedDeals.map((d, i) => {
                const isBuy = d.side === "BUY";
                return (
                  <tr key={i} style={{ borderBottom: "1px solid var(--line)", opacity: 0.92 }}>
                    <td style={{ padding: "8px 10px", color: "var(--ink-2)", maxWidth: 240, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {d.client_name}
                    </td>
                    <td style={{ padding: "8px 10px", textAlign: "right" }}>
                      <span style={{
                        display: "inline-block", padding: "2px 8px", borderRadius: 4, fontSize: 10, fontWeight: 700,
                        background: isBuy ? "rgba(154,230,180,0.12)" : "rgba(252,129,129,0.12)",
                        color: isBuy ? "#9ae6b4" : "#fc8181",
                        border: `1px solid ${isBuy ? "rgba(154,230,180,0.3)" : "rgba(252,129,129,0.3)"}`,
                        letterSpacing: "0.05em",
                      }}>
                        {d.side}
                      </span>
                    </td>
                    <td style={{ padding: "8px 10px", textAlign: "right", fontFamily: "monospace", color: "var(--ink-2)" }}>
                      {d.quantity != null ? d.quantity.toLocaleString("en-IN") : "—"}
                    </td>
                    <td style={{ padding: "8px 10px", textAlign: "right", fontFamily: "monospace", color: "var(--ink)" }}>
                      {d.price != null ? `₹${d.price.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {totalPages > 1 && (
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginTop: 10 }}>
          <button
            onClick={() => setPage(p => Math.max(0, p - 1))}
            disabled={page === 0}
            style={{ fontSize: 11, padding: "3px 10px", borderRadius: 4, border: "1px solid var(--line)", background: "transparent", color: page === 0 ? "var(--ink-4)" : "var(--ink)", cursor: page === 0 ? "default" : "pointer" }}
          >← Prev</button>
          <span style={{ fontSize: 11, color: "var(--ink-4)" }}>{page + 1} / {totalPages}</span>
          <button
            onClick={() => setPage(p => Math.min(totalPages - 1, p + 1))}
            disabled={page === totalPages - 1}
            style={{ fontSize: 11, padding: "3px 10px", borderRadius: 4, border: "1px solid var(--line)", background: "transparent", color: page === totalPages - 1 ? "var(--ink-4)" : "var(--ink)", cursor: page === totalPages - 1 ? "default" : "pointer" }}
          >Next →</button>
        </div>
      )}
      <div style={{ fontSize: 10, color: "var(--ink-4)", marginTop: 8 }}>
        Source: NSE · Bulk deals are trades &gt;0.5% of listed shares in a single transaction
      </div>
    </motion.div>
  );
}

export default function Fundamentals({ data }) {
  const { fundamentals: f, multiples: m, currency: rawCurrency, company_name, ticker, current_price } = data;
  const currency = rawCurrency === "INR" ? "₹" : rawCurrency;
  const hasData = f && Object.keys(f).length > 0;

  if (!hasData) {
    return (
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", minHeight: 300, gap: 8, color: "var(--ink-4)", fontSize: 13 }}>
        <Info size={20} />
        <span>No fundamentals data available for this security.</span>
      </div>
    );
  }

  const pe = f.trailing_pe;
  const eps = f.trailing_eps;
  const bv = f.book_value;
  const mcap = f.market_cap;
  const shares = f.shares_outstanding;
  const debt = f.total_debt;
  const cash = f.total_cash;
  const ebitda = f.ebitda;
  // Cash is often unknown from screener (yfinance rate-limited) — treat it as 0
  // rather than blanking EV entirely. EV = market cap + debt - cash; with cash
  // unknown this is the gross enterprise value, which matches the backend calc.
  const ev = mcap != null && debt != null ? mcap + debt - (cash || 0) : null;
  const evEbitda = ev != null && ebitda ? ev / ebitda : null;
  const pb = m?.pb_current ?? null;
  const peHistorical = m?.pe_historical_avg ?? null;

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.3 }}
      style={{ display: "flex", gap: 16, alignItems: "flex-start" }}
    >
      <div style={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column", gap: 16 }}>
        {/* Company profile — sector, business description */}
        <CompanyProfile f={f} companyName={company_name} ticker={ticker} />

        {/* Metrics section header */}
        <div style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.08em", padding: "0 2px" }}>
          Key Financial Metrics · <span className="mono">{currency === "₹" ? "₹ Cr" : `${currency} M`} · Last reported fiscal year</span>
        </div>

        {/* Metric cards row */}
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(180px, 1fr))", gap: 10 }}>
          <MetricCard label="Trailing P/E" value={pe?.toFixed(2)} tone={pe != null && peHistorical != null && pe < peHistorical ? "up" : "flat"} icon={TrendingUp} />
          <MetricCard label="Trailing EPS" value={eps != null ? `${currency}${eps.toFixed(2)}` : "—"} icon={TrendingDown} />
          <MetricCard label="Book Value" value={bv != null ? `${currency}${bv.toFixed(2)}` : "—"} icon={FileText} />
          <MetricCard label="Market Cap" value={mcap != null ? fmtMoney(mcap, currency) : "—"} icon={Info} />
          <MetricCard label="Enterprise Value" value={ev != null ? fmtMoney(ev, currency) : "—"} icon={TrendingUp} />
          <MetricCard label="EV/EBITDA" value={evEbitda != null ? evEbitda.toFixed(1) : "—"} suffix={evEbitda != null ? "x" : ""} icon={TrendingDown} />
          <MetricCard label="P/B" value={pb != null ? pb.toFixed(2) : "—"} suffix={pb != null ? "x" : ""} icon={FileText} />
          <MetricCard label="ROE" value={f.return_on_equity != null ? `${(f.return_on_equity * 100).toFixed(1)}%` : "—"} icon={TrendingUp} />
          <MetricCard label="D/E" value={f.debt_to_equity != null ? f.debt_to_equity.toFixed(2) : "—"} suffix="x" icon={TrendingDown} />
          <MetricCard label="Revenue CAGR" value={f.revenue_cagr_3y != null ? `${(f.revenue_cagr_3y * 100).toFixed(1)}%` : "—"} icon={TrendingUp} />
          <MetricCard label="Earnings CAGR" value={f.earnings_cagr_3y != null ? `${(f.earnings_cagr_3y * 100).toFixed(1)}%` : "—"} icon={TrendingUp} />
          <MetricCard label="Shares Outstanding" value={shares != null ? `${(shares / 1e7).toFixed(1)}Cr` : "—"} icon={Info} />
        </div>

        {/* Financial Health */}
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.25, delay: 0.1 }}
          className="glass-panel"
          style={{ padding: 16 }}
        >
          <div className="eyebrow" style={{ marginBottom: 12 }}>Financial Health</div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "12px 24px" }}>
            <ValueBar label="Total Debt" value={debt || 0} maxValue={Math.max(debt || 0, cash || 0, 1)} suffix={fmtMoney(debt, currency)} color="var(--ink-3)" />
            {cash != null
              ? <ValueBar label="Cash & Equivalents" value={cash} maxValue={Math.max(debt || 0, cash, 1)} suffix={fmtMoney(cash, currency)} color="var(--up)" />
              : <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, padding: "4px 0" }}><span style={{ color: "var(--ink-3)" }}>Cash & Equivalents</span><span style={{ color: "var(--ink-3)" }}>—</span></div>
            }
            <ValueBar label="EBITDA" value={ebitda || 0} maxValue={Math.max(ebitda || 0, 1)} suffix={fmtMoney(ebitda, currency)} color="var(--ink)" />
            <ValueBar label="Net Cash (Debt−Cash)" value={Math.abs((debt || 0) - (cash || 0))} maxValue={Math.max(debt || 0, cash || 0, 1)} 
              suffix={debt > cash ? `Net Debt ${fmtMoney(debt - cash, currency)}` : `Net Cash ${fmtMoney(cash - debt, currency)}`}
              color={debt > cash ? "var(--down)" : "var(--up)"} />
          </div>
        </motion.div>

        {/* Shareholding Pattern */}
        <ShareholdingPattern ticker={ticker} />

        {/* Valuation context */}
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.25, delay: 0.15 }}
          className="glass-panel"
          style={{ padding: 16 }}
        >
          <div className="eyebrow" style={{ marginBottom: 10 }}>Valuation Context</div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, color: "var(--ink-3)", marginBottom: 4 }}>
                <span>Current P/E</span>
                <span className="mono" style={{ color: "var(--ink)" }}>{pe != null ? `${pe.toFixed(2)}x` : "—"}</span>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, color: "var(--ink-3)", marginBottom: 4 }}>
                <span>Historical Avg P/E</span>
                <span className="mono" style={{ color: "var(--ink)" }}>{peHistorical != null ? `${peHistorical.toFixed(2)}x` : "—"}</span>
              </div>
              <div style={{ height: 4, background: "var(--panel-2)", borderRadius: 999, overflow: "hidden", marginTop: 4 }}>
                {pe != null && peHistorical != null && (
                  <motion.div
                    initial={{ width: 0 }}
                    animate={{ width: `${Math.min(pe / peHistorical * 100, 100)}%` }}
                    transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
                    style={{ height: "100%", background: pe < peHistorical ? "var(--up)" : "var(--down)", borderRadius: 999 }}
                  />
                )}
              </div>
              <div style={{ fontSize: 10, color: "var(--ink-4)", marginTop: 2 }}>
                {pe != null && peHistorical != null
                  ? pe < peHistorical ? "Below historical average" : "Above historical average"
                  : ""}
              </div>
            </div>
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, color: "var(--ink-3)", marginBottom: 4 }}>
                <span>Current P/B</span>
                <span className="mono" style={{ color: "var(--ink)" }}>{pb != null ? `${pb.toFixed(2)}x` : "—"}</span>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, color: "var(--ink-3)", marginBottom: 4 }}>
                <span>EV/EBITDA</span>
                <span className="mono" style={{ color: "var(--ink)" }}>{evEbitda != null ? `${evEbitda.toFixed(1)}x` : "—"}</span>
              </div>
              <div style={{ height: 4, background: "var(--panel-2)", borderRadius: 999, overflow: "hidden", marginTop: 4 }}>
                {evEbitda != null && (
                  <motion.div
                    initial={{ width: 0 }}
                    animate={{ width: "100%" }}
                    transition={{ duration: 0.6 }}
                    style={{ height: "100%", background: evEbitda < 15 ? "var(--up)" : "var(--ink-3)", borderRadius: 999, width: `${Math.min(evEbitda / 30 * 100, 100)}%` }}
                  />
                )}
              </div>
            </div>
          </div>
        </motion.div>

        {/* Corporate Actions */}
        <CorporateActions ticker={ticker} currentPrice={current_price} />

        {/* Bulk Deals */}
        <BulkDeals ticker={ticker} />

        {/* Data Source footer */}
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.25, delay: 0.2 }}
          style={{ padding: "12px 16px", background: "var(--bg-elev)", borderRadius: "var(--radius)", display: "flex", alignItems: "center", gap: 8, fontSize: 11, color: "var(--ink-4)", border: "1px solid var(--line)" }}
        >
          <Verified size={14} style={{ color: "var(--up)" }} />
          <span>Data sourced from latest filings. <span className="mono">EBITDA: {fmtMoney(ebitda, currency)}</span> • <span className="mono">Net Cash: {fmtMoney(Math.abs((debt || 0) - (cash || 0)), currency)}</span></span>
        </motion.div>
      </div>

    </motion.div>
  );
}
