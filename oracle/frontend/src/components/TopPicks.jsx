import { useEffect, useState } from "react";
import { Sparkles, RefreshCw, TrendingUp, Target, Clock, AlertCircle } from "lucide-react";
import { motion } from "./motion";
import { getTopPicks } from "../api";
import { fmtNum, fmtPct } from "../format";
import MorningBrief from "./MorningBrief";

const VERDICT_COLOR = {
  BUY: "var(--up)", WATCH: "var(--amber, #e8a13a)", AVOID: "var(--down)",
};
const TONE_COLOR = {
  green: "var(--up)", red: "var(--down)", warn: "var(--amber, #e8a13a)", neutral: "var(--ink-4)",
};

function VerdictPill({ verdict }) {
  const c = VERDICT_COLOR[verdict] || "var(--ink-4)";
  return (
    <span style={{
      fontSize: 10, fontWeight: 700, letterSpacing: "0.04em", padding: "3px 8px",
      borderRadius: 6, color: c, border: `1px solid ${c}`, background: "transparent",
    }}>{verdict || "—"}</span>
  );
}

function PickCard({ pick, onSelect }) {
  const inRange = pick.in_accumulation_range;
  return (
    <motion.button
      onClick={() => onSelect?.(pick.ticker)}
      initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
      whileHover={{ y: -3 }}
      className="glass-panel"
      style={{
        textAlign: "left", padding: 16, cursor: "pointer", border: "1px solid var(--line)",
        display: "flex", flexDirection: "column", gap: 10, width: "100%",
      }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8, minWidth: 0 }}>
          <span className="mono" style={{
            fontSize: 11, color: "var(--ink-4)", fontWeight: 700, flexShrink: 0,
            width: 22, height: 22, borderRadius: 6, background: "var(--panel-2)",
            display: "inline-flex", alignItems: "center", justifyContent: "center",
          }}>{pick.rank}</span>
          <div style={{ minWidth: 0 }}>
            <div className="mono" style={{ fontSize: 13, fontWeight: 600, color: "var(--ink)", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
              {pick.ticker?.replace(/\.(NS|BO)$/, "")}
            </div>
            <div style={{ fontSize: 11, color: "var(--ink-4)", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", maxWidth: 160 }}>
              {pick.company_name || pick.sector || ""}
            </div>
          </div>
        </div>
        <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-end", gap: 4 }}>
          <VerdictPill verdict={pick.verdict} />
          <span className="mono" style={{ fontSize: 15, fontWeight: 600, color: "var(--ink)" }}>
            {pick.orve_score != null ? fmtNum(pick.orve_score, 0) : "—"}
          </span>
        </div>
      </div>

      {/* price / fair value / upside */}
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", fontSize: 11 }}>
        {pick.current_price != null && (
          <span style={{ color: "var(--ink-3)" }}>Price <b className="mono" style={{ color: "var(--ink)" }}>₹{fmtNum(pick.current_price, 0)}</b></span>
        )}
        {pick.fair_value != null && (
          <span style={{ color: "var(--ink-3)" }}>Fair <b className="mono" style={{ color: "var(--ink)" }}>₹{fmtNum(pick.fair_value, 0)}</b></span>
        )}
        {pick.upside_pct != null && (
          <span style={{ color: pick.upside_pct >= 0 ? "var(--up)" : "var(--down)", display: "inline-flex", alignItems: "center", gap: 2 }}>
            <TrendingUp size={11} />{fmtPct(Math.abs(pick.upside_pct))} {pick.upside_pct >= 0 ? "upside" : "downside"}
          </span>
        )}
      </div>

      {/* accumulation range */}
      {pick.accumulation_below != null && (
        <div style={{
          fontSize: 11, display: "flex", alignItems: "center", gap: 6,
          color: inRange ? "var(--up)" : "var(--ink-3)",
        }}>
          <Target size={12} />
          {inRange
            ? <span>In range — math supports accumulating below ₹{fmtNum(pick.accumulation_below, 0)}</span>
            : <span>Math supports below ₹{fmtNum(pick.accumulation_below, 0)}</span>}
        </div>
      )}

      {/* why */}
      {pick.why && (
        <p style={{ fontSize: 11.5, color: "var(--ink-3)", lineHeight: 1.5, margin: 0 }}>{pick.why}</p>
      )}

      {/* flip triggers */}
      {pick.flip_triggers?.length > 0 && (
        <div style={{ borderTop: "1px solid var(--line)", paddingTop: 8 }}>
          <div className="eyebrow" style={{ marginBottom: 4, display: "flex", alignItems: "center", gap: 4 }}>
            <AlertCircle size={11} /> What would change the call
          </div>
          <ul style={{ margin: 0, paddingLeft: 16, display: "flex", flexDirection: "column", gap: 3 }}>
            {pick.flip_triggers.slice(0, 3).map((t, i) => (
              <li key={i} style={{ fontSize: 10.5, color: "var(--ink-4)", lineHeight: 1.4 }}>{t}</li>
            ))}
          </ul>
        </div>
      )}

      {/* signal chips */}
      <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
        {pick.horizon_years && (
          <span style={{ fontSize: 10, color: "var(--ink-4)", display: "inline-flex", alignItems: "center", gap: 3 }}>
            <Clock size={10} />{pick.horizon_years}-yr thesis
          </span>
        )}
        {pick.delivery_signal && pick.delivery_signal !== "INSUFFICIENT" && (
          <span style={{ fontSize: 10, color: TONE_COLOR[pick.delivery_tone] || "var(--ink-4)" }}>
            {pick.delivery_signal.toLowerCase()}
          </span>
        )}
        {pick.beats_fd === true && (
          <span style={{ fontSize: 10, color: "var(--up)" }}>beats FD</span>
        )}
      </div>
    </motion.button>
  );
}

export default function TopPicks({ onSelectTicker }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  async function load() {
    setLoading(true); setError(null);
    try {
      setData(await getTopPicks(24));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't load Top Picks");
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => { load(); }, []);

  const picks = data?.picks || [];
  const isSnapshot = data?.source === "snapshot";

  return (
    <div style={{ padding: "8px 4px 40px" }}>
      <MorningBrief onSelectTicker={onSelectTicker} />
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Sparkles size={18} style={{ color: "var(--accent, var(--up))" }} />
          <h2 className="serif" style={{ fontSize: 20, fontWeight: 500, margin: 0 }}>Top Picks</h2>
        </div>
        <button onClick={load} disabled={loading} className="ghost-btn"
          style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: 12,
                   border: "1px solid var(--line-strong)", background: "var(--card-bg)",
                   color: "var(--ink)", padding: "6px 10px", borderRadius: 8, cursor: "pointer" }}>
          <RefreshCw size={13} className={loading ? "spin" : ""} /> Refresh
        </button>
      </div>
      <p style={{ fontSize: 12, color: "var(--ink-3)", margin: "0 0 6px", lineHeight: 1.5 }}>
        The model's best-rated stocks, each with the accumulation range the math supports and what
        would change the call. Descriptive, conditional on your assumptions — you decide.
      </p>
      {isSnapshot && (
        <p style={{ fontSize: 11, color: "var(--ink-4)", margin: "0 0 14px" }}>
          Showing stocks you've already analysed, ranked by ORVE Score. The full nightly market-wide
          scan lights up once the price pipeline is live.
        </p>
      )}

      {loading && <div className="eyebrow" style={{ padding: 24, textAlign: "center", color: "var(--ink-4)" }}>Loading picks…</div>}
      {error && <div style={{ padding: 16, color: "var(--down)", fontSize: 13 }}>{error}</div>}
      {!loading && !error && picks.length === 0 && (
        <div style={{ padding: 32, textAlign: "center", color: "var(--ink-4)", fontSize: 13 }}>
          No picks yet. Analyse a few stocks and they'll be ranked here.
        </div>
      )}

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(280px, 1fr))", gap: 12, marginTop: 12 }}>
        {picks.map((p) => <PickCard key={p.ticker} pick={p} onSelect={onSelectTicker} />)}
      </div>
    </div>
  );
}
