import { motion } from "../motion";

/**
 * Pill-style secondary nav for merged tabs (Context, MyStocks, Journal).
 * Props:
 *   sections: [{ key: string, label: string }]
 *   active: string
 *   onChange: (key: string) => void
 */
export default function SectionTabs({ sections, active, onChange }) {
  return (
    <div style={{
      display: "flex", gap: 4, padding: "6px 8px",
      background: "var(--panel)", borderRadius: 10,
      border: "1px solid var(--line)", marginBottom: 20,
      alignSelf: "flex-start",
    }}>
      {sections.map(s => {
        const isActive = s.key === active;
        return (
          <motion.button
            key={s.key}
            onClick={() => onChange(s.key)}
            whileTap={{ scale: 0.96 }}
            style={{
              padding: "5px 14px",
              borderRadius: 7,
              border: "none",
              cursor: "pointer",
              fontSize: 12,
              fontWeight: isActive ? 600 : 400,
              fontFamily: "var(--mono)",
              letterSpacing: "0.04em",
              textTransform: "uppercase",
              background: isActive ? "var(--ink)" : "transparent",
              color: isActive ? "var(--bg)" : "var(--ink-3)",
              transition: "background 0.15s, color 0.15s",
            }}
          >
            {s.label}
          </motion.button>
        );
      })}
    </div>
  );
}
