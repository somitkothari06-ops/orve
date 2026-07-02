import { useEffect, useState } from "react";
import { ArrowUp, ArrowDown, Bell, TrendingUp, TrendingDown, RefreshCw, ShieldCheck, AlertTriangle, ChevronDown } from "lucide-react";
import { motion, AnimatePresence } from "../motion";
import { vedaAlerts } from "../../api";

const ALERT_ICONS = {
  mos_crossed: { icon: ShieldCheck, color: "var(--up)" },
  new_bearish: { icon: TrendingDown, color: "var(--down)" },
  upside_drop: { icon: ArrowDown, color: "var(--down)" },
  upside_jump: { icon: ArrowUp, color: "var(--up)" },
  new_bullish: { icon: TrendingUp, color: "var(--up)" },
};

const ALERT_LABELS = {
  mos_crossed: "MoS Crossed",
  new_bearish: "Turned Bearish",
  upside_drop: "Upside Dropped",
  upside_jump: "Upside Jumped",
  new_bullish: "Turned Bullish",
};

export default function AlertPanel({ onSelectTicker }) {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(false);
  const [collapsed, setCollapsed] = useState(false);

  async function load() {
    setLoading(true);
    try {
      const data = await vedaAlerts();
      setAlerts(data.alerts || []);
    } catch { setAlerts([]); }
    setLoading(false);
  }

  useEffect(() => { load(); }, []);

  if (alerts.length === 0 && !loading) return null;

  return (
    <div style={{
      marginBottom: 12, border: "1px solid var(--line)", borderRadius: "var(--radius)",
      background: "var(--panel)", overflow: "hidden",
    }}>
      <div
        onClick={() => setCollapsed((c) => !c)}
        style={{
          display: "flex", alignItems: "center", gap: 8, padding: "8px 12px",
          cursor: "pointer", userSelect: "none",
        }}
      >
        <Bell size={14} style={{ color: "var(--warn)", flexShrink: 0 }} />
        <span style={{ fontSize: 12, fontWeight: 600, color: "var(--ink)", flex: 1 }}>
          What Changed
        </span>
        <span style={{
          fontSize: 10, fontWeight: 600, padding: "1px 6px", borderRadius: 999,
          background: "var(--warn)", color: "var(--bg)",
        }}>
          {alerts.length}
        </span>
        <button className="veda-btn-icon" onClick={(e) => { e.stopPropagation(); load(); }} style={{ fontSize: 11 }}>
          <RefreshCw size={12} className={loading ? "spin" : ""} />
        </button>
        <ChevronDown size={13} style={{ color: "var(--ink-4)", transform: collapsed ? "rotate(-90deg)" : "none", transition: "transform 0.2s" }} />
      </div>
      <AnimatePresence>
        {!collapsed && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            style={{ overflow: "hidden" }}
          >
            <div style={{ padding: "0 12px 8px", display: "flex", flexDirection: "column", gap: 4 }}>
              {alerts.slice(0, 10).map((a, i) => {
                const meta = ALERT_ICONS[a.alert_type] || { icon: AlertTriangle, color: "var(--ink-3)" };
                const Icon = meta.icon;
                return (
                  <div
                    key={i}
                    className="veda-row-clickable"
                    style={{
                      display: "flex", alignItems: "center", gap: 8,
                      padding: "6px 8px", borderRadius: 6, fontSize: 12,
                    }}
                    onClick={() => onSelectTicker?.(a.ticker)}
                  >
                    <Icon size={14} style={{ color: meta.color, flexShrink: 0 }} />
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ display: "flex", gap: 6, alignItems: "baseline" }}>
                        <strong style={{ fontSize: 12 }}>{a.ticker}</strong>
                        <span style={{ fontSize: 10, color: "var(--ink-4)", background: "var(--line)", padding: "0 4px", borderRadius: 3 }}>
                          {ALERT_LABELS[a.alert_type] || a.alert_type}
                        </span>
                      </div>
                      <div style={{ fontSize: 11, color: "var(--ink-3)", marginTop: 1 }}>{a.detail}</div>
                    </div>
                  </div>
                );
              })}
              {alerts.length > 10 && (
                <div style={{ fontSize: 10, color: "var(--ink-4)", padding: "4px 8px", textAlign: "center" }}>
                  +{alerts.length - 10} more
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
