import { useEffect, useState, useCallback } from "react";
import { TrendingUp, TrendingDown, Minus, Globe, Sparkles, RefreshCw, AlertTriangle, Wind, Building2, Shield, Eye, HelpCircle } from "lucide-react";
import { motion } from "./motion";

// Re-use the same section-card renderer as the Story tab
const SECTION_ICONS = {
  "business": { Icon: Building2, color: "#63b3ed" },
  "economic": { Icon: Building2, color: "#63b3ed" },
  "sector":   { Icon: Globe,     color: "#63b3ed" },
  "competitive": { Icon: Shield, color: "#9ae6b4" },
  "risk":     { Icon: AlertTriangle, color: "#f6ad55" },
  "reward":   { Icon: AlertTriangle, color: "#f6ad55" },
  "watch":    { Icon: Eye,       color: "#b794f6" },
  "catalyst": { Icon: Eye,       color: "#b794f6" },
  "scenario": { Icon: TrendingUp, color: "#9ae6b4" },
};
function sectionMeta(heading) {
  const lower = (heading || "").toLowerCase();
  for (const [kw, meta] of Object.entries(SECTION_ICONS)) {
    if (lower.includes(kw)) return meta;
  }
  return { Icon: HelpCircle, color: "var(--ink-4)" };
}
function NarrativeCards({ text }) {
  const hasHeadings = /^#{1,3}\s+/m.test(text);
  if (!hasHeadings) {
    return (
      <div style={{ marginTop: 12 }}>
        <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
          style={{ padding: "14px 16px", background: "var(--panel-2)", borderRadius: "var(--radius)", border: "1px solid var(--line)" }}>
          <p style={{ margin: 0, fontSize: 13, lineHeight: 1.75, color: "var(--ink-2)", whiteSpace: "pre-wrap" }}>{text}</p>
        </motion.div>
      </div>
    );
  }
  const sections = text.split(/\n{2,}/).reduce((acc, block) => {
    const lines = block.split("\n");
    const headingMatch = lines[0].match(/^#{1,3}\s+(.*)/);
    const heading = headingMatch ? headingMatch[1] : null;
    const body = (heading ? lines.slice(1) : lines).join(" ").trim();
    if (heading && body) acc.push({ heading, body });
    else if (!heading && body && acc.length > 0) acc[acc.length - 1].body += " " + body;
    else if (!heading && body) acc.push({ heading: null, body });
    return acc;
  }, []);
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10, marginTop: 12 }}>
      {sections.map(({ heading, body }, i) => {
        const { Icon, color } = sectionMeta(heading);
        return (
          <motion.div key={i} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.22, delay: i * 0.05 }}
            style={{ padding: "14px 16px", background: "var(--panel-2)", borderRadius: "var(--radius)", border: "1px solid var(--line)" }}>
            {heading && (
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
                <Icon size={14} style={{ color, flexShrink: 0 }} />
                <span style={{ fontSize: 12, fontWeight: 700, color: "var(--ink)", textTransform: "uppercase", letterSpacing: "0.06em" }}>{heading}</span>
              </div>
            )}
            <p style={{ margin: 0, fontSize: 13, lineHeight: 1.75, color: "var(--ink-2)" }}>{body}</p>
          </motion.div>
        );
      })}
    </div>
  );
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api";

async function fetchMacroContext(ticker) {
  const res = await fetch(`${API_BASE}/macro-context/${ticker}`);
  if (!res.ok) throw new Error(`Failed to fetch macro context: ${res.status}`);
  return res.json();
}

async function fetchMacroNarrative(ticker, macroData) {
  const res = await fetch(`${API_BASE}/macro-narrative`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ticker, macro_data: macroData }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `LLM call failed: ${res.status}`);
  }
  return res.json();
}

function fmt(val, unit) {
  if (val == null) return "—";
  if (unit === "₹" || unit === "pts" || unit === "$/bbl" || unit === "$/oz" || unit === "$/lb" || unit === "$/MMBtu") {
    return `${Number(val).toLocaleString("en-IN", { maximumFractionDigits: 2 })} ${unit}`;
  }
  if (unit === "%") return `${val}%`;
  return `${val}`;
}

function DeltaChip({ changePct }) {
  if (changePct == null) return null;
  const up = changePct >= 0;
  const Icon = up ? TrendingUp : TrendingDown;
  return (
    <span style={{
      display: "inline-flex", alignItems: "center", gap: 3, fontSize: 11,
      color: up ? "var(--up)" : "var(--down)", fontFamily: "var(--mono)",
    }}>
      <Icon size={11} />
      {up ? "+" : ""}{changePct.toFixed(2)}%
    </span>
  );
}

function ImpactDot({ direction }) {
  const color = direction === "positive" ? "var(--up)"
    : direction === "negative" ? "var(--down)"
    : "var(--ink-4)";
  return (
    <span title={direction} style={{
      display: "inline-block", width: 8, height: 8, borderRadius: "50%",
      background: color, flexShrink: 0, marginTop: 1,
    }} />
  );
}

function SectorPulse({ sectorIndex, nifty50, sectorVsNifty }) {
  if (!sectorIndex && !nifty50) return null;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }}
      className="glass-panel"
      style={{ padding: 16 }}
    >
      <div className="eyebrow" style={{ marginBottom: 14 }}>Sector Pulse</div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
        {sectorIndex && (
          <div style={{ padding: 12, background: "var(--panel-2)", borderRadius: "var(--radius)", border: "1px solid var(--line)" }}>
            <div style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 6 }}>
              {sectorIndex.name}
            </div>
            <div style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
              <span className="mono" style={{ fontSize: 20, fontWeight: 600, color: "var(--ink)" }}>
                {sectorIndex.level != null ? sectorIndex.level.toLocaleString("en-IN", { maximumFractionDigits: 0 }) : "—"}
              </span>
              <DeltaChip changePct={sectorIndex.change_pct} />
            </div>
            <div style={{ display: "flex", gap: 16, marginTop: 8 }}>
              {sectorIndex.pe != null && (
                <div style={{ fontSize: 11 }}>
                  <span style={{ color: "var(--ink-4)" }}>P/E </span>
                  <span className="mono" style={{ color: "var(--ink-3)" }}>{sectorIndex.pe.toFixed(1)}x</span>
                </div>
              )}
              {sectorIndex.pb != null && (
                <div style={{ fontSize: 11 }}>
                  <span style={{ color: "var(--ink-4)" }}>P/B </span>
                  <span className="mono" style={{ color: "var(--ink-3)" }}>{sectorIndex.pb.toFixed(2)}x</span>
                </div>
              )}
            </div>
          </div>
        )}
        {nifty50 && (
          <div style={{ padding: 12, background: "var(--panel-2)", borderRadius: "var(--radius)", border: "1px solid var(--line)" }}>
            <div style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 6 }}>
              Nifty 50 (Benchmark)
            </div>
            <div style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
              <span className="mono" style={{ fontSize: 20, fontWeight: 600, color: "var(--ink)" }}>
                {nifty50.level != null ? nifty50.level.toLocaleString("en-IN", { maximumFractionDigits: 0 }) : "—"}
              </span>
              <DeltaChip changePct={nifty50.change_pct} />
            </div>
            <div style={{ display: "flex", gap: 16, marginTop: 8 }}>
              {nifty50.pe != null && (
                <div style={{ fontSize: 11 }}>
                  <span style={{ color: "var(--ink-4)" }}>P/E </span>
                  <span className="mono" style={{ color: "var(--ink-3)" }}>{nifty50.pe.toFixed(1)}x</span>
                </div>
              )}
              {nifty50.pb != null && (
                <div style={{ fontSize: 11 }}>
                  <span style={{ color: "var(--ink-4)" }}>P/B </span>
                  <span className="mono" style={{ color: "var(--ink-3)" }}>{nifty50.pb.toFixed(2)}x</span>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
      {sectorVsNifty?.label && (
        <div style={{ marginTop: 10, fontSize: 12, color: "var(--ink-4)", padding: "6px 10px",
          background: "var(--bg-elev)", borderRadius: "var(--radius)", border: "1px solid var(--line)" }}>
          {sectorVsNifty.label}
        </div>
      )}
    </motion.div>
  );
}

function IndicatorsPanel({ indicators }) {
  if (!indicators || indicators.length === 0) return null;
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, delay: 0.05 }}
      className="glass-panel"
      style={{ padding: 16 }}
    >
      <div className="eyebrow" style={{ marginBottom: 14 }}>Key Macro Indicators</div>
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        {indicators.map((ind) => (
          <div key={ind.key} style={{
            display: "grid", gridTemplateColumns: "18px 1fr auto", gap: 10, alignItems: "flex-start",
            padding: "10px 12px", background: "var(--panel-2)", borderRadius: "var(--radius)",
            border: "1px solid var(--line)",
          }}>
            <ImpactDot direction={ind.direction_impact} />
            <div>
              <div style={{ fontSize: 13, color: "var(--ink-2)", fontWeight: 500, marginBottom: 2 }}>
                {ind.label}
              </div>
              <div style={{ fontSize: 11, color: "var(--ink-4)", lineHeight: 1.5 }}>
                {ind.impact_note}
              </div>
            </div>
            <div style={{ textAlign: "right", flexShrink: 0 }}>
              <div className="mono" style={{ fontSize: 15, fontWeight: 600, color: "var(--ink)" }}>
                {fmt(ind.value, ind.unit)}
              </div>
              <DeltaChip changePct={ind.change_pct} />
            </div>
          </div>
        ))}
      </div>
      <div style={{ marginTop: 10, display: "flex", gap: 16, fontSize: 11, color: "var(--ink-4)" }}>
        <span style={{ display: "flex", alignItems: "center", gap: 5 }}>
          <span style={{ width: 8, height: 8, borderRadius: "50%", background: "var(--up)", display: "inline-block" }} />
          Positive for sector
        </span>
        <span style={{ display: "flex", alignItems: "center", gap: 5 }}>
          <span style={{ width: 8, height: 8, borderRadius: "50%", background: "var(--down)", display: "inline-block" }} />
          Negative for sector
        </span>
        <span style={{ display: "flex", alignItems: "center", gap: 5 }}>
          <span style={{ width: 8, height: 8, borderRadius: "50%", background: "var(--ink-4)", display: "inline-block" }} />
          Mixed impact
        </span>
      </div>
    </motion.div>
  );
}

const SCENARIO_META = {
  bear: { label: "Bear", color: "var(--down)", bg: "rgba(255,80,80,0.07)", border: "rgba(255,80,80,0.25)", Icon: TrendingDown },
  base: { label: "Base", color: "var(--ink-3)", bg: "var(--panel-2)", border: "var(--line)", Icon: Minus },
  bull: { label: "Bull", color: "var(--up)", bg: "rgba(71,226,102,0.07)", border: "rgba(71,226,102,0.25)", Icon: TrendingUp },
};

function ScenariosPanel({ scenarios }) {
  if (!scenarios) return null;
  const [active, setActive] = useState("base");
  const s = scenarios[active];
  const meta = SCENARIO_META[active];

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, delay: 0.1 }}
      className="glass-panel"
      style={{ padding: 16 }}
    >
      <div className="eyebrow" style={{ marginBottom: 14 }}>Macro Scenarios</div>

      {/* Scenario tabs */}
      <div style={{ display: "flex", gap: 6, marginBottom: 14 }}>
        {Object.entries(SCENARIO_META).map(([key, m]) => (
          <button
            key={key}
            onClick={() => setActive(key)}
            style={{
              flex: 1, padding: "7px 0", borderRadius: "var(--radius)",
              border: `1px solid ${active === key ? m.color : "var(--line)"}`,
              background: active === key ? m.bg : "transparent",
              color: active === key ? m.color : "var(--ink-4)",
              fontSize: 12, fontWeight: 600, cursor: "pointer",
              transition: "all 0.15s ease",
            }}
          >
            {m.label}
          </button>
        ))}
      </div>

      {s && (
        <motion.div
          key={active}
          initial={{ opacity: 0, y: 4 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.2 }}
          style={{ display: "flex", flexDirection: "column", gap: 10 }}
        >
          <div style={{ fontSize: 14, fontWeight: 600, color: meta.color }}>
            {s.title}
          </div>
          <div>
            <div style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 4 }}>
              Assumptions
            </div>
            <div style={{ fontSize: 12, color: "var(--ink-3)", lineHeight: 1.6,
              padding: "8px 12px", background: "var(--bg-elev)", borderRadius: "var(--radius)",
              border: "1px solid var(--line)" }}>
              {s.assumptions}
            </div>
          </div>
          <div>
            <div style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.06em", marginBottom: 4 }}>
              Implication for this stock
            </div>
            <div style={{ fontSize: 13, color: "var(--ink-2)", lineHeight: 1.65,
              padding: "10px 12px", background: meta.bg, borderRadius: "var(--radius)",
              border: `1px solid ${meta.border}` }}>
              {s.implication}
            </div>
          </div>
        </motion.div>
      )}
    </motion.div>
  );
}

function NarrativePanel({ ticker, macroData }) {
  const [text, setText] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  async function generate() {
    setLoading(true);
    setError(null);
    try {
      const result = await fetchMacroNarrative(ticker, macroData);
      setText(result.narrative);
    } catch (e) {
      setError(e.message || "Failed to generate macro analysis");
    } finally {
      setLoading(false);
    }
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, delay: 0.15 }}
      className="glass-panel"
      style={{ padding: 20 }}
    >
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: text ? 16 : 0 }}>
        <div>
          <span className="eyebrow">Macro Synthesis</span>
          <span style={{ fontSize: 10, color: "var(--ink-4)", marginLeft: 8 }}>
            — how the macro environment maps to this stock
          </span>
        </div>
        <motion.button
          onClick={generate}
          disabled={loading}
          whileHover={{ scale: 1.03 }}
          whileTap={{ scale: 0.97 }}
          style={{
            display: "inline-flex", alignItems: "center", gap: 6, padding: "6px 14px",
            borderRadius: 999, border: "1px solid var(--line-strong)", background: "var(--card-bg)",
            color: "var(--ink)", fontSize: 11, fontWeight: 600,
            cursor: loading ? "not-allowed" : "pointer", opacity: loading ? 0.6 : 1,
          }}
        >
          {loading ? "Writing…" : text ? "Regenerate" : "Generate"}{" "}
          <Sparkles size={13} style={{ color: "var(--cyan)" }} />
        </motion.button>
      </div>

      {!text && !loading && !error && (
        <p style={{ marginTop: 12, fontSize: 12, color: "var(--ink-4)", lineHeight: 1.6, margin: "12px 0 0" }}>
          Synthesises the sector pulse, macro indicators, and scenario implications into a
          concise institutional-grade macro note — specific to this stock's economics, not generic commentary.
        </p>
      )}

      {loading && (
        <div style={{ display: "flex", flexDirection: "column", gap: 8, marginTop: 12 }}>
          {[88, 72, 80, 64, 76].map((w, i) => (
            <div key={i} style={{ height: 11, width: `${w}%`, background: "var(--panel-2)", borderRadius: 4,
              animation: "shimmer 1s ease infinite alternate" }} />
          ))}
        </div>
      )}

      {error && (
        <div style={{ marginTop: 12, padding: 12, borderRadius: "var(--radius)",
          background: "rgba(255,80,80,0.08)", border: "1px solid var(--down)",
          fontSize: 12, color: "var(--down)", lineHeight: 1.5 }}>
          {error}
        </div>
      )}

      {text && !loading && <NarrativeCards text={text} />}
    </motion.div>
  );
}

export default function MacroContext({ data }) {
  const [macroData, setMacroData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await fetchMacroContext(data.ticker);
      setMacroData(result);
    } catch (e) {
      setError(e.message || "Failed to load macro context");
    } finally {
      setLoading(false);
    }
  }, [data.ticker]);

  useEffect(() => { load(); }, [load]);

  if (loading) {
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        {[1, 2, 3].map((i) => (
          <div key={i} style={{ height: 120, background: "var(--panel-2)", borderRadius: "var(--radius)",
            border: "1px solid var(--line)", animation: "shimmer 1s ease infinite alternate" }} />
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
          fontSize: 12, cursor: "pointer" }}>
          Retry
        </button>
      </div>
    );
  }

  if (!macroData) return null;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {/* Header strip */}
      <motion.div
        initial={{ opacity: 0, y: -4 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2 }}
        style={{ display: "flex", alignItems: "center", gap: 10, padding: "10px 14px",
          background: "var(--bg-elev)", border: "1px solid var(--line)", borderRadius: "var(--radius)" }}
      >
        <Globe size={14} style={{ color: "var(--cyan)", flexShrink: 0 }} />
        <span style={{ fontSize: 12, color: "var(--ink-3)" }}>
          Macro context for{" "}
          <span style={{ color: "var(--ink)", fontWeight: 600 }}>{data.company_name}</span>
          {macroData.sector && (
            <> · <span style={{ color: "var(--ink-4)" }}>{macroData.sector}</span>
            {macroData.industry && <> / {macroData.industry}</>}
            </>
          )}
        </span>
        <button onClick={load} style={{ marginLeft: "auto", background: "none", border: "none",
          color: "var(--ink-4)", cursor: "pointer", display: "flex", alignItems: "center", gap: 4,
          fontSize: 11 }}>
          <RefreshCw size={12} /> Refresh
        </button>
        <span style={{ fontSize: 10, color: "var(--ink-4)", flexShrink: 0 }}>
          {macroData.as_of}
        </span>
      </motion.div>

      <SectorPulse
        sectorIndex={macroData.sector_index}
        nifty50={macroData.nifty50}
        sectorVsNifty={macroData.sector_vs_nifty}
      />

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
        <IndicatorsPanel indicators={macroData.indicators} />
        <ScenariosPanel scenarios={macroData.scenarios} />
      </div>

      <NarrativePanel ticker={data.ticker} macroData={macroData} />

      <div style={{ fontSize: 10, color: "var(--ink-4)", textAlign: "center" }}>
        Index data: NSE India · Commodity prices: yfinance · Rate: RBI
      </div>
    </div>
  );
}
