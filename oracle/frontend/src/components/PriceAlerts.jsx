import { useEffect, useState, useCallback } from "react";
import { Bell, Plus, Trash2, CheckCircle, Clock, ArrowUp, ArrowDown, X, Brain } from "lucide-react";
import { motion, AnimatePresence } from "./motion";
import { getUserId } from "../api";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api";

// ── API helpers ───────────────────────────────────────────────────────────────
// BUG-030: every alert call carries the per-browser user_id so alerts are isolated.
async function fetchAlerts() {
  const r = await fetch(`${API_BASE}/alerts?user_id=${encodeURIComponent(getUserId())}`);
  if (!r.ok) throw new Error("Failed to fetch alerts");
  return r.json();
}
async function createAlert(ticker, targetPrice, direction, note) {
  const r = await fetch(`${API_BASE}/alerts`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ticker, target_price: targetPrice, direction, note, user_id: getUserId() }),
  });
  if (!r.ok) { const e = await r.json().catch(() => ({})); throw new Error(e.detail || "Failed to create alert"); }
  return r.json();
}
async function deleteAlert(id) {
  await fetch(`${API_BASE}/alerts/${id}?user_id=${encodeURIComponent(getUserId())}`, { method: "DELETE" });
}
async function markSeen(id) {
  await fetch(`${API_BASE}/alerts/${id}/seen?user_id=${encodeURIComponent(getUserId())}`, { method: "POST" });
}

// ── Toast notification ────────────────────────────────────────────────────────
export function AlertToast({ alerts, onDismiss }) {
  const unseen = alerts.filter(a => a.triggered_at && !a.seen);
  if (unseen.length === 0) return null;
  return (
    <div style={{ position: "fixed", bottom: 24, right: 24, zIndex: 9999, display: "flex", flexDirection: "column", gap: 8, maxWidth: 340 }}>
      <AnimatePresence>
        {unseen.map(a => (
          <motion.div
            key={a.id}
            initial={{ opacity: 0, x: 60, scale: 0.95 }}
            animate={{ opacity: 1, x: 0, scale: 1 }}
            exit={{ opacity: 0, x: 60 }}
            style={{
              background: "var(--bg-elev)",
              border: "1px solid var(--up)",
              borderRadius: "var(--radius)",
              padding: "12px 14px",
              boxShadow: "0 4px 24px rgba(0,0,0,0.4)",
              display: "flex", alignItems: "flex-start", gap: 10,
            }}
          >
            <CheckCircle size={16} style={{ color: "var(--up)", flexShrink: 0, marginTop: 1 }} />
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: "var(--ink)", marginBottom: 2 }}>
                Alert triggered · <span style={{ fontFamily: "monospace" }}>{a.ticker}</span>
              </div>
              <div style={{ fontSize: 11, color: "var(--ink-3)" }}>
                {a.direction === "above" ? "Crossed above" : "Dropped below"}{" "}
                <strong style={{ fontFamily: "monospace" }}>₹{a.target_price?.toLocaleString("en-IN")}</strong>
                {" — "}hit at <strong style={{ fontFamily: "monospace" }}>₹{a.triggered_price?.toFixed(2)}</strong>
              </div>
              {a.note && <div style={{ fontSize: 10, color: "var(--ink-4)", marginTop: 2 }}>{a.note}</div>}
            </div>
            <button
              onClick={() => { markSeen(a.id); onDismiss(a.id); }}
              style={{ background: "none", border: "none", cursor: "pointer", color: "var(--ink-4)", padding: 2, flexShrink: 0 }}
            >
              <X size={13} />
            </button>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}

// ── Bell icon with badge (for nav/header) ─────────────────────────────────────
export function AlertBell({ alerts, onClick, scoreUnseen = 0 }) {
  const priceUnseen = alerts.filter(a => a.triggered_at && !a.seen).length;
  const totalUnseen = priceUnseen + scoreUnseen;
  const color = totalUnseen > 0 ? "#f6ad55" : "var(--ink-4)";
  return (
    <button
      onClick={onClick}
      title={`${priceUnseen} price alert${priceUnseen !== 1 ? "s" : ""}${scoreUnseen ? `, ${scoreUnseen} score alert${scoreUnseen !== 1 ? "s" : ""}` : ""}`}
      style={{ position: "relative", background: "none", border: "none", cursor: "pointer", color: "var(--ink-4)", padding: 4, display: "flex", alignItems: "center" }}
    >
      <Bell size={16} style={{ color }} />
      {totalUnseen > 0 && (
        <span style={{
          position: "absolute", top: -1, right: -1,
          background: "#f6ad55", color: "#000",
          fontSize: 8, fontWeight: 800,
          borderRadius: "50%", width: 14, height: 14,
          display: "flex", alignItems: "center", justifyContent: "center",
        }}>
          {totalUnseen > 9 ? "9+" : totalUnseen}
        </span>
      )}
    </button>
  );
}

// ── Add alert form ────────────────────────────────────────────────────────────
function AddAlertForm({ defaultTicker = "", onAdded }) {
  const [ticker, setTicker] = useState(defaultTicker.replace(".NS", "").replace(".BO", ""));
  const [price, setPrice] = useState("");
  const [direction, setDirection] = useState("above");
  const [note, setNote] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  async function handleSubmit(e) {
    e.preventDefault();
    const p = parseFloat(price);
    if (isNaN(p) || p <= 0) { setError("Enter a valid price"); return; }
    setLoading(true); setError(null);
    try {
      const fullTicker = ticker.toUpperCase().includes(".") ? ticker.toUpperCase() : `${ticker.toUpperCase()}.NS`;
      const alert = await createAlert(fullTicker, p, direction, note || null);
      setPrice(""); setNote("");
      onAdded(alert);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const inputStyle = {
    background: "var(--panel-2)", border: "1px solid var(--line)", borderRadius: "var(--radius)",
    color: "var(--ink)", padding: "8px 12px", fontSize: 12, fontFamily: "monospace",
    outline: "none", width: "100%",
  };

  return (
    <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
        <div>
          <div style={{ fontSize: 10, color: "var(--ink-4)", marginBottom: 4, textTransform: "uppercase", letterSpacing: "0.06em" }}>Ticker</div>
          <input value={ticker} onChange={e => setTicker(e.target.value)} placeholder="INFY" style={inputStyle} required />
        </div>
        <div>
          <div style={{ fontSize: 10, color: "var(--ink-4)", marginBottom: 4, textTransform: "uppercase", letterSpacing: "0.06em" }}>Target Price (₹)</div>
          <input value={price} onChange={e => setPrice(e.target.value)} placeholder="1050" type="number" step="0.05" min="0" style={inputStyle} required />
        </div>
      </div>

      {/* Direction toggle */}
      <div>
        <div style={{ fontSize: 10, color: "var(--ink-4)", marginBottom: 6, textTransform: "uppercase", letterSpacing: "0.06em" }}>Alert when price goes</div>
        <div style={{ display: "flex", gap: 8 }}>
          {["above", "below"].map(d => (
            <button
              key={d} type="button"
              onClick={() => setDirection(d)}
              style={{
                flex: 1, padding: "8px 0", borderRadius: "var(--radius)", fontSize: 12, fontWeight: 600, cursor: "pointer",
                display: "flex", alignItems: "center", justifyContent: "center", gap: 6,
                background: direction === d
                  ? (d === "above" ? "rgba(154,230,180,0.15)" : "rgba(252,129,129,0.15)")
                  : "var(--panel-2)",
                border: `1px solid ${direction === d
                  ? (d === "above" ? "rgba(154,230,180,0.4)" : "rgba(252,129,129,0.4)")
                  : "var(--line)"}`,
                color: direction === d
                  ? (d === "above" ? "#9ae6b4" : "#fc8181")
                  : "var(--ink-4)",
              }}
            >
              {d === "above" ? <ArrowUp size={13} /> : <ArrowDown size={13} />}
              {d === "above" ? "Above target" : "Below target"}
            </button>
          ))}
        </div>
      </div>

      <div>
        <div style={{ fontSize: 10, color: "var(--ink-4)", marginBottom: 4, textTransform: "uppercase", letterSpacing: "0.06em" }}>Note (optional)</div>
        <input value={note} onChange={e => setNote(e.target.value)} placeholder="e.g. breakout watch, support level" style={inputStyle} />
      </div>

      {error && <div style={{ fontSize: 11, color: "var(--down)" }}>{error}</div>}

      <button type="submit" disabled={loading} style={{
        background: "var(--ink)", color: "var(--bg)", border: "none", borderRadius: "var(--radius)",
        padding: "9px 0", fontSize: 12, fontWeight: 700, cursor: loading ? "not-allowed" : "pointer",
        opacity: loading ? 0.6 : 1, display: "flex", alignItems: "center", justifyContent: "center", gap: 6,
      }}>
        <Plus size={13} /> {loading ? "Setting alert…" : "Set Alert"}
      </button>
    </form>
  );
}

// ── Alert row ─────────────────────────────────────────────────────────────────
function AlertRow({ alert, onDelete, onSeen }) {
  const triggered = !!alert.triggered_at;
  const isAbove = alert.direction === "above";

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, x: -20 }}
      style={{
        padding: "12px 14px",
        background: triggered && !alert.seen ? "rgba(154,230,180,0.06)" : "var(--panel-2)",
        border: `1px solid ${triggered && !alert.seen ? "rgba(154,230,180,0.25)" : "var(--line)"}`,
        borderRadius: "var(--radius)",
        display: "flex", alignItems: "flex-start", gap: 12,
      }}
    >
      {/* Status icon */}
      <div style={{ paddingTop: 2, flexShrink: 0 }}>
        {triggered
          ? <CheckCircle size={15} style={{ color: "var(--up)" }} />
          : <Clock size={15} style={{ color: "var(--ink-4)" }} />}
      </div>

      {/* Main content */}
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 3, flexWrap: "wrap" }}>
          <span style={{ fontFamily: "monospace", fontWeight: 700, fontSize: 13, color: "var(--ink)" }}>{alert.ticker}</span>
          <span style={{
            display: "inline-flex", alignItems: "center", gap: 3, fontSize: 10, fontWeight: 600, padding: "2px 7px",
            borderRadius: 4, letterSpacing: "0.04em",
            background: isAbove ? "rgba(154,230,180,0.12)" : "rgba(252,129,129,0.12)",
            color: isAbove ? "#9ae6b4" : "#fc8181",
            border: `1px solid ${isAbove ? "rgba(154,230,180,0.3)" : "rgba(252,129,129,0.3)"}`,
          }}>
            {isAbove ? <ArrowUp size={9} /> : <ArrowDown size={9} />}
            {isAbove ? "ABOVE" : "BELOW"} ₹{alert.target_price?.toLocaleString("en-IN")}
          </span>
          {triggered && (
            <span style={{ fontSize: 10, fontFamily: "monospace", color: "var(--up)" }}>
              hit ₹{alert.triggered_price?.toFixed(2)}
            </span>
          )}
        </div>
        {alert.note && <div style={{ fontSize: 11, color: "var(--ink-4)", marginBottom: 2 }}>{alert.note}</div>}
        <div style={{ fontSize: 10, color: "var(--ink-4)" }}>
          {triggered
            ? `Triggered ${new Date(alert.triggered_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Kolkata" })}`
            : `Set ${new Date(alert.created_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Kolkata" })}`}
        </div>
      </div>

      {/* Actions */}
      <div style={{ display: "flex", gap: 4, flexShrink: 0 }}>
        {triggered && !alert.seen && (
          <motion.button whileTap={{ scale: 0.9 }} onClick={() => onSeen(alert.id)}
            title="Mark as seen"
            style={{ background: "none", border: "none", cursor: "pointer", color: "var(--up)", padding: 4 }}>
            <CheckCircle size={13} />
          </motion.button>
        )}
        <motion.button whileTap={{ scale: 0.9 }} onClick={() => onDelete(alert.id)}
          title="Delete alert"
          style={{ background: "none", border: "none", cursor: "pointer", color: "var(--ink-4)", padding: 4 }}>
          <Trash2 size={13} />
        </motion.button>
      </div>
    </motion.div>
  );
}

// ── Score alert row ───────────────────────────────────────────────────────────
function ScoreAlertRow({ alert, onNavigate }) {
  const isFlip = alert.kind === "verdict_flip";
  const direction = alert.new_score != null && alert.old_score != null
    ? (alert.new_score >= alert.old_score ? "up" : "down")
    : "neutral";
  const chipColor = isFlip
    ? (alert.new_verdict === "BUY" ? "var(--up)" : alert.new_verdict === "WATCH" ? "var(--warn)" : "var(--down)")
    : direction === "up" ? "var(--up)" : "var(--down)";
  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, x: -20 }}
      style={{
        padding: "10px 14px",
        background: !alert.seen ? "rgba(154,230,180,0.06)" : "var(--panel-2)",
        border: `1px solid ${!alert.seen ? "rgba(154,230,180,0.25)" : "var(--line)"}`,
        borderRadius: "var(--radius)",
        display: "flex", alignItems: "flex-start", gap: 10, cursor: "pointer",
      }}
      onClick={() => onNavigate?.(alert.ticker)}
    >
      <Brain size={14} style={{ color: chipColor, flexShrink: 0, marginTop: 1 }} />
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 2, flexWrap: "wrap" }}>
          <span style={{ fontFamily: "monospace", fontWeight: 700, fontSize: 12, color: "var(--ink)" }}>
            {alert.ticker?.replace(".NS","")}
          </span>
          {isFlip && alert.old_verdict && alert.new_verdict && (
            <span style={{
              fontSize: 10, fontWeight: 700, padding: "1px 6px", borderRadius: 3,
              background: `${chipColor}18`, color: chipColor, border: `1px solid ${chipColor}30`,
            }}>
              {alert.old_verdict} → {alert.new_verdict}
            </span>
          )}
          {!isFlip && alert.old_score != null && alert.new_score != null && (
            <span className="mono" style={{
              fontSize: 10, fontWeight: 700,
              color: direction === "up" ? "var(--up)" : "var(--down)",
            }}>
              {Math.round(alert.old_score)} → {Math.round(alert.new_score)}
            </span>
          )}
        </div>
        <div style={{ fontSize: 11, color: "var(--ink-3)", lineHeight: 1.4 }}>
          {alert.archaeology?.summary || alert.detail}
        </div>
        {/* Score archaeology — pillar diffs */}
        {alert.archaeology?.pillar_diffs && Object.keys(alert.archaeology.pillar_diffs).length > 0 && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 4, marginTop: 6 }}>
            {Object.entries(alert.archaeology.pillar_diffs)
              .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
              .map(([pillar, delta]) => (
                <span key={pillar} style={{
                  fontSize: 10, padding: "1px 6px", borderRadius: 3,
                  background: delta > 0 ? "rgba(34,197,94,0.08)" : "rgba(239,68,68,0.08)",
                  color: delta > 0 ? "var(--up)" : "var(--down)",
                  border: `1px solid ${delta > 0 ? "rgba(34,197,94,0.2)" : "rgba(239,68,68,0.2)"}`,
                }}>
                  {pillar} {delta > 0 ? "+" : ""}{delta}
                </span>
              ))}
          </div>
        )}
        <div style={{ fontSize: 10, color: "var(--ink-4)", marginTop: 4 }}>
          {new Date(alert.created_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Kolkata" })}
        </div>
      </div>
    </motion.div>
  );
}

// ── Main component ────────────────────────────────────────────────────────────
export default function PriceAlerts({ currentTicker, onAlertsChange, scoreAlerts = [], onScoreAlertsSeen, onNavigate }) {
  const [alerts, setAlerts] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(true);

  function syncAlerts(updated) {
    setAlerts(updated);
    onAlertsChange?.(updated);
  }

  const load = useCallback(async () => {
    try {
      const data = await fetchAlerts();
      setAlerts(data);
      onAlertsChange?.(data);
    } catch { /* silent */ }
    finally { setLoading(false); }
  }, [onAlertsChange]);

  useEffect(() => { load(); }, [load]);

  // Poll every 30s to pick up newly triggered alerts
  useEffect(() => {
    const id = setInterval(load, 30_000);
    return () => clearInterval(id);
  }, [load]);

  // Viewing the Alerts tab counts as reading score-change alerts — clear the bell
  // badge by marking any unseen ones seen.
  useEffect(() => {
    const unseen = scoreAlerts.filter(a => !a.seen).map(a => a.id);
    if (unseen.length) onScoreAlertsSeen?.(unseen);
  }, [scoreAlerts, onScoreAlertsSeen]);

  async function handleDelete(id) {
    await deleteAlert(id).catch(() => {});
    syncAlerts(alerts.filter(a => a.id !== id));
  }

  async function handleSeen(id) {
    await markSeen(id).catch(() => {});
    syncAlerts(alerts.map(a => a.id === id ? { ...a, seen: true } : a));
  }

  function handleAdded(alert) {
    const updated = [alert, ...alerts];
    syncAlerts(updated);
    setShowForm(false);
  }

  const pending = alerts.filter(a => !a.triggered_at);
  const triggered = alerts.filter(a => a.triggered_at);

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.3 }}
      style={{ display: "flex", flexDirection: "column", gap: 16 }}>

      {/* Header */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Bell size={15} style={{ color: "var(--ink-3)" }} />
          <span style={{ fontSize: 13, fontWeight: 600, color: "var(--ink)" }}>Price Alerts</span>
          {pending.length > 0 && (
            <span style={{ fontSize: 10, background: "var(--panel-2)", border: "1px solid var(--line)", borderRadius: 999, padding: "2px 8px", color: "var(--ink-3)" }}>
              {pending.length} watching
            </span>
          )}
        </div>
        <motion.button
          whileTap={{ scale: 0.93 }}
          onClick={() => setShowForm(s => !s)}
          style={{
            display: "flex", alignItems: "center", gap: 6,
            background: showForm ? "var(--panel-2)" : "var(--ink)", color: showForm ? "var(--ink-4)" : "var(--bg)",
            border: "none", borderRadius: "var(--radius)", padding: "7px 14px", fontSize: 12, fontWeight: 600, cursor: "pointer",
          }}
        >
          {showForm ? <X size={12} /> : <Plus size={12} />}
          {showForm ? "Cancel" : "New Alert"}
        </motion.button>
      </div>

      {/* Add form */}
      <AnimatePresence>
        {showForm && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            style={{ overflow: "hidden" }}
          >
            <div className="glass-panel" style={{ padding: 16 }}>
              <div className="eyebrow" style={{ marginBottom: 12 }}>Set a new price alert</div>
              <AddAlertForm defaultTicker={currentTicker || ""} onAdded={handleAdded} />
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Loading */}
      {loading && (
        <div style={{ height: 60, background: "var(--panel-2)", borderRadius: "var(--radius)", animation: "pulse 1.5s ease-in-out infinite" }} />
      )}

      {/* Empty */}
      {!loading && alerts.length === 0 && (
        <div style={{ textAlign: "center", padding: "40px 0", color: "var(--ink-4)" }}>
          <Bell size={28} style={{ marginBottom: 8, opacity: 0.4 }} />
          <div style={{ fontSize: 14, fontWeight: 500, color: "var(--ink-2)", marginBottom: 4 }}>No alerts set</div>
          <div style={{ fontSize: 12 }}>Set an alert to get notified when a stock hits your target price</div>
        </div>
      )}

      {/* Triggered alerts */}
      {triggered.length > 0 && (
        <div>
          <div style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.07em", marginBottom: 8 }}>
            Triggered · {triggered.length}
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <AnimatePresence>
              {triggered.map(a => (
                <AlertRow key={a.id} alert={a} onDelete={handleDelete} onSeen={handleSeen} />
              ))}
            </AnimatePresence>
          </div>
        </div>
      )}

      {/* Pending alerts */}
      {pending.length > 0 && (
        <div>
          <div style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.07em", marginBottom: 8 }}>
            Watching · {pending.length}
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <AnimatePresence>
              {pending.map(a => (
                <AlertRow key={a.id} alert={a} onDelete={handleDelete} onSeen={handleSeen} />
              ))}
            </AnimatePresence>
          </div>
        </div>
      )}

      {/* ORVE score alerts */}
      {scoreAlerts.length > 0 && (
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
            <Brain size={13} style={{ color: "var(--ink-3)" }} />
            <span style={{ fontSize: 10, color: "var(--ink-4)", textTransform: "uppercase", letterSpacing: "0.07em" }}>
              Score Changes · {scoreAlerts.length}
            </span>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <AnimatePresence>
              {scoreAlerts.map(a => (
                <ScoreAlertRow key={a.id} alert={a} onNavigate={onNavigate} />
              ))}
            </AnimatePresence>
          </div>
        </div>
      )}

      <div style={{ fontSize: 10, color: "var(--ink-4)" }}>
        Alerts are checked every 60 seconds · Triggered alerts are kept for 7 days
      </div>
    </motion.div>
  );
}
