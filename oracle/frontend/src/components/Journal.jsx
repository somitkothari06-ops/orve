import { useEffect, useState, useCallback } from "react";
import { BookOpen, Trash2, AlertTriangle, X, TrendingUp } from "lucide-react";
import { getJournal, createJournalEntry, deleteJournalEntry, markJournalReviewed, getAntiPortfolio, getAssumptionOutcomes, getScorecard } from "../api";
import { fmtNum } from "../format";

const ACTION_COLOR = { BUY: "var(--up)", SELL: "var(--down)", WATCH: "var(--ink-3)" };
const ACTION_BG = { BUY: "rgba(34,197,94,0.10)", SELL: "rgba(239,68,68,0.10)", WATCH: "rgba(148,163,184,0.10)" };
const REVIEW_MILESTONES = [30, 90, 180];

function dueForReview(entry) {
  if (!entry.created_at) return false;
  const age = entry.age_days || 0;
  if (entry.reviewed_at) {
    const lastReview = new Date(entry.reviewed_at);
    const daysSinceReview = Math.floor((Date.now() - lastReview) / 86400000);
    return REVIEW_MILESTONES.some(m => age >= m && daysSinceReview > 7);
  }
  return REVIEW_MILESTONES.some(m => age >= m);
}

function Chip({ label, color, bg }) {
  return (
    <span style={{
      fontSize: 10, fontWeight: 700, letterSpacing: "0.07em", textTransform: "uppercase",
      color, background: bg, borderRadius: 4, padding: "2px 7px",
    }}>{label}</span>
  );
}

function DriverTag({ text }) {
  return (
    <span style={{
      fontSize: 11, color: "var(--ink-3)", background: "var(--panel-2)",
      borderRadius: 4, padding: "2px 8px", display: "inline-block",
    }}>{text}</span>
  );
}

// ---------- Log Decision Modal ----------
function LogModal({ ticker, companyName, prefill, onClose, onSaved }) {
  const [action, setAction] = useState(prefill?.action || "BUY");
  const [price, setPrice] = useState(prefill?.price_at_decision ? String(prefill.price_at_decision) : "");
  const [quantity, setQuantity] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);

  async function handleSave() {
    setSaving(true);
    try {
      await createJournalEntry({
        ticker,
        company_name: companyName,
        action,
        price_at_decision: price ? parseFloat(price) : null,
        quantity: quantity ? parseFloat(quantity) : null,
        orve_score: prefill?.orve_score ?? null,
        verdict: prefill?.verdict ?? null,
        fair_value: prefill?.fair_value ?? null,
        margin_of_safety_pct: prefill?.margin_of_safety_pct ?? null,
        drivers: prefill?.drivers ?? null,
        triggers: prefill?.triggers ?? null,
        pillars: prefill?.pillars ?? null,
        notes: notes || null,
      });
      onSaved?.();
      onClose?.();
    } finally {
      setSaving(false);
    }
  }

  return (
    <div style={{
      position: "fixed", inset: 0, background: "rgba(0,0,0,0.6)", zIndex: 1000,
      display: "flex", alignItems: "center", justifyContent: "center", padding: 24,
    }} onClick={onClose}>
      <div
        style={{
          background: "var(--bg)", border: "1px solid var(--panel-3)", borderRadius: 14,
          padding: 28, width: "100%", maxWidth: 460, maxHeight: "90vh", overflowY: "auto",
        }}
        onClick={e => e.stopPropagation()}
      >
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 20 }}>
          <div>
            <div className="serif" style={{ fontSize: 16, fontWeight: 700, color: "var(--ink)" }}>Log Decision</div>
            <div style={{ fontSize: 12, color: "var(--ink-4)" }}>{companyName || ticker}</div>
          </div>
          <button onClick={onClose} style={{ background: "none", border: "none", cursor: "pointer", color: "var(--ink-4)" }}>
            <X size={18} />
          </button>
        </div>

        {/* Action */}
        <div style={{ marginBottom: 16 }}>
          <div style={{ fontSize: 11, color: "var(--ink-4)", marginBottom: 8, textTransform: "uppercase", letterSpacing: "0.05em" }}>Action</div>
          <div style={{ display: "flex", gap: 8 }}>
            {["BUY", "WATCH", "SELL"].map(a => (
              <button
                key={a}
                onClick={() => setAction(a)}
                style={{
                  flex: 1, padding: "8px 0", borderRadius: 8, cursor: "pointer", fontSize: 12, fontWeight: 700,
                  border: "1px solid",
                  borderColor: action === a ? ACTION_COLOR[a] : "var(--panel-3)",
                  background: action === a ? ACTION_BG[a] : "transparent",
                  color: action === a ? ACTION_COLOR[a] : "var(--ink-4)",
                }}
              >{a}</button>
            ))}
          </div>
        </div>

        {/* Price + Qty */}
        <div style={{ display: "flex", gap: 12, marginBottom: 16 }}>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: 11, color: "var(--ink-4)", marginBottom: 6, textTransform: "uppercase", letterSpacing: "0.05em" }}>Price (₹)</div>
            <input
              type="number" value={price} onChange={e => setPrice(e.target.value)}
              placeholder={prefill?.price_at_decision ? String(Math.round(prefill.price_at_decision)) : "e.g. 1304"}
              style={{
                width: "100%", background: "var(--panel-2)", border: "1px solid var(--panel-3)",
                borderRadius: 8, padding: "8px 12px", color: "var(--ink)", fontSize: 13,
              }}
            />
          </div>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: 11, color: "var(--ink-4)", marginBottom: 6, textTransform: "uppercase", letterSpacing: "0.05em" }}>Qty (shares)</div>
            <input
              type="number" value={quantity} onChange={e => setQuantity(e.target.value)}
              placeholder="optional"
              style={{
                width: "100%", background: "var(--panel-2)", border: "1px solid var(--panel-3)",
                borderRadius: 8, padding: "8px 12px", color: "var(--ink)", fontSize: 13,
              }}
            />
          </div>
        </div>

        {/* Pre-filled thesis snapshot */}
        {(prefill?.drivers?.length > 0 || prefill?.orve_score != null) && (
          <div style={{ background: "var(--panel-2)", borderRadius: 8, padding: "12px 14px", marginBottom: 16 }}>
            <div style={{ fontSize: 11, color: "var(--ink-4)", marginBottom: 8, textTransform: "uppercase", letterSpacing: "0.05em" }}>Thesis snapshot (auto-filled)</div>
            {prefill.orve_score != null && (
              <div style={{ fontSize: 12, color: "var(--ink-3)", marginBottom: 6 }}>
                ORVE Score <strong>{Math.round(prefill.orve_score)}</strong>
                {prefill.verdict && <> · verdict <strong>{prefill.verdict}</strong></>}
                {prefill.margin_of_safety_pct != null && isFinite(prefill.margin_of_safety_pct) && <span> · MoS <strong>{prefill.margin_of_safety_pct > 0 ? "+" : ""}{Math.round(prefill.margin_of_safety_pct)}%</strong></span>}
              </div>
            )}
            {prefill.drivers?.length > 0 && (
              <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
                {prefill.drivers.map((d, i) => (
                  <DriverTag key={i} text={typeof d === "string" ? d : (d?.label || d?.metric || JSON.stringify(d))} />
                ))}
              </div>
            )}
          </div>
        )}

        {/* Notes */}
        <div style={{ marginBottom: 20 }}>
          <div style={{ fontSize: 11, color: "var(--ink-4)", marginBottom: 6, textTransform: "uppercase", letterSpacing: "0.05em" }}>Your reasoning (optional)</div>
          <textarea
            value={notes} onChange={e => setNotes(e.target.value)}
            placeholder="Why now? What would change your mind?"
            rows={3}
            style={{
              width: "100%", background: "var(--panel-2)", border: "1px solid var(--panel-3)",
              borderRadius: 8, padding: "10px 12px", color: "var(--ink)", fontSize: 13,
              resize: "vertical", fontFamily: "inherit",
            }}
          />
        </div>

        <button
          onClick={handleSave} disabled={saving}
          style={{
            width: "100%", padding: "11px 0", borderRadius: 8, cursor: saving ? "not-allowed" : "pointer",
            background: saving ? "var(--panel-2)" : ACTION_COLOR[action],
            color: saving ? "var(--ink-4)" : "var(--bg)",
            border: "none", fontSize: 13, fontWeight: 700,
          }}
        >{saving ? "Saving…" : `Log ${action}`}</button>
      </div>
    </div>
  );
}

// ---------- Single Journal Entry Card ----------
function EntryCard({ entry, onDelete, onReviewed, onSelectTicker, onSellThesis }) {
  const due = dueForReview(entry);
  const ageLabel = entry.age_days != null
    ? entry.age_days < 30 ? `${entry.age_days}d ago`
      : entry.age_days < 365 ? `${Math.round(entry.age_days / 30)}mo ago`
      : `${(entry.age_days / 365).toFixed(1)}yr ago`
    : "";

  return (
    <div style={{
      background: "var(--panel)",
      border: due ? "1px solid rgba(251,191,36,0.35)" : "1px solid var(--panel-2)",
      borderRadius: 10, padding: "16px 20px", marginBottom: 10,
    }}>
      <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 8 }}>
        <div style={{ flex: 1 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6 }}>
            <Chip label={entry.action} color={ACTION_COLOR[entry.action]} bg={ACTION_BG[entry.action]} />
            <button
              onClick={() => onSelectTicker?.(entry.ticker)}
              style={{ background: "none", border: "none", cursor: "pointer", padding: 0 }}
            >
              <span style={{ fontWeight: 700, fontSize: 14, color: "var(--ink)" }}>
                {entry.ticker.replace(".NS", "").replace(".BO", "")}
              </span>
            </button>
            {entry.company_name && (
              <span style={{ fontSize: 12, color: "var(--ink-4)" }}>{entry.company_name}</span>
            )}
            <span style={{ fontSize: 11, color: "var(--ink-5)", marginLeft: "auto" }}>{ageLabel}</span>
          </div>

          {/* Key numbers */}
          <div style={{ display: "flex", gap: 16, fontSize: 12, color: "var(--ink-3)", marginBottom: 8, flexWrap: "wrap" }}>
            {entry.price_at_decision != null && (
              <span>At ₹{fmtNum(entry.price_at_decision, 0)}</span>
            )}
            {entry.orve_score != null && (
              <span>Score {Math.round(entry.orve_score)} · {entry.verdict}</span>
            )}
            {entry.fair_value != null && (
              <span>Fair value ₹{fmtNum(entry.fair_value, 0)}</span>
            )}
            {entry.margin_of_safety_pct != null && (
              <span>MoS {entry.margin_of_safety_pct > 0 ? "+" : ""}{Math.round(entry.margin_of_safety_pct)}%</span>
            )}
          </div>

          {/* Drivers */}
          {entry.drivers?.length > 0 && (
            <div style={{ display: "flex", flexWrap: "wrap", gap: 4, marginBottom: 6 }}>
              {entry.drivers.map((d, i) => <DriverTag key={i} text={d} />)}
            </div>
          )}

          {/* Notes */}
          {entry.notes && (
            <div style={{ fontSize: 12, color: "var(--ink-3)", fontStyle: "italic", marginTop: 6 }}>
              "{entry.notes}"
            </div>
          )}

          {/* Review nudge */}
          {due && (
            <div style={{
              display: "flex", alignItems: "center", gap: 6,
              marginTop: 10, padding: "6px 10px", borderRadius: 6,
              background: "rgba(251,191,36,0.08)", border: "1px solid rgba(251,191,36,0.2)",
            }}>
              <AlertTriangle size={12} style={{ color: "#fbbf24", flexShrink: 0 }} />
              <span style={{ fontSize: 11, color: "#fbbf24" }}>
                {entry.age_days}d since you logged this — time to review. Are your thesis drivers still intact?
              </span>
              <button
                onClick={() => onReviewed(entry.id)}
                style={{
                  marginLeft: "auto", fontSize: 10, fontWeight: 700, cursor: "pointer",
                  background: "rgba(251,191,36,0.15)", border: "1px solid rgba(251,191,36,0.3)",
                  color: "#fbbf24", borderRadius: 4, padding: "2px 8px", whiteSpace: "nowrap",
                }}
              >Mark reviewed</button>
            </div>
          )}

          {/* Sell-thesis prompt */}
          {entry.sell_review_needed && (
            <div style={{
              display: "flex", alignItems: "flex-start", gap: 6,
              marginTop: 8, padding: "8px 10px", borderRadius: 6,
              background: "rgba(239,68,68,0.06)", border: "1px solid rgba(239,68,68,0.18)",
            }}>
              <TrendingUp size={12} style={{ color: "var(--up)", flexShrink: 0, marginTop: 1 }} />
              <div style={{ flex: 1 }}>
                <span style={{ fontSize: 11, color: "var(--up)", fontWeight: 600 }}>
                  Up {entry.current_return_pct > 0 ? "+" : ""}{entry.current_return_pct}% since you bought.
                </span>
                <span style={{ fontSize: 11, color: "var(--ink-4)", marginLeft: 4 }}>
                  Your original margin of safety no longer exists. What's your reason for holding?
                </span>
              </div>
              <button
                onClick={() => onSellThesis?.(entry)}
                style={{
                  fontSize: 10, fontWeight: 700, cursor: "pointer", whiteSpace: "nowrap",
                  background: "rgba(239,68,68,0.12)", border: "1px solid rgba(239,68,68,0.25)",
                  color: "var(--down)", borderRadius: 4, padding: "2px 8px",
                }}
              >Log sell thesis</button>
            </div>
          )}
        </div>

        <button
          onClick={() => onDelete(entry.id)}
          style={{ background: "none", border: "none", cursor: "pointer", color: "var(--ink-5)", padding: 4, flexShrink: 0 }}
        >
          <Trash2 size={14} />
        </button>
      </div>
    </div>
  );
}

// ---------- Anti-Portfolio Section ----------
function AntiPortfolio({ onSelectTicker }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [show, setShow] = useState(false);

  useEffect(() => {
    getAntiPortfolio()
      .then(d => { setData(d); setLoading(false); })
      .catch(() => setLoading(false));
  }, []);

  const stocks = data?.stocks || [];
  if (!loading && stocks.length === 0) return null;

  return (
    <div style={{ marginTop: 40 }}>
      <div
        style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12, cursor: "pointer" }}
        onClick={() => setShow(s => !s)}
      >
        <span className="eyebrow" style={{ fontSize: 11, color: "var(--ink-4)" }}>
          Anti-Portfolio — stocks you looked at but passed on ({stocks.length})
        </span>
        <span style={{ fontSize: 10, color: "var(--ink-5)" }}>{show ? "▲" : "▼"}</span>
      </div>
      {show && (
        <div style={{ overflowX: "auto" }}>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
            <thead>
              <tr style={{ borderBottom: "1px solid var(--panel-3)", textAlign: "left" }}>
                {["Stock", "Verdict then", "Score", "First looked", "Price then", "Price now", "Return"].map(h => (
                  <th key={h} style={{ padding: "6px 0", color: "var(--ink-4)", fontWeight: 500 }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {stocks.map(s => (
                <tr
                  key={s.ticker}
                  style={{ borderBottom: "1px solid var(--panel-2)", cursor: "pointer" }}
                  onClick={() => onSelectTicker?.(s.ticker)}
                >
                  <td style={{ padding: "8px 0" }}>
                    <div style={{ fontWeight: 600, color: "var(--ink)" }}>{s.ticker.replace(".NS","").replace(".BO","")}</div>
                    <div style={{ fontSize: 10, color: "var(--ink-4)" }}>{s.company_name}</div>
                  </td>
                  <td>
                    <span style={{
                      fontSize: 10, fontWeight: 700, padding: "1px 6px", borderRadius: 3,
                      color: s.verdict_then === "BUY" ? "var(--up)" : s.verdict_then === "AVOID" ? "var(--down)" : "var(--ink-3)",
                      background: s.verdict_then === "BUY" ? "rgba(34,197,94,0.08)" : s.verdict_then === "AVOID" ? "rgba(239,68,68,0.08)" : "var(--panel-2)",
                    }}>{s.verdict_then || "—"}</span>
                  </td>
                  <td style={{ color: "var(--ink-3)" }}>{s.score_then?.toFixed(0) || "—"}</td>
                  <td style={{ color: "var(--ink-4)" }}>{s.first_looked}</td>
                  <td style={{ color: "var(--ink-3)", fontVariantNumeric: "tabular-nums" }}>₹{fmtNum(s.price_then, 0)}</td>
                  <td style={{ color: "var(--ink-3)", fontVariantNumeric: "tabular-nums" }}>{s.price_now ? `₹${fmtNum(s.price_now, 0)}` : "—"}</td>
                  <td>
                    {s.return_pct != null ? (
                      <span style={{ color: s.return_pct >= 0 ? "var(--up)" : "var(--down)", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                        {s.return_pct >= 0 ? "+" : ""}{s.return_pct}%
                      </span>
                    ) : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ---------- Assumption Honesty ----------
function AssumptionHonesty() {
  const [data, setData] = useState(null);
  const [show, setShow] = useState(false);

  useEffect(() => {
    getAssumptionOutcomes().then(setData).catch(() => {});
  }, []);

  const agg = data?.aggregate;
  const byTicker = data?.by_ticker || [];
  if (!agg || agg.n_observations === 0) return null;

  return (
    <div style={{ marginTop: 32, borderTop: "1px solid var(--panel-2)", paddingTop: 24 }}>
      <div
        style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12, cursor: "pointer" }}
        onClick={() => setShow(s => !s)}
      >
        <span className="eyebrow" style={{ fontSize: 11, color: "var(--ink-4)" }}>
          Assumption Accuracy — how good are your estimates?
        </span>
        <span style={{ fontSize: 10, color: "var(--ink-5)" }}>{show ? "▲" : "▼"}</span>
      </div>
      {agg.bias_label && (
        <div style={{
          fontSize: 12, color: "var(--ink-3)", marginBottom: 10, padding: "8px 12px",
          background: "var(--panel-2)", borderRadius: 7,
        }}>
          {agg.bias_label} across {agg.n_observations} observation{agg.n_observations > 1 ? "s" : ""}.
        </div>
      )}
      {show && byTicker.map(t => (
        <div key={t.ticker} style={{ marginBottom: 16 }}>
          <div style={{ fontSize: 12, fontWeight: 600, color: "var(--ink)", marginBottom: 6 }}>
            {t.ticker.replace(".NS","").replace(".BO","")} {t.company_name ? `· ${t.company_name}` : ""}
          </div>
          {(t.outcomes || []).map((o, i) => {
            const err = o.error != null ? o.error * 100 : null;
            const color = err == null ? "var(--ink-4)" : Math.abs(err) < 2 ? "var(--up)" : err < 0 ? "var(--down)" : "#f59e0b";
            return (
              <div key={i} style={{ fontSize: 12, color: "var(--ink-3)", marginBottom: 4, display: "flex", gap: 10 }}>
                <span style={{ color: "var(--ink-5)", width: 140 }}>{o.key.replace(/_/g," ")}</span>
                <span>assumed {((o.assumed || 0)*100).toFixed(1)}%</span>
                <span>actual {((o.actual || 0)*100).toFixed(1)}%</span>
                {err != null && (
                  <span style={{ color, fontWeight: 600 }}>
                    {err > 0 ? "+" : ""}{err.toFixed(1)}%
                  </span>
                )}
              </div>
            );
          })}
        </div>
      ))}
    </div>
  );
}

// ---------- Main Journal Page ----------
function ScorecardPanel() {
  const [sc, setSc] = useState(null);
  useEffect(() => { getScorecard().then(setSc).catch(() => {}); }, []);
  if (!sc || sc.overrides === 0) return null;  // only show once there's something graded

  const net = sc.net_override_rupees || 0;
  const netColor = net > 0 ? "var(--up)" : net < 0 ? "var(--down)" : "var(--ink-4)";
  return (
    <div className="glass-panel" style={{ padding: 16, marginBottom: 20, border: "1px solid var(--line)" }}>
      <div className="eyebrow" style={{ marginBottom: 6 }}>You vs. the model</div>
      <div className="serif" style={{ fontSize: 15, fontWeight: 600, color: "var(--ink)", marginBottom: 6 }}>
        {sc.headline}
      </div>
      <div style={{ display: "flex", gap: 20, flexWrap: "wrap", marginBottom: 8 }}>
        <div>
          <div className="mono" style={{ fontSize: 18, fontWeight: 600, color: "var(--ink)" }}>{sc.overrides}</div>
          <div className="eyebrow">overrides</div>
        </div>
        <div>
          <div className="mono" style={{ fontSize: 18, fontWeight: 600, color: "var(--up)" }}>{sc.overrides_user_right}</div>
          <div className="eyebrow">you were right</div>
        </div>
        <div>
          <div className="mono" style={{ fontSize: 18, fontWeight: 600, color: "var(--down)" }}>{sc.overrides_model_right}</div>
          <div className="eyebrow">model was right</div>
        </div>
        <div>
          <div className="mono" style={{ fontSize: 18, fontWeight: 600, color: netColor }}>
            {net >= 0 ? "+" : "−"}₹{Math.abs(net).toLocaleString("en-IN", { maximumFractionDigits: 0 })}
          </div>
          <div className="eyebrow">net vs following model</div>
        </div>
      </div>
      <p style={{ fontSize: 11.5, color: "var(--ink-3)", lineHeight: 1.5, margin: 0 }}>{sc.detail}</p>
    </div>
  );
}

export default function Journal({ onSelectTicker }) {
  const [entries, setEntries] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("ALL");
  const [sellThesisEntry, setSellThesisEntry] = useState(null);

  const load = useCallback(() => {
    setLoading(true);
    getJournal()
      .then(d => { setEntries(d.decisions || []); setLoading(false); })
      .catch(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  async function handleDelete(id) {
    await deleteJournalEntry(id);
    setEntries(e => e.filter(x => x.id !== id));
  }

  async function handleReviewed(id) {
    await markJournalReviewed(id);
    load();
  }

  const filtered = filter === "ALL" ? entries : entries.filter(e => e.action === filter);
  const reviewDue = entries.filter(dueForReview).length;

  if (loading) return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "center", minHeight: 300, color: "var(--ink-4)", fontSize: 13 }}>
      Loading journal…
    </div>
  );

  return (
    <div style={{ padding: "24px 0", maxWidth: 700 }}>
      <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", marginBottom: 20 }}>
        <div>
          <div className="serif" style={{ fontSize: 20, fontWeight: 700, color: "var(--ink)", marginBottom: 4 }}>
            Decision Journal
          </div>
          <div style={{ fontSize: 12, color: "var(--ink-4)" }}>
            Why you bought. Confronted at 30 / 90 / 180 day marks.
            {reviewDue > 0 && (
              <span style={{ color: "#fbbf24", marginLeft: 8, fontWeight: 600 }}>
                {reviewDue} entr{reviewDue > 1 ? "ies" : "y"} due for review
              </span>
            )}
          </div>
        </div>
      </div>

      <ScorecardPanel />

      {/* Filter */}
      {entries.length > 0 && (
        <div style={{ display: "flex", gap: 6, marginBottom: 16 }}>
          {["ALL", "BUY", "WATCH", "SELL"].map(f => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              style={{
                fontSize: 11, padding: "3px 10px", borderRadius: 6, cursor: "pointer",
                border: "1px solid",
                borderColor: filter === f ? (ACTION_COLOR[f] || "var(--accent)") : "var(--panel-3)",
                background: filter === f ? (ACTION_BG[f] || "var(--panel-2)") : "transparent",
                color: filter === f ? (ACTION_COLOR[f] || "var(--ink)") : "var(--ink-4)",
              }}
            >{f}</button>
          ))}
        </div>
      )}

      {filtered.length === 0 ? (
        <div style={{
          background: "var(--panel-2)", borderRadius: 10, padding: 40,
          textAlign: "center", color: "var(--ink-4)", fontSize: 13,
        }}>
          <BookOpen size={28} style={{ marginBottom: 12, opacity: 0.4 }} />
          <div style={{ fontWeight: 600, marginBottom: 6 }}>No decisions logged yet</div>
          <div style={{ fontSize: 12 }}>
            Open any stock → Intelligence tab → "Log Decision" to start.
          </div>
        </div>
      ) : (
        filtered.map(e => (
          <EntryCard
            key={e.id}
            entry={e}
            onDelete={handleDelete}
            onReviewed={handleReviewed}
            onSelectTicker={onSelectTicker}
            onSellThesis={entry => setSellThesisEntry(entry)}
          />
        ))
      )}

      <AntiPortfolio onSelectTicker={onSelectTicker} />
      <AssumptionHonesty />

      {sellThesisEntry && (
        <LogModal
          ticker={sellThesisEntry.ticker}
          prefill={{
            action: "SELL",
            orve_score: sellThesisEntry.orve_score,
            verdict: sellThesisEntry.verdict,
            fair_value: sellThesisEntry.fair_value,
            margin_of_safety_pct: sellThesisEntry.margin_of_safety_pct,
            drivers: sellThesisEntry.drivers || [],
            triggers: sellThesisEntry.triggers || [],
          }}
          onClose={() => setSellThesisEntry(null)}
          onSaved={() => { setSellThesisEntry(null); load(); }}
        />
      )}
    </div>
  );
}

// Exported modal for use from other tabs (Intelligence, Workbench)
export { LogModal };
