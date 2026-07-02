import { fmtNum, fmtPct } from "../format";
import { Panel, Grid } from "./ui";
import { CountUp } from "./motion";
import { GlassCard } from "./ui/glass-card";
import { motion } from "./motion";
import { resetSettings } from "../api";
import { DEFAULT_WEIGHTS } from "../api";
import { RotateCcw } from "lucide-react";

function Slider({ label, hint, value, min, max, step, display, onChange, disabled }) {
    const pct = ((value - min) / (max - min)) * 100;
    return (<div style={{ marginBottom: 20, opacity: disabled ? 0.4 : 1 }}>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: hint ? 2 : 8, alignItems: "baseline" }}>
        <span style={{ color: "var(--ink-3)", fontSize: 12.5 }}>{label}</span>
        <span className="mono" style={{ color: "var(--ink)", fontSize: 14, fontWeight: 600 }}>{display}</span>
      </div>
      {hint && <div style={{ fontSize: 10.5, color: "var(--ink-4)", marginBottom: 7, lineHeight: 1.4 }}>{hint}</div>}
      <input type="range" min={min} max={max} step={step} value={value} disabled={disabled} onChange={(e) => onChange(Number(e.target.value))} aria-label={label} style={{
            width: "100%",
            height: 4,
            borderRadius: 2,
            appearance: "none",
            WebkitAppearance: "none",
            cursor: disabled ? "not-allowed" : "pointer",
            background: `linear-gradient(90deg, var(--silver) ${pct}%, var(--line-strong) ${pct}%)`,
            outline: "none",
        }} />
    </div>);
}

/** Mirrors backend app/valuation/blend.py exactly — pure weighted average over
 * already Python-computed DCF/multiples values, so weight-only changes feel
 * instant. DCF-assumption changes still round-trip to recompute the Python DCF.
 *
 * For a financial institution, DCF weight is forced to 0 regardless of the
 * slider state — mirrors the same forcing the backend already does in
 * _run_analysis (routes.py). Without this, a user could drag the DCF slider
 * back up here and silently reintroduce the fabricated-valuation bug the
 * backend fix was meant to close (caught testing Tata Capital). */
function liveBlend(data, weights) {
    const dcfForcedOff = data.is_financial_institution;
    const total = dcfForcedOff ? 1 : weights.dcf_weight + weights.multiples_weight;
    const wDcf = dcfForcedOff ? 0 : (total > 0 ? weights.dcf_weight / total : 1);
    const wMult = dcfForcedOff ? 1 : (total > 0 ? weights.multiples_weight / total : 0);
    const multiplesValue = data.multiples.implied_value_per_share;
    const blendOne = (dcfValue) => (multiplesValue == null ? dcfValue : dcfValue * wDcf + multiplesValue * wMult);
    const base = blendOne(data.dcf.base.intrinsic_value_per_share);
    const upside = ((base - data.current_price) / data.current_price) * 100;
    const mos = base ? ((base - data.current_price) / base) * 100 : 0;
    return {
        bear: blendOne(data.dcf.bear.intrinsic_value_per_share),
        base,
        bull: blendOne(data.dcf.bull.intrinsic_value_per_share),
        upside,
        mos,
        flagged: mos >= 40,
    };
}

export default function Weights({ data, weights, onChange }) {
    const p = liveBlend(data, weights);
    const cur = data.currency === "INR" ? "₹" : data.currency;
    const dcfForcedOff = data.is_financial_institution;

    async function handleReset() {
        await resetSettings(data.ticker).catch(() => {});
        onChange(DEFAULT_WEIGHTS);
    }
    return (<div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {/* hero live result */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
      >
        <GlassCard tiltAmount={4} interactive>
          <Panel style={{ background: "linear-gradient(180deg, var(--panel-2), var(--panel))" }}>
            <div className="eyebrow" style={{ marginBottom: 14 }}>Live blended intrinsic value</div>
            <div style={{ display: "flex", alignItems: "flex-end", gap: 36, flexWrap: "wrap" }}>
              <div>
                <div style={{ fontSize: 11, color: "var(--ink-4)", marginBottom: 2 }}>base</div>
                <div className="mono" style={{ fontSize: 44, color: "var(--ink)", fontWeight: 600, lineHeight: 1 }}>
                  <span style={{ fontSize: 18, color: "var(--ink-3)", marginRight: 6 }}>{cur}</span>
                  <CountUp value={p.base} decimals={0} />
                </div>
              </div>
              <div style={{ display: "flex", gap: 28 }}>
                <Mini caption="bear" value={`${cur} ${fmtNum(p.bear, 0)}`} color="var(--down)" />
                <Mini caption="bull" value={`${cur} ${fmtNum(p.bull, 0)}`} color="var(--up)" />
                <Mini caption="upside" value={fmtPct(p.upside)} color={p.upside >= 0 ? "var(--up)" : "var(--down)"} />
                <Mini caption="margin of safety" value={fmtPct(p.mos)} color={p.flagged ? "var(--silver)" : "var(--ink)"} />
              </div>
            </div>
            {p.flagged && (<div style={{ marginTop: 16, display: "inline-block", background: "var(--silver-dim)", border: "1px solid var(--silver)", color: "var(--silver)", padding: "5px 12px", borderRadius: 4, fontSize: 12 }}>
                Clears the 40% margin-of-safety threshold
              </div>)}
          </Panel>
        </GlassCard>
      </motion.div>

      {dcfForcedOff && (
        <motion.div
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.22, delay: 0.02 }}
        >
          <GlassCard>
            <Panel>
              <p style={{ fontSize: 12.5, color: "var(--warn)", lineHeight: 1.6, margin: 0 }}>
                ⚠ {data.dcf_excluded_reason} DCF weight is locked to 0% here — it can't be dragged back in for a
                financial institution. Use the Workbench tab for a proper P/B × RoE valuation.
              </p>
            </Panel>
          </GlassCard>
        </motion.div>
      )}

      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1], delay: 0.04 }}
      >
        <Grid cols={2}>
          <GlassCard>
            <Panel label="Method weights · drag to reweight">
              <Slider label="DCF weight" hint="Discounted Cash Flow — values the business by its future cash earnings" value={dcfForcedOff ? 0 : weights.dcf_weight} min={0} max={1} step={0.05} display={fmtPct((dcfForcedOff ? 0 : weights.dcf_weight) * 100, 0)} disabled={dcfForcedOff} onChange={(v) => onChange({ ...weights, dcf_weight: v })} />
              <Slider label="Multiples weight" hint="Market multiples — values the business relative to peers (P/E, EV/EBITDA, P/B)" value={weights.multiples_weight} min={0} max={1} step={0.05} display={fmtPct(weights.multiples_weight * 100, 0)} onChange={(v) => onChange({ ...weights, multiples_weight: v })} />
              <p style={{ fontSize: 11, color: "var(--ink-4)", lineHeight: 1.6 }}>
                Weights are normalized automatically — they needn't sum to 100%. These recompute the blend instantly, client-side.
              </p>
              <motion.button
                whileTap={{ scale: 0.95 }}
                onClick={handleReset}
                style={{
                  marginTop: 4, display: "inline-flex", alignItems: "center", gap: 6,
                  background: "none", border: "1px solid var(--line)", borderRadius: "var(--radius)",
                  color: "var(--ink-4)", fontSize: 11, padding: "6px 12px", cursor: "pointer",
                }}
              >
                <RotateCcw size={11} /> Reset to defaults
              </motion.button>
            </Panel>
          </GlassCard>

          <GlassCard>
            <Panel label="DCF assumptions · refetches the Python DCF">
              <Slider label="WACC" hint="Weighted Average Cost of Capital — your minimum required annual return to invest in this stock" value={weights.wacc} min={0.06} max={0.18} step={0.0025} display={fmtPct(weights.wacc * 100)} disabled={dcfForcedOff} onChange={(v) => onChange({ ...weights, wacc: v })} />
              <Slider label="Terminal growth rate" hint="How fast the business grows forever after the forecast period ends — usually close to long-run GDP (3–5%)" value={weights.terminal_growth_rate} min={0.01} max={0.06} step={0.0025} display={fmtPct(weights.terminal_growth_rate * 100)} disabled={dcfForcedOff} onChange={(v) => onChange({ ...weights, terminal_growth_rate: v })} />
              <Slider label="Initial FCF growth rate" hint="Expected free cash flow growth in the near-term forecast years — higher for fast-growing companies" value={weights.initial_growth_rate} min={0} max={0.3} step={0.005} display={fmtPct(weights.initial_growth_rate * 100)} disabled={dcfForcedOff} onChange={(v) => onChange({ ...weights, initial_growth_rate: v })} />
              <Slider label="Projection years" hint="How many years to forecast explicitly before terminal value takes over — longer = more weight on near-term growth" value={weights.projection_years} min={3} max={10} step={1} display={String(weights.projection_years)} disabled={dcfForcedOff} onChange={(v) => onChange({ ...weights, projection_years: v })} />
            </Panel>
          </GlassCard>
        </Grid>
      </motion.div>
    </div>);
}

function Mini({ caption, value, color }) {
    return (<div>
      <div style={{ fontSize: 11, color: "var(--ink-4)", marginBottom: 4 }}>{caption}</div>
      <div className="mono" style={{ fontSize: 19, color, fontWeight: 500 }}>{value}</div>
    </div>);
}
