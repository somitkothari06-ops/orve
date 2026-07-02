import { useEffect, useState } from "react";
import { BarChart3, TrendingUp, TrendingDown, Minus } from "lucide-react";
import { vedaValuationBands } from "../../api";

function BandRow({ label, bands, currentKey }) {
  if (!bands || bands.n_observations === 0) {
    return (
      <tr>
        <td style={{ fontSize: 11, color: "var(--ink-4)", padding: "4px 0" }}>{label}</td>
        <td colSpan={4} style={{ fontSize: 11, color: "var(--ink-4)" }}>Insufficient data</td>
      </tr>
    );
  }
  const min = bands.pe_min;
  const max = bands.pe_max;
  const med = bands.pe_median;
  const curr = bands.pe_current;
  const range = max - min || 1;
  const pct = curr != null ? ((curr - min) / range * 100) : null;
  const barColor = curr != null
    ? (curr <= med ? "var(--up)" : curr <= med + (max - med) * 0.5 ? "var(--warn)" : "var(--down)")
    : "var(--ink-3)";

  return (
    <tr>
      <td style={{ fontSize: 11, color: "var(--ink-4)", padding: "4px 0", whiteSpace: "nowrap" }}>{label}</td>
      <td className="mono" style={{ fontSize: 11, textAlign: "right", paddingRight: 6 }}>{min?.toFixed(1) ?? "—"}</td>
      <td style={{ padding: "4px 0", width: 120 }}>
        <div style={{ position: "relative", height: 14, background: "var(--glass-border)", borderRadius: 3, margin: "0 4px" }}>
          <div style={{ position: "absolute", left: 0, top: 0, height: "100%", width: `${pct ?? 50}%`, background: barColor, borderRadius: 3, opacity: 0.5 }} />
          {med != null && (
            <div style={{ position: "absolute", left: `${(med - min) / range * 100}%`, top: -2, width: 2, height: 18, background: "var(--ink-2)", borderRadius: 1 }} />
          )}
          {curr != null && (
            <div style={{ position: "absolute", left: `${pct}%`, top: -1, width: 6, height: 16, marginLeft: -3, background: barColor, borderRadius: 2, border: "1px solid var(--glass-border)" }} />
          )}
        </div>
      </td>
      <td className="mono" style={{ fontSize: 11, textAlign: "right", paddingLeft: 6 }}>{max?.toFixed(1) ?? "—"}</td>
      <td className="mono" style={{ fontSize: 11, paddingLeft: 8 }}>
        {curr != null ? (
          <span style={{ color: barColor }}>
            {curr.toFixed(1)}
            {curr < med ? <TrendingUp size={10} style={{ marginLeft: 2, verticalAlign: "middle" }} /> :
             curr > med ? <TrendingDown size={10} style={{ marginLeft: 2, verticalAlign: "middle" }} /> :
             <Minus size={10} style={{ marginLeft: 2, verticalAlign: "middle" }} />}
          </span>
        ) : "—"}
      </td>
    </tr>
  );
}

export default function ValuationBands({ ticker, onClose }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!ticker) return;
    setLoading(true);
    vedaValuationBands(ticker).then(setData).catch(() => setData(null)).finally(() => setLoading(false));
  }, [ticker]);

  if (!ticker) return null;

  return (
    <div className="veda-section" style={{ marginTop: 12 }}>
      <div className="veda-section-header">
        <div className="veda-section-title">
          <BarChart3 size={14} />
          <span>Valuation Bands — {ticker}</span>
        </div>
        {onClose && <button className="veda-btn-icon" style={{ fontSize: 14 }} onClick={onClose}>✕</button>}
      </div>
      {loading && <div className="veda-empty" style={{ padding: "8px 0" }}>Loading…</div>}
      {!loading && data && (
        <>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
            <thead>
              <tr style={{ borderBottom: "1px solid var(--glass-border)" }}>
                <th style={{ textAlign: "left", color: "var(--ink-4)", fontWeight: 500, padding: "4px 0", fontSize: 10, letterSpacing: "0.5px" }}>PERIOD</th>
                <th style={{ textAlign: "right", color: "var(--ink-4)", fontWeight: 500, padding: "4px 0", fontSize: 10, letterSpacing: "0.5px" }}>LOW</th>
                <th style={{ textAlign: "center", color: "var(--ink-4)", fontWeight: 500, padding: "4px 0", fontSize: 10, letterSpacing: "0.5px" }}>RANGE</th>
                <th style={{ textAlign: "right", color: "var(--ink-4)", fontWeight: 500, padding: "4px 0", fontSize: 10, letterSpacing: "0.5px" }}>HIGH</th>
                <th style={{ textAlign: "left", color: "var(--ink-4)", fontWeight: 500, padding: "4px 0", fontSize: 10, letterSpacing: "0.5px" }}>CURRENT</th>
              </tr>
            </thead>
            <tbody>
              <tr><td colSpan={5} style={{ height: 4 }}></td></tr>
              <BandRow label="P/E (5 yr)" bands={data.bands_5y} />
              <BandRow label="P/E (3 yr)" bands={data.bands_3y} />
              <BandRow label="P/E (1 yr)" bands={data.bands_1y} />
            </tbody>
          </table>
          {data.bands_5y?.n_observations > 0 && (
            <div style={{ marginTop: 6, fontSize: 10, color: "var(--ink-4)" }}>
              {data.bands_5y.n_observations} weekly observations · mid-line = median
            </div>
          )}
        </>
      )}
      {!loading && !data && (
        <div className="veda-empty" style={{ padding: "8px 0", fontSize: 11 }}>No data available</div>
      )}
    </div>
  );
}
