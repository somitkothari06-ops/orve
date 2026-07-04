import { useEffect, useState } from "react";
import { TrendingUp, TrendingDown, Minus, Award, AlertCircle } from "lucide-react";
import { getTrackRecord, getWeightBacktest } from "../api";
import { fmtNum } from "../format";

const HORIZONS = [30, 90, 180, 365];
const HORIZON_LABEL = { 30: "30d", 90: "90d", 180: "6mo", 365: "1yr" };

const VERDICT_COLOR = {
  BUY: "var(--up)",
  WATCH: "var(--ink-3)",
  AVOID: "var(--down)",
};

const VERDICT_BG = {
  BUY: "rgba(34,197,94,0.08)",
  WATCH: "rgba(148,163,184,0.08)",
  AVOID: "rgba(239,68,68,0.08)",
};

function ReturnChip({ val }) {
  if (val == null) return <span style={{ color: "var(--ink-4)", fontSize: 12 }}>—</span>;
  const color = val > 0 ? "var(--up)" : val < 0 ? "var(--down)" : "var(--ink-3)";
  const sign = val > 0 ? "+" : "";
  return (
    <span style={{ color, fontWeight: 600, fontSize: 13, fontVariantNumeric: "tabular-nums" }}>
      {sign}{fmtNum(val, 1)}%
    </span>
  );
}

function VerdictBlock({ verdict, data }) {
  const color = VERDICT_COLOR[verdict] || "var(--ink-3)";
  const bg = VERDICT_BG[verdict] || "rgba(148,163,184,0.08)";

  return (
    <div style={{
      background: bg,
      border: `1px solid ${color}22`,
      borderRadius: 10,
      padding: "20px 24px",
      flex: 1,
      minWidth: 200,
    }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 16 }}>
        <span style={{
          fontSize: 11, fontWeight: 700, letterSpacing: "0.08em",
          color, textTransform: "uppercase",
          background: `${color}18`, borderRadius: 4, padding: "2px 8px",
        }}>{verdict}</span>
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        {HORIZONS.map(h => {
          const bucket = data?.[String(h)];
          const n = bucket?.n ?? 0;
          const avg = bucket?.avg_return_pct;
          const win = bucket?.win_rate_pct;
          return (
            <div key={h} style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
              <span style={{ fontSize: 11, color: "var(--ink-4)", fontVariantNumeric: "tabular-nums", minWidth: 32 }}>
                {HORIZON_LABEL[h]}
              </span>
              <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                {n > 0 ? (
                  <>
                    <ReturnChip val={avg} />
                    <span style={{ fontSize: 11, color: "var(--ink-4)" }}>{win != null ? `${win}% win` : ""}</span>
                    <span style={{ fontSize: 10, color: "var(--ink-5)", minWidth: 28, textAlign: "right" }}>n={n}</span>
                  </>
                ) : (
                  <span style={{ fontSize: 11, color: "var(--ink-5)" }}>not enough data</span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function ReturnBar({ pct, maxAbs }) {
  if (pct == null) return null;
  const frac = Math.min(Math.abs(pct) / (maxAbs || 1), 1);
  const color = pct > 0 ? "var(--up)" : "var(--down)";
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
      <div style={{ width: 80, height: 4, background: "var(--panel-2)", borderRadius: 2, overflow: "hidden" }}>
        <div style={{ width: `${frac * 100}%`, height: "100%", background: color, borderRadius: 2 }} />
      </div>
      <ReturnChip val={pct} />
    </div>
  );
}

export default function TrackRecord({ onSelectTicker }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [sortKey, setSortKey] = useState("return_pct");
  const [sortDir, setSortDir] = useState(-1); // -1 desc, 1 asc
  const [filterVerdict, setFilterVerdict] = useState("ALL");

  useEffect(() => {
    setLoading(true);
    getTrackRecord()
      .then(d => { setData(d); setLoading(false); })
      .catch(e => { setError(e?.response?.data?.detail || e.message); setLoading(false); });
  }, []);

  if (loading) return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "center", minHeight: 300, color: "var(--ink-4)", fontSize: 13 }}>
      Computing track record…
    </div>
  );

  if (error) return (
    <div style={{ display: "flex", alignItems: "center", gap: 8, padding: 32, color: "var(--down)", fontSize: 13 }}>
      <AlertCircle size={16} /> {error}
    </div>
  );

  const byVerdict = data?.by_verdict || {};
  const samples = data?.samples || [];
  const totalTracked = data?.total_snapshots || 0;
  const matured = data?.matured_measured || 0;

  const filtered = samples.filter(s => filterVerdict === "ALL" || s.verdict === filterVerdict);
  const sorted = [...filtered].sort((a, b) => {
    const av = a[sortKey] ?? -Infinity;
    const bv = b[sortKey] ?? -Infinity;
    return (av - bv) * sortDir;
  });

  const maxAbs = Math.max(...samples.map(s => Math.abs(s.return_pct || 0)), 1);

  function toggleSort(key) {
    if (sortKey === key) setSortDir(d => d * -1);
    else { setSortKey(key); setSortDir(-1); }
  }

  function SortHdr({ k, label }) {
    const active = sortKey === k;
    return (
      <th
        onClick={() => toggleSort(k)}
        style={{ cursor: "pointer", userSelect: "none", color: active ? "var(--ink)" : "var(--ink-4)", fontWeight: active ? 700 : 500 }}
      >
        {label} {active ? (sortDir === -1 ? "↓" : "↑") : ""}
      </th>
    );
  }

  const hasData = matured > 0;

  return (
    <div style={{ padding: "24px 0", maxWidth: 900 }}>
      {/* Header */}
      <div style={{ marginBottom: 24 }}>
        <div className="serif" style={{ fontSize: 20, fontWeight: 700, color: "var(--ink)", marginBottom: 4 }}>
          Track Record
        </div>
        <div style={{ fontSize: 12, color: "var(--ink-4)" }}>
          Out-of-sample forward returns by ORVE verdict — no look-ahead, no survivorship bias.
          {" "}<span style={{ color: "var(--ink-3)" }}>{totalTracked} stocks tracked · {matured} cohorts measured</span>
        </div>
      </div>

      {!hasData && (
        <div style={{
          background: "var(--panel-2)", borderRadius: 10, padding: 32,
          textAlign: "center", color: "var(--ink-4)", fontSize: 13, marginBottom: 24,
        }}>
          <Award size={28} style={{ marginBottom: 12, opacity: 0.4 }} />
          <div style={{ fontWeight: 600, marginBottom: 6 }}>Track record accumulates over time</div>
          <div style={{ fontSize: 12 }}>
            Stocks need at least 30 days of history before cohorts mature.
            {totalTracked > 0
              ? ` ${totalTracked} stock${totalTracked > 1 ? "s are" : " is"} being tracked — check back soon.`
              : " Analyse some stocks to start the clock."}
          </div>
        </div>
      )}

      {/* Verdict summary blocks */}
      {hasData && (
        <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 32 }}>
          {["BUY", "WATCH", "AVOID"].map(v => (
            <VerdictBlock key={v} verdict={v} data={byVerdict[v]} />
          ))}
        </div>
      )}

      {/* Sample table */}
      {samples.length > 0 && (
        <div>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12 }}>
            <span className="eyebrow" style={{ fontSize: 11, color: "var(--ink-4)" }}>
              Individual cohorts ({filtered.length})
            </span>
            <div style={{ display: "flex", gap: 6 }}>
              {["ALL", "BUY", "WATCH", "AVOID"].map(v => (
                <button
                  key={v}
                  onClick={() => setFilterVerdict(v)}
                  style={{
                    fontSize: 11, padding: "3px 10px", borderRadius: 6, cursor: "pointer",
                    border: "1px solid",
                    borderColor: filterVerdict === v ? (VERDICT_COLOR[v] || "var(--accent)") : "var(--panel-3)",
                    background: filterVerdict === v ? (VERDICT_BG[v] || "var(--panel-2)") : "transparent",
                    color: filterVerdict === v ? (VERDICT_COLOR[v] || "var(--ink)") : "var(--ink-4)",
                  }}
                >{v}</button>
              ))}
            </div>
          </div>

          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
              <thead>
                <tr style={{ borderBottom: "1px solid var(--panel-3)", textAlign: "left" }}>
                  <th style={{ padding: "8px 0", color: "var(--ink-4)", fontWeight: 500 }}>Stock</th>
                  <th style={{ color: "var(--ink-4)", fontWeight: 500 }}>Verdict</th>
                  <SortHdr k="score" label="Score" />
                  <SortHdr k="snapshot_date" label="Date" />
                  <SortHdr k="age_days" label="Age" />
                  <th style={{ color: "var(--ink-4)", fontWeight: 500 }}>Price then</th>
                  <th style={{ color: "var(--ink-4)", fontWeight: 500 }}>Price now</th>
                  <SortHdr k="return_pct" label="Return" />
                </tr>
              </thead>
              <tbody>
                {sorted.map((s, i) => (
                  <tr
                    key={`${s.ticker}-${s.snapshot_date}`}
                    style={{
                      borderBottom: "1px solid var(--panel-2)",
                      cursor: onSelectTicker ? "pointer" : "default",
                    }}
                    onClick={() => onSelectTicker?.(s.ticker)}
                  >
                    <td style={{ padding: "9px 0" }}>
                      <div style={{ fontWeight: 600, color: "var(--ink)", fontSize: 13 }}>{s.ticker.replace(".NS", "").replace(".BO", "")}</div>
                      <div style={{ fontSize: 11, color: "var(--ink-4)" }}>{s.company_name}</div>
                    </td>
                    <td>
                      <span style={{
                        fontSize: 10, fontWeight: 700, letterSpacing: "0.06em", textTransform: "uppercase",
                        color: VERDICT_COLOR[s.verdict] || "var(--ink-3)",
                        background: VERDICT_BG[s.verdict] || "var(--panel-2)",
                        borderRadius: 4, padding: "2px 6px",
                      }}>{s.verdict}</span>
                    </td>
                    <td style={{ color: "var(--ink-3)", fontVariantNumeric: "tabular-nums" }}>{s.score?.toFixed(0)}</td>
                    <td style={{ color: "var(--ink-4)" }}>{s.snapshot_date}</td>
                    <td style={{ color: "var(--ink-4)" }}>{s.age_days}d</td>
                    <td style={{ color: "var(--ink-3)", fontVariantNumeric: "tabular-nums" }}>₹{fmtNum(s.price_then, 0)}</td>
                    <td style={{ color: "var(--ink-3)", fontVariantNumeric: "tabular-nums" }}>₹{fmtNum(s.price_now, 0)}</td>
                    <td><ReturnBar pct={s.return_pct} maxAbs={maxAbs} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <WeightBacktest />
    </div>
  );
}

const PILLAR_LABELS = { value: "Value", quality: "Quality", moat: "Moat", safety: "Safety", growth: "Growth" };
const PILLAR_ORDER = ["value", "quality", "moat", "safety", "growth"];

function WeightBacktest() {
  const [data, setData] = useState(null);
  useEffect(() => { getWeightBacktest().then(setData).catch(() => {}); }, []);
  if (!data) return null;

  if (data.status === "insufficient_data") {
    return (
      <div style={{
        marginTop: 32, background: "var(--panel-2)", borderRadius: 10,
        padding: "20px 24px", border: "1px solid var(--panel-3)",
      }}>
        <div style={{ fontSize: 11, letterSpacing: "0.12em", color: "var(--ink-4)", marginBottom: 8 }}>
          EVIDENCE-DRIVEN WEIGHT OPTIMISATION
        </div>
        <div style={{ fontSize: 13, color: "var(--ink-3)", marginBottom: 4 }}>
          Accumulating evidence — {data.n}/{data.need} mature cohorts so far.
        </div>
        <div style={{ fontSize: 11, color: "var(--ink-5)" }}>
          Once {data.need} snapshots have 30+ day realised returns, ORVE will suggest weight adjustments based on what actually predicted returns.
        </div>
        <div style={{ marginTop: 16, background: "var(--panel-3)", borderRadius: 6, overflow: "hidden", height: 6 }}>
          <div style={{
            height: "100%", borderRadius: 6, background: "var(--accent)",
            width: `${Math.min(100, (data.n / data.need) * 100)}%`,
            transition: "width 0.6s ease",
          }} />
        </div>
      </div>
    );
  }

  const curr = data.current_weights || {};
  const sugg = data.suggested_weights || {};
  const maxW = Math.max(...PILLAR_ORDER.map(p => Math.max(curr[p] || 0, sugg[p] || 0)));

  return (
    <div style={{ marginTop: 32, background: "var(--panel-2)", borderRadius: 10, padding: "20px 24px", border: "1px solid var(--panel-3)" }}>
      <div style={{ fontSize: 11, letterSpacing: "0.12em", color: "var(--ink-4)", marginBottom: 4 }}>
        EVIDENCE-DRIVEN WEIGHT OPTIMISATION — {data.n} cohorts
      </div>
      <div style={{ fontSize: 12, color: "var(--ink-4)", marginBottom: 16 }}>
        Spearman ρ: current {data.current_spearman_rho} → suggested {data.suggested_spearman_rho}
        {data.improvement_pct > 0 && (
          <span style={{ color: "var(--up)", marginLeft: 8, fontWeight: 600 }}>
            +{data.improvement_pct}% predictive power
          </span>
        )}
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        {PILLAR_ORDER.map(p => {
          const c = curr[p] || 0;
          const s = sugg[p] || 0;
          const delta = s - c;
          const deltaColor = delta > 0.01 ? "var(--up)" : delta < -0.01 ? "var(--down)" : "var(--ink-4)";
          return (
            <div key={p}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, marginBottom: 3 }}>
                <span style={{ color: "var(--ink-3)", fontWeight: 600 }}>{PILLAR_LABELS[p]}</span>
                <span style={{ color: "var(--ink-4)" }}>
                  {(c * 100).toFixed(0)}% →{" "}
                  <span style={{ color: deltaColor, fontWeight: 600 }}>{(s * 100).toFixed(0)}%</span>
                  {Math.abs(delta) > 0.005 && (
                    <span style={{ color: deltaColor, marginLeft: 4 }}>
                      ({delta > 0 ? "+" : ""}{(delta * 100).toFixed(0)}pp)
                    </span>
                  )}
                </span>
              </div>
              <div style={{ position: "relative", height: 6, borderRadius: 3, background: "var(--panel-3)" }}>
                <div style={{
                  position: "absolute", left: 0, top: 0, height: "100%", borderRadius: 3,
                  width: `${(c / maxW) * 100}%`, background: "var(--ink-4)", opacity: 0.4,
                }} />
                <div style={{
                  position: "absolute", left: 0, top: 0, height: "100%", borderRadius: 3,
                  width: `${(s / maxW) * 100}%`, background: delta >= 0 ? "var(--up)" : "var(--down)", opacity: 0.7,
                }} />
              </div>
            </div>
          );
        })}
      </div>
      <div style={{ fontSize: 10, color: "var(--ink-5)", marginTop: 14, lineHeight: 1.6 }}>
        Grey bar = current weight · Coloured bar = evidence-suggested weight. {data.note}
      </div>
    </div>
  );
}
