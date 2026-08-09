import { useEffect, useRef, useState, useCallback } from "react";
import { TrendingUp, TrendingDown, Scale, ChevronRight, ChevronDown, Info, Save, RotateCcw, Sparkles } from "lucide-react";
import { motion } from "./motion";
import { getValuation, recomputeValuation, saveAssumptions, resetAssumptions, getValuationNarrative, computePositionSizing } from "../api";
import { fmtNum, fmtPct } from "../format";
import { renderMarkdownBlocks } from "./ui";

const DEFAULT_ASSUMPTIONS = {
  wacc: 0.11,
  terminal_growth: 0.04,
  initial_growth_rate: 0.10,
  target_multiple: null,
  run_rate_growth: null,
  discount_back_rate: null,
  discount_back_years: 3,
  sustainable_roe: null,
  cost_of_equity: 0.13,
  growth: 0.05,
  peer_avg_forward_pe: null,
  premium_discount: 0.0,
};

const METHOD_LABELS = {
  dcf: "DCF",
  peer_pe: "Peer P/E",
  ev_ebitda: "EV/EBITDA",
  reverse_dcf: "Reverse DCF",
  sotp: "SOTP",
  primary_na: "N/A",
  PRIMARY_NA: "N/A",
};
function methodLabel(key) {
  if (!key) return "";
  return METHOD_LABELS[key] ?? key.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
}

const SLIDERS_BY_METHOD = {
  dcf: [
    { key: "wacc", label: "WACC", hint: "Weighted Avg Cost of Capital — blended cost of debt & equity", min: 0.05, max: 0.20, step: 0.0025 },
    { key: "terminal_growth", label: "Terminal Growth", hint: "Long-term growth rate beyond the projection period", min: 0.01, max: 0.07, step: 0.0025 },
    { key: "initial_growth_rate", label: "Initial Growth", hint: "Near-term FCF growth rate for the projection period", min: -0.05, max: 0.30, step: 0.005 },
  ],
  ev_ebitda: [
    { key: "target_multiple", label: "Target EV/EBITDA", hint: "Exit multiple applied to the run-rate EBITDA", min: 4, max: 30, step: 0.5, isRaw: true },
    { key: "run_rate_growth", label: "EBITDA Growth", hint: "Annual rate to grow today's EBITDA to the run-rate year", min: -0.05, max: 0.30, step: 0.005 },
    { key: "discount_back_rate", label: "Discount Rate (WACC)", hint: "Rate to discount the future EV back to today", min: 0.06, max: 0.20, step: 0.0025 },
    { key: "discount_back_years", label: "Horizon (years)", hint: "Years forward to project the run-rate EBITDA", min: 1, max: 7, step: 1, isRaw: true },
  ],
  reverse_dcf: [
    { key: "target_multiple", label: "Target EV/EBITDA", hint: "Exit multiple applied to the run-rate EBITDA", min: 4, max: 30, step: 0.5, isRaw: true },
    { key: "run_rate_growth", label: "EBITDA Growth", hint: "Annual rate to grow today's EBITDA to the run-rate year", min: -0.05, max: 0.30, step: 0.005 },
    { key: "discount_back_rate", label: "Discount Rate (WACC)", hint: "Rate to discount the future EV back to today", min: 0.06, max: 0.20, step: 0.0025 },
    { key: "discount_back_years", label: "Horizon (years)", hint: "Years forward to project the run-rate EBITDA", min: 1, max: 7, step: 1, isRaw: true },
  ],
  pb_roe: [
    { key: "sustainable_roe", label: "Sustainable RoE", hint: "Long-run return on equity the business can sustain", min: 0.05, max: 0.40, step: 0.005 },
    { key: "cost_of_equity", label: "Cost of Equity", hint: "Required return for equity investors", min: 0.08, max: 0.20, step: 0.0025 },
    { key: "growth", label: "Growth", hint: "Perpetual earnings growth rate", min: 0.01, max: 0.10, step: 0.0025 },
  ],
  peer_pe: [
    { key: "peer_avg_forward_pe", label: "Peer Avg P/E", hint: "Sector median forward P/E multiple", min: 5, max: 60, step: 0.5, isRaw: true },
    { key: "premium_discount", label: "Premium/Discount", hint: "Premium or discount to the peer multiple (+/−)", min: -0.30, max: 0.30, step: 0.025 },
  ],
  ddm: [
    { key: "cost_of_equity", label: "Cost of Equity", hint: "Required return for equity investors", min: 0.08, max: 0.20, step: 0.0025 },
    { key: "growth", label: "Dividend Growth", hint: "Perpetual dividend growth rate", min: 0.01, max: 0.10, step: 0.0025 },
  ],
  sotp: [], // SOTP is driven by segment inputs, not global sliders
};
// fallback for any method not listed above
const SLIDERS_FALLBACK = [
  { key: "wacc", label: "WACC", hint: "Weighted Avg Cost of Capital", min: 0.05, max: 0.20, step: 0.0025 },
];

function fmtSlider(v, isRaw) {
  if (v == null) return "—";
  if (isRaw) return String(Math.round(v * 10) / 10);
  return fmtPct(v * 100);
}

function pctOfRange(v, min, max) {
  return ((v - min) / (max - min)) * 100;
}

function Slider({ config, value, onChange }) {
  const v = value ?? config.min;
  const pct = pctOfRange(v, config.min, config.max);

  return (
    <div className="mb-5">
      <div className="flex items-center justify-between mb-2">
        <span className="mono" style={{ fontSize: 11, color: "var(--ink-4)", letterSpacing: "0.04em", textTransform: "uppercase", display: "flex", alignItems: "center", gap: 4 }}>
          {config.label}
          <span title={config.hint} style={{ cursor: "help", color: "var(--ink-4)", fontSize: 10, opacity: 0.5 }}>ⓘ</span>
        </span>
        <motion.span
          key={v}
          initial={{ opacity: 0, y: -4 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.15 }}
          className="mono"
          style={{ fontSize: 14, fontWeight: 600, color: "var(--ink)" }}
        >
          {fmtSlider(v, config.isRaw)}
        </motion.span>
      </div>
      <div style={{ position: "relative", height: 20, display: "flex", alignItems: "center" }}>
        <input
          type="range"
          min={config.min}
          max={config.max}
          step={config.step}
          value={v}
          aria-label={config.label}
          onChange={(e) => onChange(Number(e.target.value))}
          style={{
            width: "100%",
            height: 4,
            borderRadius: 2,
            appearance: "none",
            WebkitAppearance: "none",
            cursor: "pointer",
            background: `linear-gradient(90deg, var(--ink-3) ${pct}%, var(--line) ${pct}%)`,
            outline: "none",
            position: "relative",
            zIndex: 2,
          }}
          className="obsidian-slider"
        />
      </div>
    </div>
  );
}

function MethodCard({ icon, title, value, subtitle, upside, currency, delay }) {
  const isUp = upside != null && upside > 0;
  const isDown = upside != null && upside < 0;

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1], delay: delay || 0 }}
      className="glass-panel"
      style={{ padding: 20 }}
    >
      <div className="flex items-center gap-2 mb-3">
        {icon && <span style={{ color: "var(--ink-4)", width: 16, height: 16 }}>{icon}</span>}
        <span className="eyebrow" style={{ fontSize: 10 }}>{title}</span>
      </div>
      <div className="mono" style={{ fontSize: 28, fontWeight: 600, color: "var(--ink)", lineHeight: 1.1, marginBottom: 2 }}>
        {value != null ? `${currency || "₹"}${fmtNum(value, 0)}` : "—"}
      </div>
      {upside != null && (
        <div className="flex items-center gap-1.5 mt-2">
          {isUp ? (
            <TrendingUp size={14} style={{ color: "var(--up)" }} />
          ) : (
            <TrendingDown size={14} style={{ color: "var(--down)" }} />
          )}
          <span className="mono" style={{ fontSize: 13, fontWeight: 600, color: isUp ? "var(--up)" : isDown ? "var(--down)" : "var(--ink-4)" }}>
            {isUp ? "+" : ""}{fmtPct(upside * 100)}
          </span>
          <span style={{ fontSize: 11, color: "var(--ink-4)", marginLeft: 2 }}>vs price</span>
        </div>
      )}
      {subtitle && (
        <div style={{ fontSize: 12, color: "var(--ink-3)", marginTop: 6, lineHeight: 1.4 }}>{subtitle}</div>
      )}
    </motion.div>
  );
}

function SensitivityBar({ label, positive, negative, maxAbs, delay }) {
  if (positive == null && negative == null) return null;
  const posWidth = maxAbs > 0 ? (Math.abs(positive || 0) / maxAbs) * 100 : 0;
  const negWidth = maxAbs > 0 ? (Math.abs(negative || 0) / maxAbs) * 100 : 0;

  return (
    <motion.div
      initial={{ opacity: 0, x: -8 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.4, delay: delay || 0 }}
      className="flex items-center gap-3 mb-3"
    >
      <span style={{ width: 130, fontSize: 11, color: "var(--ink-4)", flexShrink: 0, textAlign: "right" }}>
        {label}
      </span>
      <div style={{ flex: 1, height: 8, position: "relative", background: "var(--line)", borderRadius: 4, overflow: "hidden" }}>
        {negative != null && (
          <motion.div
            initial={{ width: 0 }}
            animate={{ width: `${negWidth}%` }}
            transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1], delay: 0.1 + (delay || 0) }}
            style={{ position: "absolute", right: "50%", top: 0, height: "100%", background: "var(--down)", borderRadius: 4, opacity: 0.7 }}
          />
        )}
        {positive != null && (
          <motion.div
            initial={{ width: 0 }}
            animate={{ width: `${posWidth}%` }}
            transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1], delay: 0.1 + (delay || 0) }}
            style={{ position: "absolute", left: "50%", top: 0, height: "100%", background: "var(--up)", borderRadius: 4, opacity: 0.7 }}
          />
        )}
        <div style={{ position: "absolute", left: "50%", top: 0, bottom: 0, width: 1, background: "var(--ink-4)", opacity: 0.3 }} />
      </div>
      <div className="flex items-center gap-2" style={{ width: 100, flexShrink: 0 }}>
        {negative != null && (
          <span className="mono" style={{ fontSize: 11, color: "var(--down)", width: 44, textAlign: "right" }}>
            {fmtPct(Math.abs(negative * 100))}
          </span>
        )}
        {positive != null && (
          <span className="mono" style={{ fontSize: 11, color: "var(--up)" }}>
            +{fmtPct(positive * 100)}
          </span>
        )}
      </div>
    </motion.div>
  );
}

export default function Valuation({ ticker, orveScore, marginOfSafety }) {
  const [wb, setWb] = useState(null);
  const [assumptions, setAssumptions] = useState(DEFAULT_ASSUMPTIONS);
  const [primaryMethod, setPrimaryMethod] = useState("dcf");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);
  const [narrative, setNarrative] = useState(null);
  const [narrativeLoading, setNarrativeLoading] = useState(false);
  const [narrativeError, setNarrativeError] = useState(null);
  const [showSliders, setShowSliders] = useState(false);
  const [segments, setSegments] = useState([]);
  const [portfolioValue, setPortfolioValue] = useState(() => {
    try { return parseFloat(localStorage.getItem("orve_portfolio_value") || "") || null; } catch { return null; }
  });
  const [sectorConc, setSectorConc] = useState(0);
  const [sizing, setSizing] = useState(null);
  const debounce = useRef(null);
  const wbRef = useRef(null);

  const withMethod = useCallback((next, segs) => {
    const method = wbRef.current?.router?.primary_method || primaryMethod;
    if (method === "sotp") {
      return { sotp: { segments: segs ?? segments } };
    }
    const sliders = SLIDERS_BY_METHOD[method] || SLIDERS_FALLBACK;
    const relevant = {};
    for (const cfg of sliders) {
      if (next[cfg.key] != null) relevant[cfg.key] = next[cfg.key];
    }
    return { [method]: relevant };
  }, [primaryMethod, segments]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const d = await getValuation(ticker);
      wbRef.current = d;
      setWb(d);
      const method = d.router?.primary_method || "dcf";
      setPrimaryMethod(method);
      if (method === "sotp") {
        const savedSegs = d.primary?.assumptions?.segments;
        if (savedSegs?.length) setSegments(savedSegs);
      }
      const used = d.primary?.assumptions || {};
      const merged = { ...DEFAULT_ASSUMPTIONS };
      // DCF
      if (used.wacc != null) merged.wacc = used.wacc;
      if (used.terminal_growth_rate != null) merged.terminal_growth = used.terminal_growth_rate;
      if (used.initial_growth_rate != null) merged.initial_growth_rate = used.initial_growth_rate;
      // EV/EBITDA / reverse_dcf
      if (used.target_multiple != null) merged.target_multiple = used.target_multiple;
      if (used.run_rate_growth != null) merged.run_rate_growth = used.run_rate_growth;
      if (used.discount_back_rate != null) merged.discount_back_rate = used.discount_back_rate;
      if (used.discount_back_years != null) merged.discount_back_years = used.discount_back_years;
      // PB/RoE / DDM
      if (used.sustainable_roe != null) merged.sustainable_roe = used.sustainable_roe;
      if (used.cost_of_equity != null) merged.cost_of_equity = used.cost_of_equity;
      if (used.growth != null) merged.growth = used.growth;
      // Peer P/E
      if (used.peer_avg_forward_pe != null) merged.peer_avg_forward_pe = used.peer_avg_forward_pe;
      if (used.premium_discount != null) merged.premium_discount = used.premium_discount;
      setAssumptions(merged);
    } catch (e) {
      setError(e?.response?.data?.detail || e.message);
    } finally {
      setLoading(false);
    }
  }, [ticker]);

  useEffect(() => {
    load();
  }, [load]);

  const pushAssumptions = useCallback(
    (next) => {
      setAssumptions(next);
      if (debounce.current) clearTimeout(debounce.current);
      debounce.current = setTimeout(async () => {
        try {
          const d = await recomputeValuation(ticker, withMethod(next));
          wbRef.current = d;
          setWb(d);
        } catch (e) {
          setError(e?.response?.data?.detail || e.message);
        }
      }, 300);
    },
    [ticker, withMethod]
  );

  const handleSlider = (key, value) => {
    pushAssumptions({ ...assumptions, [key]: value });
  };

  const pushSegments = useCallback((nextSegs) => {
    setSegments(nextSegs);
    if (debounce.current) clearTimeout(debounce.current);
    debounce.current = setTimeout(async () => {
      try {
        const d = await recomputeValuation(ticker, withMethod(assumptions, nextSegs));
        wbRef.current = d;
        setWb(d);
      } catch (e) {
        setError(e?.response?.data?.detail || e.message);
      }
    }, 400);
  }, [ticker, assumptions, withMethod]);

  const handleSave = async () => {
    setSaving(true);
    try {
      await saveAssumptions(ticker, withMethod(assumptions, segments));
    } catch (e) {
      setError(e?.response?.data?.detail || e.message);
    } finally {
      setSaving(false);
    }
  };

  const handleNarrative = async () => {
    if (!wb) return;
    setNarrativeLoading(true);
    setNarrativeError(null);
    const cur = wb.currency === "INR" ? "₹" : wb.currency || "₹";
    const price = wb.current_price;
    const primary = wb.primary;
    const cross = wb.cross_check;
    const router = wb.router || {};
    const mos = wb.margin_of_safety || {};
    const upsidePct = mos.upside_pct;
    const valuationVerdict = upsidePct == null ? "N/A"
      : upsidePct >= 0
        ? `UNDERVALUED — price is ${fmtPct(Math.abs(upsidePct))} BELOW fair value`
        : `OVERVALUED — price is ${fmtPct(Math.abs(upsidePct))} ABOVE fair value`;
    const computedNumbers = {
      valuation_verdict: valuationVerdict,
      archetype: router.archetype?.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase()),
      primary_method: methodLabel(router.primary_method),
      cross_check_method: methodLabel(router.cross_check_method),
      archetype_reason: router.archetype_reason,
      current_price: `${cur} ${fmtNum(price, 0)}`,
      primary_value_base: primary?.per_share?.base != null ? `${cur} ${fmtNum(primary.per_share.base, 0)}` : "N/A",
      primary_value_bear: primary?.per_share?.bear != null ? `${cur} ${fmtNum(primary.per_share.bear, 0)}` : "N/A",
      primary_value_bull: primary?.per_share?.bull != null ? `${cur} ${fmtNum(primary.per_share.bull, 0)}` : "N/A",
      cross_check_value_base: cross?.per_share?.base != null ? `${cur} ${fmtNum(cross.per_share.base, 0)}` : "N/A",
      wacc: fmtPct((assumptions.wacc || 0.11) * 100),
      terminal_growth: fmtPct((assumptions.terminal_growth || 0.04) * 100),
      target_multiple: assumptions.target_multiple != null ? String(assumptions.target_multiple) : "N/A",
      run_rate_growth: assumptions.run_rate_growth != null ? fmtPct(assumptions.run_rate_growth * 100) : "N/A",
      discount_back_rate: assumptions.discount_back_rate != null ? fmtPct(assumptions.discount_back_rate * 100) : "N/A",
      discount_back_years: assumptions.discount_back_years != null ? String(assumptions.discount_back_years) : "3",
      margin_of_safety: mos.discount_pct != null ? fmtPct(mos.discount_pct) : "N/A",
      margin_of_safety_threshold: mos.threshold_pct != null ? `${mos.threshold_pct}%` : "15%",
      cross_check_gap: wb.cross_check_comparison?.gap_pct != null ? fmtPct(wb.cross_check_comparison.gap_pct) : "N/A",
    };
    try {
      const result = await getValuationNarrative(ticker, computedNumbers);
      setNarrative(result.narrative);
    } catch (e) {
      setNarrativeError(e?.response?.data?.detail || e.message || "Failed to generate narrative");
    } finally {
      setNarrativeLoading(false);
    }
  };

  const handleReset = async () => {
    try {
      await resetAssumptions(ticker);
      await load();
    } catch (e) {
      setError(e?.response?.data?.detail || e.message);
    }
  };

  if (loading) {
    return (
      <div className="serif" style={{ color: "var(--ink-4)", padding: "48px 0", textAlign: "center" }}>
        Building the valuation workbench…
      </div>
    );
  }

  if (error) {
    return <div className="error-state">{error}</div>;
  }

  if (!wb) return null;

  const cur = wb.currency === "INR" ? "\u20B9" : (wb.currency || "\u20B9");
  const price = wb.current_price || null;
  const primary = wb.primary;
  const cross = wb.cross_check;
  const router = wb.router || {};
  const comp = wb.cross_check_comparison || {};
  const mos = wb.margin_of_safety || {};
  const implied = wb.implied_expectations || null;
  const sensitivityRows = wb.sensitivity?.rows || [];
  const swingPcts = sensitivityRows.map((r) => [
    r.high_output != null && price ? r.high_output / price - 1 : 0,
    r.low_output != null && price ? r.low_output / price - 1 : 0,
  ]).flat().map(Math.abs);
  const maxSwing = swingPcts.length > 0 ? Math.max(...swingPcts, 0.01) : 1;

  function upside(base) {
    return base && price ? base / price - 1 : null;
  }
  return (
    <div className="flex gap-6" style={{ alignItems: "flex-start" }}>
      {/* ─── Left Sidebar: Assumption Sliders ─── */}
      <motion.div
        initial={{ opacity: 0, x: -12 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
        className="glass-panel"
        style={{ width: 260, flexShrink: 0, padding: 20 }}
      >
        <div className="flex items-center gap-2 mb-5" style={{ cursor: "pointer" }} onClick={() => setShowSliders(s => !s)}>
          <Scale size={14} style={{ color: "var(--ink-4)" }} />
          <span className="eyebrow" style={{ flex: 1 }}>Assumptions</span>
          {showSliders ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        </div>

        {showSliders && (
          <>
            <div className="hairline-b pb-4 mb-4">
              {(SLIDERS_BY_METHOD[wb?.router?.primary_method || primaryMethod] || SLIDERS_FALLBACK).length === 0 ? (
                <div style={{ fontSize: 12, color: "var(--ink-4)", lineHeight: 1.6, padding: "4px 0 8px" }}>
                  Sum-of-the-parts is driven by segment inputs, not global sliders. Add segments below to compute a fair value.
                </div>
              ) : (SLIDERS_BY_METHOD[wb?.router?.primary_method || primaryMethod] || SLIDERS_FALLBACK).map((cfg) => (
                <Slider
                  key={cfg.key}
                  config={cfg}
                  value={assumptions[cfg.key]}
                  onChange={(v) => handleSlider(cfg.key, v)}
                />
              ))}
            </div>

            <div className="flex flex-col gap-2">
              <motion.button
                whileTap={{ scale: 0.97 }}
                onClick={handleSave}
                disabled={saving}
                style={{
                  display: "flex", alignItems: "center", justifyContent: "center", gap: 6,
                  width: "100%", padding: "10px 0",
                  background: saving ? "var(--panel-2)" : "var(--accent)",
                  color: saving ? "var(--ink-4)" : "var(--bg)",
                  border: "none", borderRadius: 6,
                  fontWeight: 600, fontSize: 13,
                  cursor: saving ? "default" : "pointer",
                  transition: "all 0.15s ease",
                }}
              >
                <Save size={14} />
                {saving ? "Saving…" : "Save Assumptions"}
              </motion.button>
              <motion.button
                whileTap={{ scale: 0.97 }}
                onClick={handleReset}
                style={{
                  display: "flex", alignItems: "center", justifyContent: "center", gap: 6,
                  width: "100%", padding: "9px 0",
                  background: "transparent",
                  color: "var(--ink-3)",
                  border: "1px solid var(--line-strong)",
                  borderRadius: 6,
                  fontWeight: 500, fontSize: 12,
                  cursor: "pointer",
                  transition: "all 0.15s ease",
                }}
              >
                <RotateCcw size={13} />
                Reset to Defaults
              </motion.button>
            </div>
          </>
        )}
        {!showSliders && (
          <div style={{ fontSize: 11, color: "var(--ink-4)", lineHeight: 1.5, padding: "4px 0" }}>
            {router.primary_method === "sotp"
              ? `${segments.length} segment${segments.length !== 1 ? "s" : ""} configured — edit in the panel`
              : "Click to adjust WACC, growth rates, and margins"}
          </div>
        )}
      </motion.div>

      {/* ─── Main Panel: Method Cards + Sensitivity ─── */}
      <div className="flex-1 min-w-0" style={{ display: "flex", flexDirection: "column", gap: 16 }}>
        {/* Header */}
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
        >
          <div className="flex items-center justify-between">
            <div>
              <div className="flex items-center gap-2 mb-1">
                <span style={{ fontSize: 11, color: "var(--ink-4)", letterSpacing: "0.04em", textTransform: "uppercase" }}>
                  {wb.ticker || ticker}
                </span>
                <ChevronRight size={12} style={{ color: "var(--ink-4)" }} />
                <span className="serif" style={{ fontSize: 15, color: "var(--ink-3)" }}>
                  {wb.company_name || ""}
                </span>
              </div>
              <div className="mono" style={{ fontSize: 13, color: "var(--ink-4)" }}>
                Current Price: <span style={{ color: "var(--ink)", fontWeight: 600 }}>{cur} {fmtNum(price, 0)}</span>
              </div>
            </div>
          </div>
        </motion.div>

        {/* Archetype banner */}
        {router.archetype && (
          <motion.div
            initial={{ opacity: 0, y: -4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.25 }}
            style={{ display: "flex", alignItems: "center", gap: 10, padding: "10px 14px",
              background: "var(--bg-elev)", border: "1px solid var(--line)", borderRadius: "var(--radius)" }}
          >
            <span style={{ padding: "2px 10px", borderRadius: 999, background: "rgba(0,217,255,0.12)",
              border: "1px solid var(--cyan)", color: "var(--cyan)", fontSize: 11, fontWeight: 600,
              letterSpacing: "0.05em", textTransform: "uppercase", flexShrink: 0 }}>
              {router.archetype.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase())}
            </span>
            <span style={{ fontSize: 12, color: "var(--ink-3)" }}>{router.archetype_reason}</span>
            {router.primary_method && (
              <span style={{ marginLeft: "auto", fontSize: 11, color: "var(--ink-4)", flexShrink: 0 }}>
                method: <span className="mono" style={{ color: "var(--ink-3)" }}>
                  {methodLabel(router.primary_method)}
                </span>
              </span>
            )}
          </motion.div>
        )}

        {/* Placeholder-assumptions notice — the EV/EBITDA method is running on
            sector-seeded estimates, not a view the user entered. */}
        {wb.assumptions_placeholder && (
          <motion.div
            initial={{ opacity: 0, y: -4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.25 }}
            style={{ display: "flex", alignItems: "center", gap: 8, padding: "9px 14px",
              background: "rgba(246,173,85,0.08)", border: "1px solid rgba(246,173,85,0.3)",
              borderRadius: "var(--radius)", fontSize: 12, color: "var(--ink-3)" }}
          >
            <span style={{ color: "#f6ad55", fontWeight: 700, flexShrink: 0 }}>⚠ Estimated defaults</span>
            <span>Run-rate EBITDA is grown from today at the sector rate and discounted at the sector WACC. Open <span className="mono" style={{ color: "var(--ink-2)" }}>Assumptions</span> to enter your own run-rate, year, and target multiple for a firm fair value.</span>
          </motion.div>
        )}

        {/* ── SOTP Segment Builder ── */}
        {router.primary_method === "sotp" && (
          <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
            <div style={{ background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 8, padding: "16px 20px" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
                <div style={{ fontSize: 11, letterSpacing: "0.12em", color: "var(--ink-4)" }}>SEGMENTS</div>
                <button
                  onClick={() => pushSegments([...segments, { name: "", metric_value: 0, metric_type: "ev_ebitda", comparable_multiple: 10 }])}
                  style={{ fontSize: 11, color: "var(--cyan)", background: "none", border: "1px solid var(--cyan)44", borderRadius: 5, padding: "3px 10px", cursor: "pointer" }}
                >
                  + Add Segment
                </button>
              </div>
              {segments.length === 0 ? (
                <div style={{ fontSize: 12, color: "var(--ink-4)", lineHeight: 1.7, padding: "8px 0" }}>
                  No segments yet. Add each business unit (e.g. Jio, Retail, O2C) with its EBITDA and a target multiple to compute a sum-of-the-parts fair value.
                </div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {/* header */}
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 110px 90px 80px 28px", gap: 8, fontSize: 10, color: "var(--ink-4)", letterSpacing: "0.06em", paddingBottom: 4, borderBottom: "1px solid var(--line)" }}>
                    <span>BUSINESS UNIT</span><span>EBITDA (₹ Cr)</span><span>TYPE</span><span>MULTIPLE</span><span />
                  </div>
                  {segments.map((seg, i) => (
                    <div key={i} style={{ display: "grid", gridTemplateColumns: "1fr 110px 90px 80px 28px", gap: 8, alignItems: "center" }}>
                      <input
                        value={seg.name}
                        placeholder="e.g. Jio"
                        onChange={e => { const s = [...segments]; s[i] = { ...s[i], name: e.target.value }; pushSegments(s); }}
                        style={{ fontSize: 12, background: "var(--bg-elev)", border: "1px solid var(--line)", borderRadius: 5, padding: "5px 8px", color: "var(--ink)", width: "100%" }}
                      />
                      <input
                        type="number"
                        value={seg.metric_value || ""}
                        placeholder="0"
                        onChange={e => { const s = [...segments]; s[i] = { ...s[i], metric_value: parseFloat(e.target.value) || 0 }; pushSegments(s); }}
                        style={{ fontSize: 12, background: "var(--bg-elev)", border: "1px solid var(--line)", borderRadius: 5, padding: "5px 8px", color: "var(--ink)", width: "100%" }}
                      />
                      <select
                        value={seg.metric_type}
                        onChange={e => { const s = [...segments]; s[i] = { ...s[i], metric_type: e.target.value }; pushSegments(s); }}
                        style={{ fontSize: 11, background: "var(--bg-elev)", border: "1px solid var(--line)", borderRadius: 5, padding: "5px 6px", color: "var(--ink)", width: "100%" }}
                      >
                        <option value="ev_ebitda">EV/EBITDA</option>
                        <option value="peer_pe">P/E</option>
                        <option value="ev_sales">EV/Sales</option>
                      </select>
                      <input
                        type="number"
                        value={seg.comparable_multiple || ""}
                        placeholder="10"
                        onChange={e => { const s = [...segments]; s[i] = { ...s[i], comparable_multiple: parseFloat(e.target.value) || 0 }; pushSegments(s); }}
                        style={{ fontSize: 12, background: "var(--bg-elev)", border: "1px solid var(--line)", borderRadius: 5, padding: "5px 8px", color: "var(--ink)", width: "100%" }}
                      />
                      <button
                        onClick={() => { const s = segments.filter((_, j) => j !== i); pushSegments(s); }}
                        style={{ fontSize: 14, color: "var(--down)", background: "none", border: "none", cursor: "pointer", padding: 0, lineHeight: 1 }}
                        title="Remove"
                      >×</button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </motion.div>
        )}

        {/* Primary + Cross-Check Method Cards — hide cross-check if identical to primary */}
        {(() => {
          const primaryBase = primary?.per_share?.base;
          const crossBase = cross?.per_share?.base;
          const identical = primaryBase != null && crossBase != null && Math.abs(primaryBase - crossBase) < 1;
          return (
            <div className={identical ? "" : "grid grid-cols-2 gap-4"}>
              {primary && (
                <MethodCard
                  title={primary.label || router.primary_method || "Primary"}
                  value={primaryBase}
                  upside={upside(primaryBase)}
                  currency={cur}
                  delay={0.04}
                  subtitle={
                    primary.per_share
                      ? `Bear ${cur}${fmtNum(primary.per_share.bear, 0)} – Bull ${cur}${fmtNum(primary.per_share.bull, 0)}`
                      : null
                  }
                />
              )}
              {cross && !identical && (
                <MethodCard
                  title={cross.label || router.cross_check_method || "Cross-Check"}
                  value={crossBase}
                  upside={upside(crossBase)}
                  currency={cur}
                  delay={0.08}
                  subtitle={
                    cross.per_share
                      ? `Bear ${cur}${fmtNum(cross.per_share.bear, 0)} – Bull ${cur}${fmtNum(cross.per_share.bull, 0)}`
                      : null
                  }
                />
              )}
            </div>
          );
        })()}

        {/* Cross-Check Comparison — hide when primary and cross are identical */}
        {comp.status && Math.abs((primary?.per_share?.base ?? 0) - (cross?.per_share?.base ?? 0)) >= 1 && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.3, delay: 0.12 }}
            className="glass-panel"
            style={{ padding: 16 }}
          >
            <div className="flex items-center justify-between">
              <span className="eyebrow" style={{ fontSize: 10 }}>
                Cross-Check {comp.status === "agree" ? "✓ Agree" : comp.status === "diverge" ? "⚠ Diverge" : comp.status === "primary_na" ? "N/A" : methodLabel(comp.status ?? "")}
              </span>
              {comp.gap_pct != null && (
                <span className="mono" style={{ fontSize: 12, color: comp.status === "agree" ? "var(--up)" : "var(--down)" }}>
                  Gap: {fmtPct(comp.gap_pct)}
                </span>
              )}
            </div>
            {comp.note && (
              <div style={{ fontSize: 11, color: "var(--ink-3)", marginTop: 4 }}>{comp.note}</div>
            )}
          </motion.div>
        )}

        {/* Discount to Fair Value */}
        {mos.discount_pct != null && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.3, delay: 0.16 }}
            className="glass-panel"
            style={{ padding: 16 }}
          >
            <div className="flex items-center justify-between">
              <span className="eyebrow" style={{ fontSize: 10 }} title="(Fair Value − Price) / Fair Value. Shows how much the price is below our fair value estimate.">
                Discount to Fair Value
              </span>
              <div className="flex items-center gap-4">
                <span className="mono" style={{
                  fontSize: 16, fontWeight: 700,
                  color: mos.flagged ? "var(--up)" : "var(--down)",
                }}>
                  {fmtPct(mos.discount_pct)}
                </span>
                {mos.threshold_pct != null && (
                  <span style={{ fontSize: 11, color: "var(--ink-4)" }}>
                    threshold {mos.threshold_pct}%
                  </span>
                )}
              </div>
            </div>
            {mos.upside_pct != null && (
              <div style={{ fontSize: 11, color: "var(--ink-3)", marginTop: 4 }} title="(Fair Value − Price) / Price — conventional Graham/Buffett formula.">
                Upside to fair value: <span style={{ fontWeight: 600 }}>{fmtPct(mos.upside_pct)}</span>
              </div>
            )}
            {mos.note && (
              <div style={{ fontSize: 11, color: "var(--ink-4)", marginTop: 2 }}>{mos.note}</div>
            )}
          </motion.div>
        )}

        {/* Sensitivity Analysis */}
        {sensitivityRows.length > 0 && maxSwing > 0.005 && (
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: 0.2 }}
            className="glass-panel"
            style={{ padding: 20 }}
          >
            <div className="flex items-center gap-2 mb-5">
              <Info size={14} style={{ color: "var(--ink-4)" }} />
              <span className="eyebrow">Sensitivity Analysis</span>
              <span style={{ fontSize: 10, color: "var(--ink-4)", marginLeft: 4 }}>
                — impact on valuation per assumption shift
              </span>
            </div>
            <div>
              {sensitivityRows.map((r, i) => (
                <SensitivityBar
                  key={r.param || i}
                  label={r.param}
                  positive={r.high_output && price ? r.high_output / price - 1 : null}
                  negative={r.low_output && price ? r.low_output / price - 1 : null}
                  maxAbs={maxSwing}
                  delay={0.04 * i}
                />
              ))}
            </div>
          </motion.div>
        )}

        {/* Price-Implied Expectations */}
        {implied && (
          <motion.div
            initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: 0.22 }}
            className="glass-panel" style={{ padding: 20 }}
          >
            <div className="flex items-center gap-2 mb-4">
              <TrendingUp size={14} style={{ color: "var(--ink-4)" }} />
              <span className="eyebrow">Price-Implied Expectations</span>
              <span style={{ fontSize: 10, color: "var(--ink-4)", marginLeft: 4 }}>— what growth the market is pricing in</span>
            </div>
            <div style={{ display: "flex", alignItems: "baseline", gap: 12, marginBottom: 8 }}>
              <span style={{ fontSize: 28, fontWeight: 700, color: "var(--ink)", fontVariantNumeric: "tabular-nums" }}>
                {implied.implied_growth_rate > 0 ? "+" : ""}{implied.implied_growth_rate}%
              </span>
              <span style={{ fontSize: 13, color: "var(--ink-4)" }}>implied EBITDA growth over {implied.horizon_years}yr</span>
            </div>
            {implied.historical_cagr != null && (
              <div style={{ fontSize: 12, color: "var(--ink-3)", marginBottom: 6 }}>
                Historical 3yr CAGR: <strong>{implied.historical_cagr > 0 ? "+" : ""}{implied.historical_cagr}%</strong>
                {implied.vs_historical_pct != null && (
                  <span style={{ marginLeft: 8, color: implied.vs_historical_pct > 3 ? "var(--down)" : implied.vs_historical_pct < -3 ? "var(--up)" : "var(--ink-4)" }}>
                    ({implied.vs_historical_pct > 0 ? "+" : ""}{implied.vs_historical_pct}% vs history)
                  </span>
                )}
              </div>
            )}
            <div style={{ fontSize: 11, color: "var(--ink-4)", fontStyle: "italic" }}>{implied.label}</div>
          </motion.div>
        )}

        {/* Position Sizing */}
        <motion.div
          initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, delay: 0.25 }}
          className="glass-panel" style={{ padding: 20 }}
        >
          <div className="flex items-center gap-2 mb-4">
            <Scale size={14} style={{ color: "var(--ink-4)" }} />
            <span className="eyebrow">Position Sizing</span>
            <span style={{ fontSize: 10, color: "var(--ink-4)", marginLeft: 4 }}>— how much to allocate</span>
          </div>
          <div style={{ display: "flex", gap: 12, marginBottom: 12, flexWrap: "wrap" }}>
            <div style={{ flex: 1, minWidth: 160 }}>
              <div style={{ fontSize: 11, color: "var(--ink-4)", marginBottom: 4, textTransform: "uppercase", letterSpacing: "0.05em" }}>Portfolio Value (₹)</div>
              <input
                type="number"
                placeholder="e.g. 500000"
                value={portfolioValue || ""}
                onChange={e => {
                  const v = parseFloat(e.target.value) || null;
                  setPortfolioValue(v);
                  if (v) { try { localStorage.setItem("orve_portfolio_value", String(v)); } catch {} }
                  setSizing(null);
                }}
                style={{ width: "100%", background: "var(--panel-2)", border: "1px solid var(--panel-3)", borderRadius: 8, padding: "7px 10px", color: "var(--ink)", fontSize: 13 }}
              />
            </div>
            <div style={{ flex: 1, minWidth: 140 }}>
              <div style={{ fontSize: 11, color: "var(--ink-4)", marginBottom: 4, textTransform: "uppercase", letterSpacing: "0.05em" }}>Sector % in Portfolio</div>
              <input
                type="number"
                placeholder="e.g. 15"
                value={sectorConc || ""}
                onChange={e => { setSectorConc(parseFloat(e.target.value) || 0); setSizing(null); }}
                style={{ width: "100%", background: "var(--panel-2)", border: "1px solid var(--panel-3)", borderRadius: 8, padding: "7px 10px", color: "var(--ink)", fontSize: 13 }}
              />
            </div>
            <div style={{ display: "flex", alignItems: "flex-end" }}>
              <button
                onClick={async () => {
                  if (!portfolioValue || !wb) return;
                  try {
                    const result = await computePositionSizing({
                      ticker: wb.ticker,
                      orve_score: orveScore ?? 50,
                      margin_of_safety_pct: marginOfSafety ?? mos.discount_pct ?? 0,
                      portfolio_value: portfolioValue,
                      sector_concentration_pct: sectorConc || 0,
                    });
                    setSizing(result);
                  } catch (err) {
                    console.error("position sizing failed:", err);
                  }
                }}
                style={{ padding: "7px 16px", borderRadius: 8, background: "var(--accent)", border: "none", color: "var(--bg)", fontSize: 12, fontWeight: 600, cursor: "pointer" }}
              >Calculate</button>
            </div>
          </div>
          {sizing && (
            <div style={{ background: "var(--panel-2)", borderRadius: 8, padding: "12px 16px" }}>
              <div style={{ display: "flex", alignItems: "baseline", gap: 10, marginBottom: 6 }}>
                <span style={{ fontSize: 26, fontWeight: 700, color: sizing.suggested_pct > 0 ? "var(--up)" : "var(--ink-4)", fontVariantNumeric: "tabular-nums" }}>
                  {sizing.suggested_pct}%
                </span>
                {portfolioValue && sizing.suggested_amount > 0 && (
                  <span style={{ fontSize: 14, color: "var(--ink-3)" }}>≈ ₹{fmtNum(sizing.suggested_amount, 0)}</span>
                )}
              </div>
              <div style={{ fontSize: 12, color: "var(--ink-3)", marginBottom: 6 }}>{sizing.label}</div>
              {sizing.constraints?.map((c, i) => (
                <div key={i} style={{ fontSize: 11, color: "var(--ink-4)", marginTop: 3 }}>• {c}</div>
              ))}
            </div>
          )}
          {!portfolioValue && (
            <div style={{ fontSize: 11, color: "var(--ink-5)", fontStyle: "italic" }}>Enter your portfolio value to get a suggested allocation.</div>
          )}
        </motion.div>

        {/* Valuation Narrative */}
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, delay: 0.25 }}
          className="glass-panel"
          style={{ padding: 20 }}
        >
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: narrative ? 16 : 0 }}>
            <div>
              <span className="eyebrow">Valuation Narrative</span>
              <span style={{ fontSize: 10, color: "var(--ink-4)", marginLeft: 8 }}>— why this method, why these inputs</span>
            </div>
            <motion.button
              onClick={handleNarrative}
              disabled={narrativeLoading}
              whileHover={{ scale: 1.03 }}
              whileTap={{ scale: 0.97 }}
              style={{ display: "inline-flex", alignItems: "center", gap: 6, padding: "6px 14px",
                borderRadius: 999, border: "1px solid var(--line-strong)", background: "var(--card-bg)",
                color: "var(--ink)", fontSize: 11, fontWeight: 600,
                cursor: narrativeLoading ? "not-allowed" : "pointer", opacity: narrativeLoading ? 0.6 : 1 }}
            >
              {narrativeLoading ? "Writing…" : narrative ? "Regenerate" : "Generate"} <Sparkles size={13} style={{ color: "var(--cyan)" }} />
            </motion.button>
          </div>

          {narrativeLoading && (
            <div style={{ display: "flex", flexDirection: "column", gap: 8, marginTop: 12 }}>
              {[88, 72, 80, 60].map((w, i) => (
                <div key={i} style={{ height: 11, width: `${w}%`, background: "var(--panel-2)", borderRadius: 4,
                  animation: "shimmer 1s ease infinite alternate" }} />
              ))}
            </div>
          )}

          {narrativeError && (
            <div style={{ marginTop: 12, padding: 12, borderRadius: "var(--radius)",
              background: "rgba(255,80,80,0.08)", border: "1px solid var(--down)",
              fontSize: 12, color: "var(--down)", lineHeight: 1.5 }}>
              {narrativeError}
            </div>
          )}

          {narrative && !narrativeLoading && (
            <div style={{ fontSize: 13, lineHeight: 1.7, color: "var(--ink-2)" }}>
              {renderMarkdownBlocks(narrative, 13)}
            </div>
          )}

          {!narrative && !narrativeLoading && !narrativeError && (
            <p style={{ marginTop: 12, fontSize: 12, color: "var(--ink-4)", lineHeight: 1.6 }}>
              Explains why the {methodLabel(router.primary_method) || "chosen"} method fits this archetype,
              why these specific assumptions are reasonable, and what would change the conclusion.
              Every number cited is cross-checked against computed values.
            </p>
          )}
        </motion.div>

      </div>
    </div>
  );
}
