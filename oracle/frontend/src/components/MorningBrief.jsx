import { useEffect, useState } from "react";
import { Sunrise, ArrowRight } from "lucide-react";
import { motion } from "./motion";
import { getMorningBrief } from "../api";

const TONE_COLOR = {
  green: "var(--up)", red: "var(--down)", warn: "var(--amber, #e8a13a)", neutral: "var(--ink-4)",
};
const TYPE_LABEL = {
  buy_range: "Buy range", thesis_weakened: "Thesis weakened", thesis_strengthened: "Thesis stronger",
  distribution: "Distribution", accumulation: "Accumulation", delivery_spike: "Delivery spike",
  review_due: "Review due",
};

export default function MorningBrief({ onSelectTicker }) {
  const [brief, setBrief] = useState(null);
  useEffect(() => { getMorningBrief(5).then(setBrief).catch(() => {}); }, []);
  if (!brief || brief.count === 0) return null;

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
      className="glass-panel" style={{ padding: 16, marginBottom: 16, border: "1px solid var(--line)" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 10 }}>
        <Sunrise size={16} style={{ color: "var(--amber, #e8a13a)" }} />
        <div className="serif" style={{ fontSize: 15, fontWeight: 600, color: "var(--ink)" }}>{brief.headline}</div>
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        {brief.items.map((it, i) => {
          const c = TONE_COLOR[it.tone] || "var(--ink-4)";
          return (
            <button key={i} onClick={() => onSelectTicker?.(it.ticker)}
              style={{
                display: "flex", alignItems: "center", gap: 10, textAlign: "left", cursor: "pointer",
                background: "transparent", border: "none", padding: "4px 0", width: "100%",
              }}>
              <span style={{ width: 6, height: 6, borderRadius: "50%", background: c, flexShrink: 0 }} />
              <span className="mono" style={{ fontSize: 12, fontWeight: 600, color: "var(--ink)", minWidth: 72 }}>
                {it.ticker?.replace(/\.(NS|BO)$/, "")}
              </span>
              <span style={{ fontSize: 10, color: c, fontWeight: 600, minWidth: 96 }}>{TYPE_LABEL[it.type] || it.type}</span>
              <span style={{ fontSize: 11.5, color: "var(--ink-3)", flex: 1, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                {it.detail}
              </span>
              <ArrowRight size={13} style={{ color: "var(--ink-4)", flexShrink: 0 }} />
            </button>
          );
        })}
      </div>
    </motion.div>
  );
}
