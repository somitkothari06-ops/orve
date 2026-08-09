import { ComposedChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine, ReferenceDot } from "recharts";
import { fmtNum, fmtPct } from "../format";
import { Panel, Grid } from "./ui";
import { CountUp } from "./motion";
import { GlassCard } from "./ui/glass-card";
import { StaggerChildren } from "./ui/text-reveal";
import { motion } from "./motion";

/** Horizontal bear→base→bull value bar. Each scenario sits at its true
 * position as a tick above the track; the live price is marked below. */
function ValueBar({ data }) {
    const { blended, current_price } = data;
    const currency = data.currency === "INR" ? "₹" : (data.currency || "₹");
    if (blended.bear == null || blended.base == null || blended.bull == null) {
        return (<div style={{ padding: "20px 0", color: "var(--ink-4)", fontSize: 13, fontStyle: "italic" }}>Valuation range unavailable — insufficient data</div>);
    }
    const lo = Math.min(blended.bear, current_price);
    const hi = Math.max(blended.bull, current_price);
    // pad the ends so edge ticks/labels aren't clipped
    const pad = (hi - lo) * 0.08 || 1;
    const span = hi - lo + 2 * pad;
    const pos = (v) => ((v - lo + pad) / span) * 100;
    return (<div style={{ padding: "4px 0 40px", position: "relative" }}>
      {/* Legend — always readable, never overlaps even when scenarios cluster */}
      <div style={{ display: "flex", justifyContent: "center", gap: 24, marginBottom: 24, flexWrap: "wrap" }}>
        <LegendItem color="var(--down)" label="BEAR" value={`${currency} ${fmtNum(blended.bear, 0)}`} />
        <LegendItem color="var(--ink)" label="BASE" value={`${currency} ${fmtNum(blended.base, 0)}`} big />
        <LegendItem color="var(--up)" label="BULL" value={`${currency} ${fmtNum(blended.bull, 0)}`} />
      </div>
      <div style={{ position: "relative", height: 4 }}>
        {/* full faint rail */}
        <div style={{ position: "absolute", inset: 0, background: "var(--line)", borderRadius: 2 }} />
        {/* bear→bull gradient segment */}
        <div style={{ position: "absolute", left: `${pos(blended.bear)}%`, width: `${pos(blended.bull) - pos(blended.bear)}%`, height: 4, background: "linear-gradient(90deg, var(--down), var(--ink-4) 50%, var(--up))", borderRadius: 2 }} />
        {/* position marks (no text — the legend carries the numbers) */}
        <Mark pct={pos(blended.bear)} color="var(--down)" />
        <Mark pct={pos(blended.base)} color="var(--ink)" big />
        <Mark pct={pos(blended.bull)} color="var(--up)" />
        {/* price marker below */}
        <PriceMarker pct={pos(current_price)} value={`${currency} ${fmtNum(current_price, 0)}`} />
      </div>
    </div>);
}

function LegendItem({ color, label, value, big }) {
    return (<div style={{ display: "inline-flex", alignItems: "center", gap: 7, whiteSpace: "nowrap" }}>
      <span style={{ width: 8, height: 8, borderRadius: 2, background: color, flexShrink: 0 }} />
      <span style={{ fontSize: 9, letterSpacing: "0.12em", color, fontWeight: 600 }}>{label}</span>
      <span className="mono" style={{ fontSize: big ? 14 : 12, color, fontWeight: 600 }}>{value}</span>
    </div>);
}

function Mark({ pct, color, big }) {
    return (<div style={{ position: "absolute", bottom: "calc(100% + 2px)", left: `${pct}%`, transform: "translateX(-50%)" }}>
      <div style={{ width: big ? 2.5 : 1.5, height: big ? 12 : 8, background: color, borderRadius: 1 }} />
    </div>);
}

function PriceMarker({ pct, value }) {
    return (<div style={{ position: "absolute", top: "calc(100% + 4px)", left: `${pct}%`, transform: "translateX(-50%)", textAlign: "center", whiteSpace: "nowrap" }}>
      <div style={{ width: 0, height: 0, borderLeft: "5px solid transparent", borderRight: "5px solid transparent", borderBottom: "7px solid var(--accent)", margin: "0 auto" }} />
      <div className="mono" style={{ fontSize: 11, color: "var(--accent)", fontWeight: 600, marginTop: 2 }}>{value}</div>
      <div style={{ fontSize: 9, letterSpacing: "0.12em", color: "var(--accent)", fontWeight: 600 }}>PRICE</div>
    </div>);
}

export default function Overview({ data }) {
    const currency = data.currency === "INR" ? "₹" : data.currency;
    const { blended, volatility_cone: cone, current_price, liquidity } = data;
    const coneData = [
        { t: 0, lo1: current_price, hi1: current_price, lo2: current_price, hi2: current_price, band1: [current_price, current_price], band2: [current_price, current_price], label: "now" },
        ...(cone.bands ?? []).map((b) => ({
            t: b.horizon_days,
            band2: [b.lower_2sigma, b.upper_2sigma],
            band1: [b.lower_1sigma, b.upper_1sigma],
            label: b.horizon_label ?? `${b.horizon_days}d`,
        })),
    ];
    return (<div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {/* editorial verdict line */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
      >
        <GlassCard>
          <Panel>
            <div className="serif" style={{ fontSize: 21, lineHeight: 1.5, color: "var(--ink-2)", fontWeight: 400 }}>
              {blended.base != null ? (<>
                The blend values {data.company_name.split(" ")[0]} near{" "}
                <span style={{ color: "var(--ink)", fontStyle: "italic" }}>{currency} {fmtNum(blended.base, 0)}</span> a share —{" "}
                <span style={{ color: blended.upside_pct_base >= 0 ? "var(--up)" : "var(--down)" }}>
                  {blended.upside_pct_base >= 0 ? "above" : "below"} today's {currency} {fmtNum(current_price, 0)}
                </span>{" "}
                by {fmtPct(Math.abs(blended.upside_pct_base))}.
                {blended.margin_of_safety_flag
                  ? " That's a reasonable-or-better margin of safety (15%+)."
                  : blended.margin_of_safety_pct >= 0
                    ? ` The ${fmtPct(blended.margin_of_safety_pct)} margin of safety is thin (below 15%).`
                    : " Trading above fair value, there's no margin of safety."}
              </>) : (
                <>Insufficient data to compute a fair-value range for {data.company_name.split(" ")[0]}. Neither DCF (no usable cash-flow data) nor peer multiples could be calculated reliably.</>
              )}
            </div>
            {data.is_financial_institution && (
              <p style={{ fontSize: 11.5, color: "var(--warn)", lineHeight: 1.6, marginTop: 10 }}>
                ⚠ {data.dcf_excluded_reason}
              </p>
            )}
          </Panel>
        </GlassCard>
      </motion.div>

      <StaggerChildren staggerDelay={0.08}>
        <Grid cols={4}>
          <GlassCard><Panel pad={16}><MiniStat caption="Intrinsic · base" num={blended.base} prefix={`${currency} `} /></Panel></GlassCard>
          <GlassCard><Panel pad={16}><MiniStat caption={blended.upside_pct_base >= 0 ? "Upside to base" : "Downside to base"} num={Math.abs(blended.upside_pct_base)} decimals={1} suffix="%" tone={blended.upside_pct_base >= 0 ? "up" : "down"} /></Panel></GlassCard>
          <GlassCard><Panel pad={16}><MiniStat caption={blended.margin_of_safety_pct >= 0 ? "Discount to fair value" : "Premium to fair value"} num={Math.abs(blended.margin_of_safety_pct)} decimals={1} suffix="%" tone={blended.margin_of_safety_flag ? "accent" : "default"} /></Panel></GlassCard>
          <GlassCard><Panel pad={16}><MiniStat caption="Annualized vol" num={cone.annualized_volatility != null ? cone.annualized_volatility * 100 : null} decimals={1} suffix="%" /></Panel></GlassCard>
        </Grid>
      </StaggerChildren>

      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1], delay: 0.04 }}
      >
        <GlassCard>
          <Panel label="Valuation range · bear / base / bull">
            <ValueBar data={data} />
          </Panel>
        </GlassCard>
      </motion.div>

      {data.scenario_view && (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1], delay: 0.06 }}
        >
          <GlassCard>
            <Panel label="What would prove each case wrong">
              <p style={{ fontSize: 11.5, color: "var(--ink-4)", lineHeight: 1.6, margin: "0 0 14px" }}>
                {data.scenario_view.probability_disclaimer}
              </p>
              <ScenarioFalsifiers view={data.scenario_view} />
            </Panel>
          </GlassCard>
        </motion.div>
      )}

      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1], delay: 0.08 }}
      >
        <GlassCard>
          <Panel label="Volatility cone · probable range, not a prediction" aside={
            <span className="mono" style={{ fontSize: 11, color: "var(--ink-4)", display: "flex", gap: 12 }}>
              <span>{cone.estimator ?? "Parkinson"}</span>
              <span>{cone.window_days}d</span>
            </span>
          }>
            {liquidity && !liquidity.reliable && (
              <p style={{ fontSize: 12, color: "var(--warn)", lineHeight: 1.6, margin: "0 0 12px" }}>
                ⚠ Thin trading — {liquidity.reason}
              </p>
            )}
            <div style={{ display: "flex", gap: 20, alignItems: "flex-start" }}>
              <div style={{ flex: 1, height: 300 }}>
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={coneData} margin={{ top: 10, right: 16, left: 0, bottom: 4 }}>
                  <defs>
                    <linearGradient id="band2" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="var(--silver)" stopOpacity={0.16} />
                      <stop offset="100%" stopColor="var(--silver)" stopOpacity={0.04} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="var(--line-soft)" vertical={false} />
                  <XAxis dataKey="t" stroke="var(--ink-4)" tickFormatter={(v, i) => coneData[i]?.label ?? `${v}d`} tick={{ fontSize: 11, fontFamily: "var(--mono)" }} tickLine={false} axisLine={{ stroke: "var(--line)" }} label={{ value: "trading days", position: "insideBottomRight", offset: -8, fill: "var(--ink-4)", fontSize: 10, fontFamily: "var(--mono)" }} />
                  <YAxis stroke="var(--ink-4)" domain={["auto", "auto"]} tick={{ fontSize: 11, fontFamily: "var(--mono)" }} tickLine={false} axisLine={false} width={48} />
                  <Tooltip contentStyle={{ background: "var(--panel-2)", border: "1px solid var(--line-strong)", borderRadius: 4, fontFamily: "var(--mono)", fontSize: 12 }} labelFormatter={(v, payload) => payload?.[0]?.payload?.label ?? `${v}d`} formatter={(val, name) => {
                    const arr = val;
                    if (!Array.isArray(arr))
                      return [fmtNum(Number(val), 0), name];
                    return [`${fmtNum(arr[0], 0)} — ${fmtNum(arr[1], 0)}`, name === "band2" ? "95% range" : "68% range"];
                  }} />
                  <Area type="monotone" dataKey="band2" stroke="none" fill="url(#band2)" />
                  <Area type="monotone" dataKey="band1" stroke="var(--silver)" strokeWidth={1} fill="var(--silver)" fillOpacity={0.14} />
                  <ReferenceLine y={cone.support_level} stroke="var(--up)" strokeDasharray="3 3" strokeOpacity={0.6} label={{ value: `support ${fmtNum(cone.support_level, 0)}`, fill: "var(--up)", fontSize: 10, position: "insideBottomLeft" }} />
                  <ReferenceLine y={cone.resistance_level} stroke="var(--down)" strokeDasharray="3 3" strokeOpacity={0.6} label={{ value: `resistance ${fmtNum(cone.resistance_level, 0)}`, fill: "var(--down)", fontSize: 10, position: "insideTopLeft" }} />
                  <ReferenceDot x={0} y={current_price} r={4} fill="var(--accent)" stroke="var(--bg)" strokeWidth={2} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
              <div style={{ flexShrink: 0, display: "flex", flexDirection: "column", gap: 8, marginTop: 14 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <div style={{ width: 14, height: 14, borderRadius: 3, background: "var(--silver)", opacity: 0.14, border: "1px solid var(--silver)" }} />
                  <span style={{ fontSize: 11, color: "var(--ink-3)", lineHeight: 1.4 }}>
                    68% probable range
                  </span>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <div style={{ width: 14, height: 14, borderRadius: 3, background: "var(--silver)", opacity: 0.1 }} />
                  <span style={{ fontSize: 11, color: "var(--ink-3)", lineHeight: 1.4 }}>
                    95% probable range
                  </span>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <div style={{ width: 14, height: 0, borderTop: "1.5px dashed var(--up)", opacity: 0.6 }} />
                  <span style={{ fontSize: 11, color: "var(--up)" }}>support</span>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <div style={{ width: 14, height: 0, borderTop: "1.5px dashed var(--down)", opacity: 0.6 }} />
                  <span style={{ fontSize: 11, color: "var(--down)" }}>resistance</span>
                </div>
              </div>
            </div>
            <p style={{ fontSize: 11.5, color: "var(--ink-4)", marginTop: 10, lineHeight: 1.6, maxWidth: 760 }}>
              {cone.label}
            </p>
          </Panel>
        </GlassCard>
      </motion.div>

      {data.calibration && (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1], delay: 0.1 }}
        >
          <GlassCard>
            <Panel label="Calibration · has this cone been right so far?">
              <CalibrationPanel calibration={data.calibration} />
            </Panel>
          </GlassCard>
        </motion.div>
      )}
    </div>);
}

function CalibrationPanel({ calibration: c }) {
    if (!c.has_enough_data) {
        return (<p style={{ fontSize: 12.5, color: "var(--ink-3)", lineHeight: 1.6, margin: 0 }}>
          {c.note}
        </p>);
    }
    return (<div>
      <Grid cols={2} gap={16}>
        <div>
          <div style={{ fontSize: 11, color: "var(--ink-4)", marginBottom: 4 }}>68% band actually contained price</div>
          <div className="mono" style={{ fontSize: 22, color: "var(--ink)", fontWeight: 500 }}>
            {fmtNum(c.containment_1sigma_pct, 1)}%
            <span style={{ fontSize: 12, color: "var(--ink-4)", marginLeft: 8 }}>vs {c.theoretical_1sigma_pct}% expected</span>
          </div>
        </div>
        <div>
          <div style={{ fontSize: 11, color: "var(--ink-4)", marginBottom: 4 }}>95% band actually contained price</div>
          <div className="mono" style={{ fontSize: 22, color: "var(--ink)", fontWeight: 500 }}>
            {fmtNum(c.containment_2sigma_pct, 1)}%
            <span style={{ fontSize: 12, color: "var(--ink-4)", marginLeft: 8 }}>vs {c.theoretical_2sigma_pct}% expected</span>
          </div>
        </div>
      </Grid>
      <p style={{ fontSize: 11.5, color: "var(--ink-4)", marginTop: 14, lineHeight: 1.6 }}>
        Based on {c.closed_observations} closed observations over {c.span_days} days. {c.note}
      </p>
    </div>);
}

function ScenarioFalsifiers({ view }) {
    const cases = [
        { key: "bear", label: "BEAR", color: "var(--down)", narrative: view.bear },
        { key: "base", label: "BASE", color: "var(--ink)", narrative: view.base },
        { key: "bull", label: "BULL", color: "var(--up)", narrative: view.bull },
    ];
    return (<div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {cases.map(({ key, label, color, narrative }) => (
        <div key={key}>
          <div style={{ display: "flex", alignItems: "baseline", gap: 10, marginBottom: 6 }}>
            <span style={{ fontSize: 10.5, letterSpacing: "0.12em", color, fontWeight: 700 }}>{label}</span>
            <span className="mono" style={{ fontSize: 11, color: "var(--ink-4)" }}>
              illustrative weight {Math.round(narrative.probability_weight * 100)}%
            </span>
          </div>
          <ul style={{ margin: 0, paddingLeft: 18, display: "flex", flexDirection: "column", gap: 4 }}>
            {narrative.falsifiers.map((f, i) => (
              <li key={i} style={{ fontSize: 12.5, color: "var(--ink-3)", lineHeight: 1.6 }}>{f}</li>
            ))}
          </ul>
        </div>
      ))}
    </div>);
}

function MiniStat({ caption, num, prefix = "", suffix = "", decimals = 0, tone = "default" }) {
    const color = tone === "up" ? "var(--up)" : tone === "down" ? "var(--down)" : tone === "accent" ? "var(--silver)" : "var(--ink)";
    return (<div>
      <div style={{ fontSize: 11, color: "var(--ink-4)", marginBottom: 5 }}>{caption}</div>
      <CountUp className="mono" style={{ fontSize: 22, color, fontWeight: 500, display: "block" }} value={num} prefix={prefix} suffix={suffix} decimals={decimals} />
    </div>);
}
