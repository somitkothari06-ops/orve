import { useEffect, useState } from "react";
import { motion } from "./motion";
import { getTrackRecord, getScoreHistory, getMarketRegime, getInsiderDeals } from "../api";

const VERDICT_CONFIG = {
  BUY:   { color: "var(--up)",   bg: "rgba(34,197,94,0.10)",  label: "BUY"   },
  WATCH: { color: "var(--warn)", bg: "rgba(251,191,36,0.10)", label: "WATCH" },
  AVOID: { color: "var(--down)", bg: "rgba(239,68,68,0.10)",  label: "AVOID" },
};

const SIGNAL_COLOR = {
  green:   "var(--up)",
  neutral: "var(--ink-4)",
  warn:    "var(--warn)",
  red:     "var(--down)",
};

function ScoreRing({ score, size = 88, stroke = 7 }) {
  if (score == null) return null;
  const r = (size - stroke) / 2;
  const circ = 2 * Math.PI * r;
  const pct = Math.min(100, Math.max(0, score)) / 100;
  const dashOffset = circ * (1 - pct);
  const color = score >= 70 ? "var(--up)" : score >= 50 ? "var(--warn)" : "var(--down)";
  return (
    <svg width={size} height={size} style={{ transform: "rotate(-90deg)" }}>
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--line)" strokeWidth={stroke} />
      <circle
        cx={size / 2} cy={size / 2} r={r} fill="none"
        stroke={color} strokeWidth={stroke}
        strokeDasharray={circ} strokeDashoffset={dashOffset}
        strokeLinecap="round"
        style={{ transition: "stroke-dashoffset 0.8s cubic-bezier(0.22,1,0.36,1)" }}
      />
      <text
        x={size / 2} y={size / 2 + 1}
        textAnchor="middle" dominantBaseline="middle"
        style={{ transform: "rotate(90deg)", transformOrigin: `${size / 2}px ${size / 2}px`, fontSize: 20, fontWeight: 700, fill: color, fontFamily: "monospace" }}
      >
        {Math.round(score)}
      </text>
    </svg>
  );
}

function PillarBar({ label, score }) {
  const color = score == null ? "var(--ink-4)" : score >= 70 ? "var(--up)" : score >= 50 ? "var(--warn)" : "var(--down)";
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 10 }}>
      <div style={{ width: 58, fontSize: 11, color: "var(--ink-3)", letterSpacing: "0.06em" }}>{label}</div>
      <div style={{ flex: 1, height: 4, background: "var(--line)", borderRadius: 3, overflow: "hidden" }}>
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: score != null ? `${score}%` : "0%" }}
          transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
          style={{ height: "100%", background: color, borderRadius: 3 }}
        />
      </div>
      <div className="mono" style={{ width: 24, textAlign: "right", fontSize: 12, color, fontWeight: 700 }}>
        {score != null ? Math.round(score) : "—"}
      </div>
    </div>
  );
}

function SignalList({ signals }) {
  if (!signals || signals.length === 0) return null;
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 5, marginTop: 8 }}>
      {signals.map((s, i) => (
        <div key={i} style={{ display: "flex", alignItems: "flex-start", gap: 7, fontSize: 12, color: "var(--ink-3)" }}>
          <span style={{ color: SIGNAL_COLOR[s.type] || "var(--ink-4)", marginTop: 1, flexShrink: 0 }}>
            {s.type === "green" ? "✓" : s.type === "red" ? "✗" : s.type === "warn" ? "△" : "·"}
          </span>
          <span>{s.label}</span>
        </div>
      ))}
    </div>
  );
}

function ForensicRow({ label, value, subtext, color }) {
  return (
    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", padding: "6px 0" }}>
      <div>
        <div style={{ fontSize: 12, color: "var(--ink-2)", fontWeight: 500 }}>{label}</div>
        {subtext && <div style={{ fontSize: 11, color: "var(--ink-5)", marginTop: 2 }}>{subtext}</div>}
      </div>
      <div className="mono" style={{ fontSize: 14, fontWeight: 700, color }}>{value}</div>
    </div>
  );
}

function ForensicScoreCard({ forensic }) {
  if (!forensic) return null;
  const altman = forensic.altman_z || {};
  const beneish = forensic.beneish_m || {};
  if (!altman.available && !beneish.available) return null;

  const zoneColor = { safe: "var(--up)", grey: "var(--warn)", distress: "var(--down)" };
  const zoneLabel = { safe: "Safe", grey: "Grey zone", distress: "Distress zone" };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25, delay: 0.3 }}>
      <div style={{ background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 8, padding: "16px 20px" }}>
        <div style={{ fontSize: 11, letterSpacing: "0.12em", color: "var(--ink-4)", marginBottom: 12 }}>
          FORENSIC ACCOUNTING CHECK
        </div>

        {altman.available ? (
          <ForensicRow
            label="Altman Z''-Score — bankruptcy/distress risk"
            value={`${altman.z_score} · ${zoneLabel[altman.zone]}`}
            subtext={altman.partial ? "Computed from partial balance-sheet data" : "Working capital, retained earnings, EBIT, and equity vs. assets/liabilities"}
            color={zoneColor[altman.zone] || "var(--ink-3)"}
          />
        ) : (
          <ForensicRow label="Altman Z''-Score" value="—" subtext={altman.reason} color="var(--ink-4)" />
        )}

        {beneish.available ? (
          <ForensicRow
            label="Beneish M-Score — earnings manipulation risk"
            value={beneish.elevated_risk ? `${beneish.m_score} · Elevated` : `${beneish.m_score} · Low`}
            subtext={beneish.partial ? `Computed from ${beneish.ratios_used}/8 available ratios` : "8 year-over-year accrual and margin ratios vs. Beneish's 1999 model"}
            color={beneish.elevated_risk ? "var(--down)" : "var(--up)"}
          />
        ) : (
          <ForensicRow label="Beneish M-Score" value="—" subtext={beneish.reason} color="var(--ink-4)" />
        )}

        <div style={{ marginTop: 12, fontSize: 11, color: "var(--ink-5)", lineHeight: 1.6 }}>
          Standard academic distress and manipulation-risk formulas, computed from this company's own
          filed financial statements. Not a prediction — a statistical flag worth investigating further.
        </div>
      </div>
    </motion.div>
  );
}

function FactorScoreCard({ factor }) {
  if (!factor) return null;
  const piotroski = factor.piotroski || {};
  const magic = factor.magic_formula || {};
  if (!piotroski.available && !magic.available) return null;

  const bandColor = { strong: "var(--up)", moderate: "var(--warn)", weak: "var(--down)" };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25, delay: 0.32 }}>
      <div style={{ background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 8, padding: "16px 20px" }}>
        <div style={{ fontSize: 11, letterSpacing: "0.12em", color: "var(--ink-4)", marginBottom: 4 }}>
          FACTOR LENS — RULES-BASED, NOT DISCRETIONARY
        </div>
        <div style={{ fontSize: 11, color: "var(--ink-5)", marginBottom: 12 }}>
          Independent of ORVE's DCF (which runs on your own assumptions) — a mechanical screen
          with zero discretion, the opposite epistemic frame as a cross-check.
        </div>

        {piotroski.available ? (
          <ForensicRow
            label="Piotroski F-Score"
            value={`${piotroski.score}/${piotroski.max_score} · ${piotroski.band}`}
            subtext={piotroski.partial ? `Scaled from ${piotroski.max_score} of 9 signals` : "9 profitability, leverage, and efficiency signals vs. last year"}
            color={bandColor[piotroski.band] || "var(--ink-3)"}
          />
        ) : (
          <ForensicRow label="Piotroski F-Score" value="—" subtext={piotroski.reason} color="var(--ink-4)" />
        )}

        {magic.available ? (
          <>
            <ForensicRow
              label="Earnings Yield (EBIT / Enterprise Value)"
              value={`${(magic.earnings_yield * 100).toFixed(1)}%`}
              color="var(--ink-2)"
            />
            {magic.return_on_capital != null && (
              <ForensicRow
                label="Return on Capital (Greenblatt)"
                value={`${(magic.return_on_capital * 100).toFixed(1)}%`}
                subtext={magic.note}
                color="var(--ink-2)"
              />
            )}
          </>
        ) : (
          <ForensicRow label="Magic Formula" value="—" subtext={magic.reason} color="var(--ink-4)" />
        )}
      </div>
    </motion.div>
  );
}

function HealthCheck({ check, isLast }) {
  if (check.skipped) {
    return (
      <div style={{ display: "flex", gap: 10, padding: "7px 0", borderBottom: isLast ? "none" : "1px solid var(--line)", opacity: 0.4 }}>
        <span style={{ fontSize: 12, color: "var(--ink-4)", width: 14, flexShrink: 0 }}>—</span>
        <div>
          <div style={{ fontSize: 12, color: "var(--ink-4)" }}>{check.name}</div>
          <div style={{ fontSize: 11, color: "var(--ink-5)", marginTop: 2 }}>Data unavailable</div>
        </div>
      </div>
    );
  }
  const color = check.passed ? "var(--up)" : "var(--down)";
  return (
    <div style={{ display: "flex", gap: 10, padding: "7px 0", borderBottom: isLast ? "none" : "1px solid var(--line)" }}>
      <span className="mono" style={{ fontSize: 13, color, width: 14, flexShrink: 0, fontWeight: 700 }}>
        {check.passed ? "✓" : "✗"}
      </span>
      <div>
        <div style={{ fontSize: 12, color: "var(--ink-2)", fontWeight: 500 }}>{check.name}</div>
        <div style={{ fontSize: 11, color: "var(--ink-4)", marginTop: 2 }}>{check.detail}</div>
      </div>
    </div>
  );
}

function FlagRow({ text, type }) {
  const color = type === "red" ? "var(--down)" : "var(--up)";
  const icon  = type === "red" ? "⚠" : "✦";
  return (
    <div style={{ display: "flex", gap: 8, alignItems: "flex-start", padding: "7px 0", borderBottom: "1px solid var(--line)" }}>
      <span style={{ color, fontSize: 13, flexShrink: 0 }}>{icon}</span>
      <span style={{ fontSize: 12.5, color: "var(--ink-3)", lineHeight: 1.5 }}>{text}</span>
    </div>
  );
}

const VERDICT_COLOR = { BUY: "var(--up)", WATCH: "var(--warn)", AVOID: "var(--down)" };

// ─── Thesis Drivers & Triggers ──────────────────────────────────────────────

function ThesisBlock({ thesis }) {
  if (!thesis || (!thesis.drivers?.length && !thesis.triggers?.length)) return null;
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25, delay: 0.18 }}>
      <div style={{ background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 8, padding: "16px 20px" }}>
        <div style={{ fontSize: 11, letterSpacing: "0.12em", color: "var(--ink-4)", marginBottom: 12 }}>INVESTMENT THESIS</div>
        {thesis.summary && (
          <div style={{ fontSize: 12, color: "var(--ink-3)", fontStyle: "italic", marginBottom: 14, lineHeight: 1.6 }}>
            {thesis.summary}
          </div>
        )}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
          {/* Drivers */}
          <div>
            <div style={{ fontSize: 10, color: "var(--up)", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 8 }}>
              What this rests on
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              {thesis.drivers?.map((d, i) => (
                <div key={i} style={{ display: "flex", alignItems: "flex-start", gap: 7, fontSize: 12, color: "var(--ink-3)" }}>
                  <span style={{ color: "var(--up)", flexShrink: 0, marginTop: 1 }}>✓</span>
                  <span>{d.label}</span>
                </div>
              ))}
            </div>
          </div>
          {/* Triggers */}
          <div>
            <div style={{ fontSize: 10, color: "var(--down)", textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 8 }}>
              What would change the thesis
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              {thesis.triggers?.map((t, i) => {
                const trigColor = t.severity === "high" ? "var(--down)" : t.severity === "medium" ? "var(--warn)" : "var(--ink-3)";
                return (
                  <div key={i} style={{ display: "flex", alignItems: "flex-start", gap: 7, fontSize: 12, color: "var(--ink-3)" }}>
                    <span style={{ color: trigColor, flexShrink: 0, marginTop: 1 }}>△</span>
                    <span>{t.label}</span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </motion.div>
  );
}

// ─── Data-Confidence Badge ───────────────────────────────────────────────────

export function ConfidenceBadge({ confidence }) {
  if (!confidence || !confidence.level) return null;
  const color =
    confidence.level === "high" ? "var(--up)" :
    confidence.level === "medium" ? "var(--warn)" :
    "var(--down)";
  const dotColor = color;
  const [expanded, setExpanded] = useState(false);

  return (
    <div style={{ position: "relative", display: "inline-flex", alignItems: "center", gap: 5, fontSize: 11, color: "var(--ink-4)", cursor: "default" }}>
      <span style={{ width: 6, height: 6, borderRadius: "50%", background: dotColor, flexShrink: 0, display: "inline-block" }} />
      <span style={{ color, fontWeight: 600, textTransform: "capitalize" }}>{confidence.level}</span>
      <span>confidence</span>
      <span style={{ color: "var(--ink-4)" }}>·</span>
      <span>{confidence.inputs_used}/{confidence.inputs_total} inputs</span>
      {confidence.missing?.length > 0 && (
        <span
          onClick={() => setExpanded(e => !e)}
          style={{ marginLeft: 2, color: "var(--ink-4)", cursor: "pointer", fontSize: 10, opacity: 0.7 }}
          title="What's missing"
        >
          ⓘ
        </span>
      )}
      {expanded && confidence.missing?.length > 0 && (
        <div style={{
          position: "absolute", top: "100%", left: 0, zIndex: 20, marginTop: 6,
          background: "var(--bg-elev)", border: "1px solid var(--line-strong)",
          borderRadius: 6, padding: "8px 12px", minWidth: 200, boxShadow: "0 4px 16px rgba(0,0,0,0.35)",
        }}>
          <div style={{ fontSize: 10, color: "var(--ink-4)", marginBottom: 4, textTransform: "uppercase", letterSpacing: "0.06em" }}>
            Scored without:
          </div>
          {confidence.missing.map((m, i) => (
            <div key={i} style={{ fontSize: 11, color: "var(--ink-3)", padding: "2px 0" }}>· {m}</div>
          ))}
        </div>
      )}
    </div>
  );
}

// ─── Score Trajectory Sparkline ──────────────────────────────────────────────

function ScoreSparkline({ points }) {
  if (!points || points.length < 2) return null;
  const W = 320, H = 48, PAD = 4;
  const scores = points.map((p) => p.score);
  const lo = Math.min(...scores) - 5;
  const hi = Math.max(...scores) + 5;
  const span = hi - lo || 1;
  const n = points.length;
  const xs = points.map((_, i) => PAD + (i / (n - 1)) * (W - PAD * 2));
  const ys = scores.map((s) => H - PAD - ((s - lo) / span) * (H - PAD * 2));
  const pathD = xs.map((x, i) => `${i === 0 ? "M" : "L"}${x.toFixed(1)},${ys[i].toFixed(1)}`).join(" ");
  const last = scores[n - 1];
  const lineColor = last >= 70 ? "var(--up)" : last >= 50 ? "var(--warn)" : "var(--down)";
  return (
    <svg width={W} height={H} style={{ overflow: "visible" }}>
      <path d={pathD} fill="none" stroke={lineColor} strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" opacity={0.85} />
      <circle cx={xs[n - 1]} cy={ys[n - 1]} r={3} fill={lineColor} />
    </svg>
  );
}

function ScoreTrajectory({ ticker }) {
  const [hist, setHist] = useState(null);

  useEffect(() => {
    if (!ticker) return;
    let alive = true;
    getScoreHistory(ticker).then((d) => { if (alive) setHist(d); }).catch(() => {});
    return () => { alive = false; };
  }, [ticker]);

  if (!hist || !hist.points?.length) return null;

  const pts = hist.points;
  const first = pts[0], last = pts[pts.length - 1];
  const delta = hist.delta;
  const trendColor = hist.trend === "improving" ? "var(--up)" : hist.trend === "declining" ? "var(--down)" : "var(--ink-4)";
  const trendArrow = hist.trend === "improving" ? "↑" : hist.trend === "declining" ? "↓" : "→";

  return (
    <div style={{ background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 8, padding: "14px 20px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
        <div style={{ fontSize: 11, letterSpacing: "0.12em", color: "var(--ink-4)" }}>SCORE TRAJECTORY</div>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span style={{ fontSize: 11, color: "var(--ink-4)" }}>since {first.date}</span>
          <span className="mono" style={{ fontSize: 13, fontWeight: 700, color: trendColor }}>
            {trendArrow} {delta >= 0 ? "+" : ""}{delta} pts
          </span>
        </div>
      </div>
      <div style={{ display: "flex", alignItems: "flex-end", gap: 20 }}>
        <ScoreSparkline points={pts} />
        <div style={{ fontSize: 11, color: "var(--ink-4)", lineHeight: 1.7 }}>
          <div>{pts.length} data point{pts.length !== 1 ? "s" : ""}</div>
          <div style={{ color: trendColor, fontWeight: 600 }}>{hist.trend}</div>
        </div>
      </div>
      {pts.length === 1 && (
        <div style={{ fontSize: 11, color: "var(--ink-5)", marginTop: 6 }}>
          Only one reading so far. Come back after a few more analyses to see the trend.
        </div>
      )}
    </div>
  );
}

function TrackRecord() {
  const [tr, setTr] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    getTrackRecord()
      .then((d) => { if (alive) setTr(d); })
      .catch(() => { if (alive) setTr(null); })
      .finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, []);

  if (loading) {
    return (
      <div style={{ background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 8, padding: "16px 20px" }}>
        <div style={{ fontSize: 11, letterSpacing: "0.12em", color: "var(--ink-4)" }}>SCORE TRACK RECORD</div>
        <div style={{ fontSize: 12, color: "var(--ink-4)", marginTop: 10 }}>Loading forward-return evidence…</div>
      </div>
    );
  }

  if (!tr) return null;

  const horizons = tr.horizons_days || [30, 90, 180, 365];
  const byVerdict = tr.by_verdict || {};
  const hasMatured = (tr.matured_measured || 0) > 0;

  return (
    <div style={{ background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 8, padding: "16px 20px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 4 }}>
        <div style={{ fontSize: 11, letterSpacing: "0.12em", color: "var(--ink-4)" }}>SCORE TRACK RECORD</div>
        <div style={{ fontSize: 11, color: "var(--ink-4)" }}>
          {tr.total_snapshots ?? 0} scores logged{tr.tracking_since ? ` since ${tr.tracking_since}` : ""}
        </div>
      </div>

      {!hasMatured ? (
        <div style={{ fontSize: 12.5, color: "var(--ink-3)", lineHeight: 1.6, marginTop: 8 }}>
          Forward returns are still accumulating. The engine records every score with its date and price,
          then measures realised returns as each cohort ages past 30 / 90 / 180 / 365 days.
          Once the first scores mature (≥30 days old), out-of-sample performance by verdict appears here.
          <div style={{ marginTop: 8, color: "var(--ink-4)", fontSize: 11.5 }}>
            This is deliberately honest: rather than a backtest that can flatter itself with hindsight,
            the score proves itself forward, in real time.
          </div>
        </div>
      ) : (
        <>
          <div style={{ overflowX: "auto", marginTop: 10 }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
              <thead>
                <tr style={{ color: "var(--ink-4)", fontSize: 10, letterSpacing: "0.06em" }}>
                  <th style={{ textAlign: "left", padding: "6px 8px" }}>VERDICT</th>
                  {horizons.map((h) => (
                    <th key={h} style={{ textAlign: "right", padding: "6px 8px" }}>{h}D AVG</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {["BUY", "WATCH", "AVOID"].map((v) => {
                  const row = byVerdict[v] || {};
                  return (
                    <tr key={v} style={{ borderTop: "1px solid var(--line)" }}>
                      <td style={{ padding: "8px", fontWeight: 700, color: VERDICT_COLOR[v] }}>{v}</td>
                      {horizons.map((h) => {
                        const cell = row[String(h)] || {};
                        const avg = cell.avg_return_pct;
                        return (
                          <td key={h} className="mono" style={{ textAlign: "right", padding: "8px",
                            color: avg == null ? "var(--ink-5)" : avg >= 0 ? "var(--up)" : "var(--down)" }}>
                            {avg == null ? "—" : `${avg >= 0 ? "+" : ""}${avg}%`}
                            {cell.n ? <span style={{ color: "var(--ink-5)", fontSize: 10 }}> ·{cell.n}</span> : null}
                          </td>
                        );
                      })}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div style={{ fontSize: 10.5, color: "var(--ink-5)", marginTop: 6 }}>
            ·n = number of matured observations in each cell. Small samples are noisy — weight accordingly.
          </div>
        </>
      )}

      {tr.disclaimer && (
        <div style={{ fontSize: 10.5, color: "var(--ink-5)", lineHeight: 1.6, marginTop: 10, fontStyle: "italic" }}>
          {tr.disclaimer}
        </div>
      )}
    </div>
  );
}

function InsiderDeals({ ticker }) {
  const [data, setData] = useState(null);
  useEffect(() => {
    if (!ticker) return;
    getInsiderDeals(ticker).then(setData).catch(() => {});
  }, [ticker]);

  const deals = data?.deals || [];
  if (data?.fetch_failed || deals.length === 0) return null;

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
      <div style={{ background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 8, padding: "14px 20px" }}>
        <div style={{ fontSize: 11, letterSpacing: "0.12em", color: "var(--ink-4)", marginBottom: 10 }}>
          PROMOTER / BULK DEALS ({data.date})
        </div>
        <div style={{ overflowX: "auto" }}>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
            <thead>
              <tr style={{ borderBottom: "1px solid var(--panel-3)" }}>
                {["Client", "Side", "Qty", "Price"].map(h => (
                  <th key={h} style={{ textAlign: "left", padding: "4px 8px 4px 0", color: "var(--ink-4)", fontWeight: 500 }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {deals.slice(0, 10).map((d, i) => (
                <tr key={i} style={{ borderBottom: "1px solid var(--panel-2)" }}>
                  <td style={{ padding: "6px 8px 6px 0", color: "var(--ink)", maxWidth: 180, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{d.client_name}</td>
                  <td style={{ padding: "6px 8px 6px 0", color: d.side === "BUY" ? "var(--up)" : "var(--down)", fontWeight: 600 }}>{d.side}</td>
                  <td style={{ padding: "6px 8px 6px 0", color: "var(--ink-3)", fontVariantNumeric: "tabular-nums" }}>{d.quantity?.toLocaleString("en-IN") || "—"}</td>
                  <td style={{ padding: "6px 0", color: "var(--ink-3)", fontVariantNumeric: "tabular-nums" }}>₹{d.price?.toFixed(2) || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </motion.div>
  );
}

function RegimeBanner() {
  const [regime, setRegime] = useState(null);
  useEffect(() => {
    getMarketRegime().then(setRegime).catch(() => {});
  }, []);
  if (!regime || regime.current_pe == null) return null;
  const pct = regime.percentile_5yr;
  const color = pct < 40 ? "var(--up)" : pct < 70 ? "#f59e0b" : "var(--down)";
  const bg = pct < 40 ? "rgba(34,197,94,0.06)" : pct < 70 ? "rgba(245,158,11,0.07)" : "rgba(239,68,68,0.07)";
  const border = pct < 40 ? "rgba(34,197,94,0.2)" : pct < 70 ? "rgba(245,158,11,0.2)" : "rgba(239,68,68,0.2)";
  return (
    <div style={{
      background: bg, border: `1px solid ${border}`, borderRadius: 8,
      padding: "8px 14px", display: "flex", alignItems: "center", gap: 10, fontSize: 12,
    }}>
      <span style={{ color, fontWeight: 700, whiteSpace: "nowrap" }}>
        Nifty PE {regime.current_pe}
      </span>
      <span style={{ color: "var(--ink-3)" }}>
        — {pct}th percentile (5yr) · {regime.label}. Factor this into your margin of safety.
      </span>
    </div>
  );
}

export default function Intelligence({ data, ticker }) {
  const intel = data?.intelligence;

  if (!intel || intel.orve_score == null) {
    return (
      <div style={{ padding: 32, color: "var(--ink-4)", fontSize: 13, fontStyle: "italic" }}>
        Intelligence analysis unavailable for this stock.
      </div>
    );
  }

  const vc = VERDICT_CONFIG[intel.verdict] || VERDICT_CONFIG.WATCH;
  const pillars = intel.pillars || {};
  const health  = intel.financial_health || {};
  const checks  = health.checks || [];
  const redFlags   = intel.red_flags   || [];
  const greenFlags = intel.green_flags || [];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>

      <RegimeBanner />

      {/* ── Hero: score + verdict ─────────────────────────────────── */}
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.28 }}>
        <div style={{
          background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 10,
          padding: "20px 24px", borderLeft: `3px solid ${vc.color}`,
        }}>
          <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
            <ScoreRing score={intel.orve_score} size={96} />
            <div style={{ flex: 1 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 6 }}>
                <div style={{ fontSize: 10, letterSpacing: "0.14em", color: "var(--ink-4)" }}>ORVE SCORE</div>
                <ConfidenceBadge confidence={intel.data_confidence} />
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 10 }}>
                <span
                  className="mono"
                  style={{
                    fontSize: 13, fontWeight: 700, letterSpacing: "0.14em",
                    color: vc.color, background: vc.bg,
                    padding: "4px 14px", borderRadius: 5, border: `1px solid ${vc.color}55`,
                  }}
                >
                  {vc.label}
                </span>
              </div>
              <div style={{ fontSize: 12, color: "var(--ink-4)", lineHeight: 1.6 }}>
                {intel.verdict === "BUY"
                  ? "Fundamentals, value, and safety checks align. Worth a deeper look."
                  : intel.verdict === "WATCH"
                  ? "Some positives, but one or more pillars need attention before committing."
                  : "Key risks identified. Proceed with significant caution or avoid entirely."}
              </div>
            </div>
          </div>

          {/* Pillar bars */}
          <div style={{ marginTop: 20, borderTop: "1px solid var(--line)", paddingTop: 16 }}>
            {Object.values(pillars).map((p) => (
              <PillarBar key={p.label} label={p.label} score={p.score} />
            ))}
          </div>
        </div>
      </motion.div>

      {/* ── Pillar signals ────────────────────────────────────────── */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
        {Object.values(pillars).map((p, idx) => {
          const pillarColor = p.score == null ? "var(--ink-4)" : p.score >= 70 ? "var(--up)" : p.score >= 50 ? "var(--warn)" : "var(--down)";
          return (
            <motion.div
              key={p.label}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.25, delay: idx * 0.05 }}
              style={{
                background: "var(--surface)", border: "1px solid var(--line)",
                borderTop: `2px solid ${pillarColor}`,
                borderRadius: 8, padding: "12px 14px",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
                <div style={{ fontSize: 10, fontWeight: 600, letterSpacing: "0.1em", color: "var(--ink-4)" }}>{p.label.toUpperCase()}</div>
                <div className="mono" style={{ fontSize: 15, fontWeight: 700, color: pillarColor }}>{p.score != null ? Math.round(p.score) : "—"}</div>
              </div>
              <SignalList signals={p.signals} />
            </motion.div>
          );
        })}
      </div>

      {/* ── Thesis drivers & triggers ─────────────────────────────── */}
      <ThesisBlock thesis={intel.thesis} />

      {/* ── Red / Green flags ─────────────────────────────────────── */}
      {(redFlags.length > 0 || greenFlags.length > 0) && (
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25, delay: 0.2 }}>
          <div style={{ background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 8, padding: "16px 20px" }}>
            <div style={{ fontSize: 11, letterSpacing: "0.12em", color: "var(--ink-4)", marginBottom: 12 }}>KEY SIGNALS</div>
            {redFlags.map((f, i) => <FlagRow key={`r${i}`} text={f} type="red" />)}
            {greenFlags.map((f, i) => <FlagRow key={`g${i}`} text={f} type="green" />)}
          </div>
        </motion.div>
      )}

      {/* ── Financial Health Check ────────────────────────────────── */}
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25, delay: 0.28 }}>
        <div style={{ background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 8, padding: "16px 20px" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
            <div style={{ fontSize: 11, letterSpacing: "0.12em", color: "var(--ink-4)" }}>FINANCIAL HEALTH CHECK</div>
            {health.score != null && (() => {
              const hc = health.score >= 7 ? "var(--up)" : health.score >= 4 ? "var(--warn)" : "var(--down)";
              const hbg = health.score >= 7 ? "rgba(34,197,94,0.10)" : health.score >= 4 ? "rgba(251,191,36,0.10)" : "rgba(239,68,68,0.10)";
              return (
                <span className="mono" style={{ fontSize: 12, fontWeight: 700, color: hc, background: hbg, padding: "2px 10px", borderRadius: 4, border: `1px solid ${hc}44` }}>
                  {health.score} / {health.max ?? 9}
                </span>
              );
            })()}
          </div>
          {checks.map((c, i) => <HealthCheck key={i} check={c} isLast={i === checks.length - 1} />)}
          <div style={{ marginTop: 12, fontSize: 11, color: "var(--ink-5)", lineHeight: 1.6 }}>
            Adapted from the Piotroski F-Score framework. Checks are derived from screener.in financial data.
            A higher score (7-9) indicates strong financial health; below 4 warrants caution.
          </div>
        </div>
      </motion.div>

      {/* ── Forensic Accounting Score ───────────────────────────────── */}
      <ForensicScoreCard forensic={data?.forensic} />

      {/* ── Factor Lens (mechanical, rules-based — opposite frame to DCF) ── */}
      <FactorScoreCard factor={data?.factor} />

      {/* ── Sector Context ───────────────────────────────────────── */}
      {intel.sector_context && intel.sector_context.n >= 3 && (
        <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2, delay: 0.28 }}>
          <div style={{ background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 8, padding: "12px 20px" }}>
            <div style={{ fontSize: 11, letterSpacing: "0.12em", color: "var(--ink-4)", marginBottom: 10 }}>
              SECTOR CONTEXT — {intel.sector_context.sector?.toUpperCase()} ({intel.sector_context.n} stocks)
            </div>
            <div style={{ display: "flex", gap: 24, flexWrap: "wrap" }}>
              {[
                { label: "Median P/E", val: intel.sector_context.median_pe, fmt: (v) => `${v.toFixed(0)}×` },
                { label: "Median ROE", val: intel.sector_context.median_roe, fmt: (v) => `${v.toFixed(0)}%` },
                { label: "Median ROCE", val: intel.sector_context.median_roce, fmt: (v) => `${v.toFixed(0)}%` },
                { label: "Median D/E", val: intel.sector_context.median_de, fmt: (v) => v.toFixed(1) },
              ].filter((x) => x.val != null).map(({ label, val, fmt }) => (
                <div key={label}>
                  <div style={{ fontSize: 10, color: "var(--ink-4)", marginBottom: 2 }}>{label}</div>
                  <div className="mono" style={{ fontSize: 13, color: "var(--ink-2)", fontWeight: 600 }}>{fmt(val)}</div>
                </div>
              ))}
            </div>
          </div>
        </motion.div>
      )}

      {/* ── Score Trajectory ─────────────────────────────────────── */}
      {(ticker || data?.ticker) && (
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25, delay: 0.30 }}>
          <ScoreTrajectory ticker={ticker || data?.ticker} />
        </motion.div>
      )}

      {/* ── Track Record (forward-cohort evidence) ────────────────── */}
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25, delay: 0.34 }}>
        <TrackRecord />
      </motion.div>

      {/* ── Insider / Bulk Deals ─────────────────────────────────── */}
      {(ticker || data?.ticker) && (
        <InsiderDeals ticker={ticker || data?.ticker} />
      )}

      {/* ── Disclaimer ───────────────────────────────────────────── */}
      <div style={{ fontSize: 11, color: "var(--ink-5)", lineHeight: 1.7, padding: "0 4px" }}>
        The ORVE Score is a quantitative filter, not investment advice. It helps you identify candidates worth
        researching deeper — not final buy/sell decisions. Always verify with your own due diligence.
      </div>

    </div>
  );
}
