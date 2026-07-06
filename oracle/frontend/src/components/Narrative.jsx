import { useState, useEffect } from "react";
import { getNarrative, getConcallSummaries, refreshConcall } from "../api";
import { fmtBigMoney, fmtNum, fmtPct } from "../format";
import { Panel, GuardBadge } from "./ui";
import { GlassCard } from "./ui/glass-card";
import { motion } from "./motion";
import { Building2, Shield, AlertTriangle, Eye, HelpCircle, RefreshCw, ExternalLink } from "lucide-react";

// ── Section card icons keyed by heading keyword ──────────────────────────────
const SECTION_ICONS = {
  "business":     { Icon: Building2, color: "#63b3ed" },
  "economic":     { Icon: Building2, color: "#63b3ed" },
  "competitive":  { Icon: Shield,    color: "#9ae6b4" },
  "moat":         { Icon: Shield,    color: "#9ae6b4" },
  "risk":         { Icon: AlertTriangle, color: "#f6ad55" },
  "reward":       { Icon: AlertTriangle, color: "#f6ad55" },
  "watch":        { Icon: Eye,       color: "#b794f6" },
  "catalyst":     { Icon: Eye,       color: "#b794f6" },
};

function sectionMeta(heading) {
  const lower = (heading || "").toLowerCase();
  for (const [keyword, meta] of Object.entries(SECTION_ICONS)) {
    if (lower.includes(keyword)) return meta;
  }
  return { Icon: HelpCircle, color: "var(--ink-4)" };
}

// ── Parse markdown into [{heading, body}] and render as cards ────────────────
function NarrativeCards({ text }) {
  const hasHeadings = /^#{1,3}\s+/m.test(text);
  if (!hasHeadings) {
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        <motion.div
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          style={{
            padding: "14px 16px",
            background: "var(--panel-2)",
            borderRadius: "var(--radius)",
            border: "1px solid var(--line)",
          }}
        >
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
    if (heading && body) {
      acc.push({ heading, body });
    } else if (!heading && body && acc.length > 0) {
      acc[acc.length - 1].body += " " + body;
    } else if (!heading && body) {
      acc.push({ heading: null, body });
    }
    return acc;
  }, []);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {sections.map(({ heading, body }, i) => {
        const { Icon, color } = sectionMeta(heading);
        return (
          <motion.div
            key={i}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.22, delay: i * 0.05 }}
            style={{
              padding: "14px 16px",
              background: "var(--panel-2)",
              borderRadius: "var(--radius)",
              border: "1px solid var(--line)",
            }}
          >
            {heading && (
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
                <Icon size={14} style={{ color, flexShrink: 0 }} />
                <span style={{ fontSize: 12, fontWeight: 700, color: "var(--ink)", textTransform: "uppercase", letterSpacing: "0.06em" }}>
                  {heading}
                </span>
              </div>
            )}
            <p style={{ margin: 0, fontSize: 13, lineHeight: 1.75, color: "var(--ink-2)" }}>{body}</p>
          </motion.div>
        );
      })}
    </div>
  );
}

function fmtLabel(s) {
    return (s || "").replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
}

function buildComputedNumbers(data) {
    const cur = data.currency === "INR" ? "₹" : data.currency;
    const f = data.fundamentals || {};
    const m = data.multiples || {};
    return {
        archetype: fmtLabel(data.archetype),
        archetype_reason: data.archetype_reason,
        primary_method: fmtLabel(data.primary_method),
        current_price: `${cur} ${fmtNum(data.current_price)}`,
        intrinsic_value_bear: `${cur} ${fmtNum(data.blended.bear, 0)}`,
        intrinsic_value_base: `${cur} ${fmtNum(data.blended.base, 0)}`,
        intrinsic_value_bull: `${cur} ${fmtNum(data.blended.bull, 0)}`,
        upside_pct_vs_base: fmtPct(data.blended.upside_pct_base),
        margin_of_safety_pct: fmtPct(data.blended.margin_of_safety_pct),
        trailing_pe: fmtNum(f.trailing_pe),
        trailing_eps: fmtNum(f.trailing_eps),
        book_value_per_share: fmtNum(f.book_value),
        pe_historical_avg: fmtNum(m.pe_historical_avg),
        ev_ebitda: fmtNum(m.ev_ebitda_current),
        price_to_book: fmtNum(m.pb_current),
        return_on_equity: f.return_on_equity != null ? fmtPct(f.return_on_equity * 100) : "N/A",
        debt_to_equity: fmtNum(f.debt_to_equity),
        revenue_cagr_3yr: f.revenue_cagr_3y != null ? fmtPct(f.revenue_cagr_3y * 100) : "N/A",
        earnings_cagr_3yr: f.earnings_cagr_3y != null ? fmtPct(f.earnings_cagr_3y * 100) : "N/A",
        market_cap: fmtBigMoney(f.market_cap, cur),
        shares_outstanding: fmtNum(f.shares_outstanding),
        total_debt: fmtBigMoney(f.total_debt, cur),
        total_cash: fmtBigMoney(f.total_cash, cur),
        rsi_period: "14",
        rsi_14: fmtNum(data.signals.find((s) => s.name.startsWith("RSI"))?.value),
        macd_histogram: fmtNum(data.signals.find((s) => s.name.startsWith("MACD"))?.value),
    };
}

function DeltaChip({ label, type }) {
  const cfg = {
    new:        { color: "#60a5fa", bg: "rgba(96,165,250,0.10)", icon: "+" },
    dropped:    { color: "var(--down)", bg: "rgba(239,68,68,0.08)", icon: "−" },
    intensified:{ color: "var(--up)", bg: "rgba(34,197,94,0.08)", icon: "↑" },
    retreated:  { color: "#f59e0b", bg: "rgba(245,158,11,0.08)", icon: "↓" },
    red_flag:   { color: "var(--down)", bg: "rgba(239,68,68,0.12)", icon: "⚠" },
  }[type] || { color: "var(--ink-3)", bg: "var(--panel-2)", icon: "" };
  return (
    <span style={{
      fontSize: 10, fontWeight: 600, padding: "2px 8px", borderRadius: 4,
      color: cfg.color, background: cfg.bg, display: "inline-flex", alignItems: "center", gap: 3,
    }}>
      <span style={{ opacity: 0.7 }}>{cfg.icon}</span>{label}
    </span>
  );
}

function ConcallCard({ summary }) {
  const s = summary.summary || null;
  const bullets = s?.summary_bullets || [];
  const newThemes = s?.new_themes || [];
  const dropped = s?.dropped_themes || [];
  const intensified = s?.intensified || [];
  const retreated = s?.retreated || [];
  const redFlags = s?.red_flags || [];
  const guidance = s?.guidance;

  const cleanSubject = (summary.doc_subject || "").replace(/^Announcement under Regulation\s+\d+[^-]*-\s*/i, "");

  return (
    <div style={{
      background: "var(--panel-2)", borderRadius: 10, padding: "16px 20px",
      marginBottom: 12, border: "1px solid var(--panel-3)",
    }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 10 }}>
        <span style={{ fontWeight: 700, fontSize: 13, color: "var(--ink)" }}>{summary.quarter}</span>
        <span style={{ fontSize: 11, color: "var(--ink-5)" }}>{summary.doc_date || summary.date}</span>
      </div>

      {cleanSubject && (
        <div style={{ fontSize: 11, color: "var(--ink-3)", marginBottom: 10, fontWeight: 500 }}>{cleanSubject}</div>
      )}

      {bullets.length > 0 && (
        <ul style={{ margin: "0 0 10px 0", padding: "0 0 0 16px", fontSize: 12, color: "var(--ink-2)", lineHeight: 1.7 }}>
          {bullets.map((b, i) => <li key={i}>{b}</li>)}
        </ul>
      )}

      {!s && summary.pdf_url && (
        <a
          href={summary.pdf_url}
          target="_blank"
          rel="noopener noreferrer"
          style={{
            display: "inline-flex", alignItems: "center", gap: 6,
            marginTop: 4, padding: "7px 14px",
            background: "rgba(99,179,237,0.1)", border: "1px solid rgba(99,179,237,0.25)",
            borderRadius: 7, fontSize: 12, fontWeight: 600,
            color: "#63b3ed", textDecoration: "none",
          }}
        >
          <ExternalLink size={12} /> View on NSE
        </a>
      )}

      {!s && !summary.pdf_url && (
        <div style={{ fontSize: 12, color: "var(--ink-5)", fontStyle: "italic" }}>
          No transcript link available.
        </div>
      )}

      {guidance && (
        <div style={{ fontSize: 12, color: "#818cf8", marginBottom: 8, fontStyle: "italic" }}>
          Guidance: {guidance}
        </div>
      )}

      {(newThemes.length + dropped.length + intensified.length + retreated.length + redFlags.length) > 0 && (
        <div style={{ display: "flex", flexWrap: "wrap", gap: 5, marginTop: 8 }}>
          {newThemes.map((t, i) => <DeltaChip key={i} label={t} type="new" />)}
          {intensified.map((t, i) => <DeltaChip key={i} label={t} type="intensified" />)}
          {retreated.map((t, i) => <DeltaChip key={i} label={t} type="retreated" />)}
          {dropped.map((t, i) => <DeltaChip key={i} label={t} type="dropped" />)}
          {redFlags.map((t, i) => <DeltaChip key={i} label={t} type="red_flag" />)}
        </div>
      )}
    </div>
  );
}

function ConcallSection({ ticker }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!ticker) return;
    setLoading(true);
    getConcallSummaries(ticker)
      .then(d => { setData(d); setLoading(false); })
      .catch(() => setLoading(false));
  }, [ticker]);

  async function handleRefresh() {
    setRefreshing(true);
    setError(null);
    try {
      const result = await refreshConcall(ticker);
      // Refresh returned the stored summaries — reload from DB to get full list
      const fresh = await getConcallSummaries(ticker);
      setData(fresh);
      const status = result.fetch_status;
      if (!fresh.summaries || fresh.summaries.length === 0) {
        if (status === "api_error") {
          setError("Couldn't reach BSE — their API may be temporarily down. This is on our end, not yours. Try again in a few minutes.");
        } else if (status === "not_found") {
          setError("This stock wasn't found in BSE's equity listings. It may be SME-listed, recently delisted, or only traded on NSE. We're working on expanding coverage.");
        } else {
          setError("No concall filings found on BSE for this ticker yet. Try again after the next results season.");
        }
      }
    } catch {
      setError("Fetch failed — BSE may be temporarily unavailable. This is on our end. Try again in a minute.");
    }
    setRefreshing(false);
  }

  const summaries = data?.summaries || [];

  return (
    <GlassCard>
      <Panel label="Management Commentary — Concall Digest">
        <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 12 }}>
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            style={{
              display: "flex", alignItems: "center", gap: 5,
              fontSize: 11, fontWeight: 600, cursor: "pointer",
              background: "var(--panel-2)", border: "1px solid var(--panel-3)",
              color: "var(--ink-3)", borderRadius: 6, padding: "4px 12px",
            }}
          >
            <RefreshCw size={11} style={{ animation: refreshing ? "spin 1s linear infinite" : "none" }} />
            {refreshing ? "Fetching…" : "Fetch latest"}
          </button>
        </div>

        {loading && (
          <div style={{ color: "var(--ink-4)", fontSize: 12, textAlign: "center", padding: 20 }}>
            Loading concall summaries…
          </div>
        )}

        {error && (
          <div style={{ fontSize: 12, color: "var(--down)", background: "rgba(239,68,68,0.07)", border: "1px solid rgba(239,68,68,0.18)", borderRadius: 7, padding: "8px 12px", marginBottom: 12 }}>
            {error}
          </div>
        )}

        {!loading && summaries.length === 0 && !error && (
          <div style={{ color: "var(--ink-4)", fontSize: 12, textAlign: "center", padding: 24 }}>
            No filings found yet. Click "Fetch latest" to search BSE for concall transcripts.
          </div>
        )}

        {summaries.map(s => <ConcallCard key={s.id} summary={s} />)}

        {summaries.length > 0 && (
          <div style={{ fontSize: 10, color: "var(--ink-5)", marginTop: 8, lineHeight: 1.6 }}>
            Chip legend: <span style={{ color: "#60a5fa" }}>+ new theme</span> ·{" "}
            <span style={{ color: "var(--up)" }}>↑ intensified</span> ·{" "}
            <span style={{ color: "#f59e0b" }}>↓ retreated</span> ·{" "}
            <span style={{ color: "var(--down)" }}>− dropped · ⚠ red flag</span>
          </div>
        )}
      </Panel>
    </GlassCard>
  );
}

export default function Narrative({ data }) {
    const [text, setText] = useState(null);
    const [guard, setGuard] = useState(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState(null);
    async function generate() {
        setLoading(true);
        setError(null);
        try {
            const result = await getNarrative(data.ticker, buildComputedNumbers(data));
            setText(result.narrative);
            setGuard(result.guard);
        }
        catch (e) {
            const raw = e instanceof Error ? e.message : String(e);
            console.error("Narrative generation failed:", raw);
            const isAuth = raw.includes("401") || raw.toLowerCase().includes("api key") || raw.toLowerCase().includes("invalid key");
            const isRate = raw.includes("429") || raw.toLowerCase().includes("rate limit");
            setError(
              isAuth ? "Narrative generation is unavailable — the LLM service is not configured." :
              isRate ? "The narrative service is temporarily busy. Try again in a moment." :
              "Narrative generation failed. Please try again."
            );
        }
        finally {
            setLoading(false);
        }
    }
    return (<div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
      >
        <GlassCard>
          <Panel label="Narrative · one LLM call, words only" aside={<button onClick={generate} disabled={loading} style={{
                    background: loading ? "var(--panel-2)" : "var(--card-bg)",
                    color: loading ? "var(--ink-4)" : "var(--ink)",
                    border: loading ? "1px solid var(--line-strong)" : "1px solid var(--line-strong)",
                    borderRadius: 6,
                    padding: "7px 16px",
                    cursor: loading ? "default" : "pointer",
                    fontWeight: 600,
                    fontSize: 12.5,
                    fontFamily: "var(--sans)",
                    transition: "all 150ms ease",
                }}
                onMouseEnter={e => { if (!loading) { e.currentTarget.style.background = "var(--panel-hover)"; e.currentTarget.style.borderColor = "var(--ink-3)"; }}}
                onMouseLeave={e => { if (!loading) { e.currentTarget.style.background = "var(--card-bg)"; e.currentTarget.style.borderColor = "var(--line-strong)"; }}}>
                {loading ? "Writing…" : text ? "Regenerate" : "Generate narrative"}
              </button>}>
            <p style={{ fontSize: 12.5, color: "var(--ink-3)", lineHeight: 1.6, margin: 0, maxWidth: 720 }}>
              The model writes the business overview, moat, risks and catalysts from the numbers already computed in Python on
              the other tabs. It is never asked to calculate — every figure below was handed to it, not invented by it.
            </p>
            {error && (<div style={{ color: "var(--down)", background: "var(--down-dim)", border: "1px solid var(--down)", borderRadius: 4, padding: 12, marginTop: 14, fontSize: 12.5, lineHeight: 1.5 }}>
                {error}
              </div>)}
          </Panel>
        </GlassCard>
      </motion.div>

      {loading && !text && (<GlassCard>
          <Panel>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {[90, 70, 80, 60].map((w, i) => (<div key={i} style={{ height: 12, width: `${w}%`, background: "var(--panel-2)", borderRadius: 3, animation: "oracle-fade 0.6s ease-in-out infinite alternate" }} />))}
            </div>
          </Panel>
        </GlassCard>)}

      {text && (<motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
        >
          <GlassCard>
            <Panel label={`${data.company_name} · narrative`}>
              {guard && !guard.ok ? (
                <div style={{ padding: "16px 0", textAlign: "center" }}>
                  <div style={{ fontSize: 13, color: "var(--warn)", marginBottom: 8, fontWeight: 600 }}>
                    Hallucinated numbers detected — narrative blocked
                  </div>
                  <div style={{ fontSize: 11.5, color: "var(--ink-3)", lineHeight: 1.5 }}>
                    The model invented figures not in our computation:{' '}
                    <span className="mono" style={{ color: "var(--down)" }}>{guard.unverified.join(", ")}</span>
                  </div>
                  <button onClick={generate} disabled={loading} style={{
                    marginTop: 14, background: "var(--card-bg)", color: "var(--ink)",
                    border: "1px solid var(--line-strong)", borderRadius: 6,
                    padding: "7px 16px", cursor: "pointer", fontWeight: 600, fontSize: 12.5,
                  }}>
                    Retry
                  </button>
                </div>
              ) : (
                <>
                  <NarrativeCards text={text} />
                  {guard && <GuardBadge ok={guard.ok} unverified={guard.unverified} />}
                </>
              )}
            </Panel>
          </GlassCard>
        </motion.div>)}

      {data?.ticker && (
        <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25, delay: 0.2 }}>
          <ConcallSection ticker={data.ticker} />
        </motion.div>
      )}
    </div>);
}
