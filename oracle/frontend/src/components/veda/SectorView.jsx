import { useEffect, useState, useMemo } from "react";
import { Folders, RefreshCw } from "lucide-react";
import { vedaGetSectors } from "../../api";

export default function SectorView({ runId, onSelectSector }) {
  const [sectors, setSectors] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      setLoading(true);
      try {
        const data = await vedaGetSectors(runId);
        setSectors(data.sectors || []);
      } catch { setSectors([]); }
      setLoading(false);
    })();
  }, [runId]);

  const maxAbsUpside = useMemo(() => {
    if (!sectors.length) return 1;
    return Math.max(...sectors.map(s => Math.abs(s.avg_upside || 0)), 1);
  }, [sectors]);

  if (loading) return <div className="veda-empty"><RefreshCw size={20} className="spin" /><span>Loading sectors…</span></div>;
  if (!sectors.length) return (
    <div className="veda-empty">
      <Folders size={20} />
      <span>No sector data yet.</span>
      <button className="veda-btn" style={{ marginTop: 8 }} onClick={() => onSelectSector?.("")}>
        <Folders size={14} /> Run analysis on Ranking tab
      </button>
    </div>
  );

  const sorted = [...sectors].sort((a, b) => (b.avg_upside || 0) - (a.avg_upside || 0));

  return (
    <div className="veda-section">
      <div className="veda-section-header">
        <div className="veda-section-title"><Folders size={16} /><span>Sector Aggregation</span></div>
        <span style={{ fontSize: 10, color: "var(--ink-4)" }}>{sectors.length} sectors</span>
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        {sorted.map((s) => {
          const upside = s.avg_upside || 0;
          const isPos = upside >= 0;
          const barPct = Math.min(Math.abs(upside) / maxAbsUpside * 100, 100);
          const gatePct = s.gates_total > 0 ? Math.round((s.gates_passed / s.gates_total) * 100) : null;
          return (
            <div
              key={s.sector}
              onClick={() => onSelectSector?.(s.sector)}
              style={{
                display: "flex", alignItems: "center", gap: 12,
                padding: "8px 12px", borderRadius: 8, cursor: onSelectSector ? "pointer" : "default",
                background: "var(--card-bg)", border: "1px solid var(--line)",
                transition: "border-color 0.15s",
              }}
              onMouseEnter={(e) => e.currentTarget.style.borderColor = "var(--line-strong)"}
              onMouseLeave={(e) => e.currentTarget.style.borderColor = "var(--line)"}
            >
              <div style={{ flex: "0 0 140px", fontSize: 12, fontWeight: 600, color: "var(--ink)" }}>{s.sector}</div>
              <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 2 }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 10, color: "var(--ink-4)" }}>
                  <span>Avg upside</span>
                  <span className="mono">{s.count} stocks</span>
                </div>
                <div style={{ height: 6, background: "var(--panel-2)", borderRadius: 999, overflow: "hidden" }}>
                  <div style={{
                    width: `${barPct}%`, height: "100%",
                    background: isPos
                      ? `linear-gradient(90deg, var(--up), rgba(71,226,102,0.3))`
                      : `linear-gradient(90deg, var(--down), rgba(255,180,171,0.3))`,
                    borderRadius: 999, transition: "width 0.4s ease",
                  }} />
                </div>
              </div>
              <div style={{ flex: "0 0 80px", textAlign: "right" }}>
                <div className="mono" style={{ fontSize: 13, fontWeight: 600, color: isPos ? "var(--up)" : "var(--down)" }}>
                  {upside >= 0 ? "+" : ""}{upside}%
                </div>
              </div>
              <div style={{ display: "flex", gap: 8, alignItems: "center", flexShrink: 0 }}>
                {gatePct != null && (
                  <div style={{
                    fontSize: 10, padding: "1px 6px", borderRadius: 4,
                    background: gatePct >= 60 ? "rgba(71,226,102,0.12)" : gatePct >= 30 ? "rgba(229,192,123,0.12)" : "rgba(255,180,171,0.12)",
                    color: gatePct >= 60 ? "var(--up)" : gatePct >= 30 ? "var(--warn)" : "var(--down)",
                    fontWeight: 600, whiteSpace: "nowrap",
                  }}>
                    {s.gates_passed}/{s.gates_total}
                  </div>
                )}
                <div style={{ fontSize: 10, color: "var(--up)", display: "flex", alignItems: "center", gap: 1 }}>
                  <span>▲</span>{s.n_bullish || 0}
                </div>
                <div style={{ fontSize: 10, color: "var(--down)", display: "flex", alignItems: "center", gap: 1 }}>
                  <span>▼</span>{s.n_bearish || 0}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
