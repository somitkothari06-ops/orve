import { useEffect, useState, useCallback } from "react";
import { BarChart3, FileText, RefreshCw, TrendingUp, TrendingDown, Activity } from "lucide-react";
import { vedaEodReport, vedaEowReport, vedaMacroReport } from "../../api";

const REPORTS = [
  { key: "eod", label: "EOD", icon: Activity },
  { key: "eow", label: "EOW", icon: BarChart3 },
  { key: "macro", label: "Macro", icon: FileText },
];

function classNames(...args) { return args.filter(Boolean).join(" "); }

function peIndicator(pe) {
  if (pe == null) return null;
  if (pe < 18) return { color: "var(--up)", label: "Below historical average — market may be undervalued" };
  if (pe <= 24) return { color: "var(--warn)", label: "Within normal range" };
  return { color: "var(--down)", label: "Above historical average — market may be overvalued" };
}

export default function Reports() {
  const [active, setActive] = useState("eod");
  const [eod, setEod] = useState(null);
  const [eow, setEow] = useState(null);
  const [macro, setMacro] = useState(null);
  const [loading, setLoading] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [e, w, m] = await Promise.all([
        vedaEodReport().catch(() => null),
        vedaEowReport().catch(() => null),
        vedaMacroReport().catch(() => null),
      ]);
      setEod(e);
      setEow(w);
      setMacro(m);
    } catch { /* silent */ }
    setLoading(false);
  }, []);

  useEffect(() => { loadAll(); }, [loadAll]);

  const data = { eod, eow, macro }[active];

  const hasPortfolioData = eod?.portfolio_value != null && eod?.portfolio_value > 0;

  return (
    <div className="veda-section">
      <div className="veda-section-header">
        <div className="veda-section-title"><FileText size={16} /><span>Reports</span></div>
        <button className="veda-btn" onClick={loadAll} disabled={loading}>
          <RefreshCw size={14} className={loading ? "spin" : ""} /> Refresh
        </button>
      </div>

      <div className="veda-nav" style={{ marginBottom: 12 }}>
        {REPORTS.map((tab) => (
          <button
            key={tab.key}
            className={classNames("veda-nav-btn", active === tab.key && "active")}
            onClick={() => setActive(tab.key)}
          >
            <tab.icon size={14} />
            <span>{tab.label}</span>
          </button>
        ))}
      </div>

      {loading && <div className="veda-empty"><RefreshCw size={20} className="spin" /><span>Loading…</span></div>}

      {!loading && !data && (
        <div className="veda-empty">
          <FileText size={20} />
          <span>No report data yet.</span>
        </div>
      )}

      {!loading && active !== "macro" && !hasPortfolioData && eod != null && (
        <div className="veda-empty">
          <FileText size={20} />
          <span>Run batch analysis first to generate reports.</span>
          <span style={{ fontSize: 10, color: "var(--ink-4)", marginTop: 4 }}>Add holdings to your portfolio and run ranking analysis to see portfolio values and variance flags.</span>
        </div>
      )}

      {!loading && active === "eod" && eod && hasPortfolioData && (
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="veda-portfolio-summary">
            <div className="veda-summary-card">
              <small>Portfolio value</small>
              <strong className="mono">{eod.portfolio_value != null ? `\u20B9${eod.portfolio_value.toLocaleString("en-IN", { maximumFractionDigits: 0 })}` : "\u2014"}</strong>
            </div>
            <div className="veda-summary-card">
              <small>Daily P&amp;L</small>
              <strong className={classNames("mono", (eod.daily_pnl || 0) >= 0 ? "up" : "down")}>
                {eod.daily_pnl != null ? `${eod.daily_pnl >= 0 ? "+" : ""}\u20B9${Math.abs(eod.daily_pnl).toLocaleString("en-IN", { maximumFractionDigits: 0 })}` : "\u2014"}
              </strong>
            </div>
            <div className="veda-summary-card">
              <small>vs Nifty</small>
              <strong className={classNames("mono", (eod.portfolio_vs_nifty || 0) >= 0 ? "up" : "down")}>
                {eod.portfolio_vs_nifty != null ? `${eod.portfolio_vs_nifty >= 0 ? "+" : ""}${eod.portfolio_vs_nifty.toFixed(2)}%` : "\u2014"}
              </strong>
            </div>
          </div>

          {eod.portfolio_movers?.length > 0 && (
            <>
              <div className="veda-section-title"><TrendingUp size={14} /><span>Portfolio movers</span></div>
              <div className="veda-table-wrapper">
                <table className="veda-table">
                  <thead>
                    <tr><th>Ticker</th><th>Move</th><th>Direction</th></tr>
                  </thead>
                  <tbody>
                    {eod.portfolio_movers.map((m) => (
                      <tr key={m.ticker}>
                        <td><strong>{m.ticker}</strong></td>
                        <td className={classNames("mono", m.move_pct >= 0 ? "up" : "down")}>{m.move_pct >= 0 ? "+" : ""}{m.move_pct.toFixed(2)}%</td>
                        <td><span className={classNames("signal-chip", m.direction === "flat" ? "neutral" : m.direction)}>{m.direction}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}

          {eod.variance_flags?.length > 0 && (
            <>
              <div className="veda-section-title"><Activity size={14} /><span>Variance flags (live price vs analyzed upside)</span></div>
              <div className="veda-table-wrapper">
                <table className="veda-table">
                  <thead><tr><th>Ticker</th><th>Metric</th><th>Detail</th></tr></thead>
                  <tbody>
                    {eod.variance_flags.map((f, i) => (
                      <tr key={i}>
                        <td><strong>{f.ticker}</strong></td>
                        <td style={{ fontSize: 11, color: "var(--ink-4)" }}>{f.metric}</td>
                        <td style={{ fontSize: 11, color: "var(--warn)" }}>{f.detail}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
          <small style={{ color: "var(--ink-4)", fontSize: 10 }}>As of {eod.as_of}</small>
        </div>
      )}

      {!loading && active === "eow" && eow && hasPortfolioData && (
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="veda-portfolio-summary">
            <div className="veda-summary-card">
              <small>Weekly return</small>
              <strong className={classNames("mono", (eow.weekly_return_pct || 0) >= 0 ? "up" : "down")}>
                {eow.weekly_return_pct != null ? `${eow.weekly_return_pct >= 0 ? "+" : ""}${eow.weekly_return_pct.toFixed(2)}%` : "\u2014"}
              </strong>
            </div>
            <div className="veda-summary-card">
              <small>Nifty weekly</small>
              <strong className={classNames("mono", (eow.nifty_weekly_return || 0) >= 0 ? "up" : "down")}>
                {eow.nifty_weekly_return != null ? `${eow.nifty_weekly_return >= 0 ? "+" : ""}${eow.nifty_weekly_return.toFixed(2)}%` : "\u2014"}
              </strong>
            </div>
            <div className="veda-summary-card">
              <small>Alpha</small>
              <strong className={classNames("mono", (eow.alpha_pct || 0) >= 0 ? "up" : "down")}>
                {eow.alpha_pct != null ? `${eow.alpha_pct >= 0 ? "+" : ""}${eow.alpha_pct.toFixed(2)}%` : "\u2014"}
              </strong>
            </div>
            <div className="veda-summary-card">
              <small>Portfolio value</small>
              <strong className="mono">{eow.portfolio_value != null ? `\u20B9${eow.portfolio_value.toLocaleString("en-IN", { maximumFractionDigits: 0 })}` : "\u2014"}</strong>
            </div>
          </div>

          {eow.top_gainers?.length > 0 && (
            <>
              <div className="veda-section-title"><TrendingUp size={14} /><span>Top gainers</span></div>
              <div className="veda-table-wrapper">
                <table className="veda-table"><thead><tr><th>Ticker</th><th>Gain</th></tr></thead>
                  <tbody>{eow.top_gainers.map((m) => (
                    <tr key={m.ticker}><td><strong>{m.ticker}</strong></td><td className="mono up">+{m.move_pct.toFixed(2)}%</td></tr>
                  ))}</tbody></table>
              </div>
            </>
          )}

          {eow.top_losers?.length > 0 && (
            <>
              <div className="veda-section-title"><TrendingDown size={14} /><span>Top losers</span></div>
              <div className="veda-table-wrapper">
                <table className="veda-table"><thead><tr><th>Ticker</th><th>Loss</th></tr></thead>
                  <tbody>{eow.top_losers.map((m) => (
                    <tr key={m.ticker}><td><strong>{m.ticker}</strong></td><td className="mono down">{m.move_pct.toFixed(2)}%</td></tr>
                  ))}</tbody></table>
              </div>
            </>
          )}

          {eow.sectors && (
            <>
              <div className="veda-section-title"><Activity size={14} /><span>Sector allocation</span></div>
              <div className="veda-sectors-grid" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(150px, 1fr))" }}>
                {Object.entries(eow.sectors).map(([s, p]) => (
                  <div key={s} className="veda-sector-card" style={{ padding: 8 }}>
                    <div style={{ fontSize: 11, color: "var(--ink-4)" }}>{s}</div>
                    <strong className="mono">{p}%</strong>
                  </div>
                ))}
              </div>
            </>
          )}

          {eow.variance_flags?.length > 0 && (
            <>
              <div className="veda-section-title"><Activity size={14} /><span>Variance flags (live price vs analyzed upside)</span></div>
              <div className="veda-table-wrapper">
                <table className="veda-table"><thead><tr><th>Ticker</th><th>Detail</th></tr></thead>
                  <tbody>{eow.variance_flags.map((f, i) => (
                    <tr key={i}><td><strong>{f.ticker}</strong></td><td style={{ fontSize: 11, color: "var(--warn)" }}>{f.detail}</td></tr>
                  ))}</tbody></table>
              </div>
            </>
          )}
          <small style={{ color: "var(--ink-4)", fontSize: 10 }}>As of {eow.as_of}</small>
        </div>
      )}

      {!loading && active === "macro" && macro && (
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {/* Market levels */}
          <div className="veda-portfolio-summary">
            <div className="veda-summary-card">
              <small>Nifty 50</small>
              <strong className="mono" style={{ fontSize: 15 }}>{macro.nifty_level != null ? macro.nifty_level.toLocaleString("en-IN", { maximumFractionDigits: 0 }) : "\u2014"}</strong>
            </div>
            <div className="veda-summary-card">
              <small>Sensex</small>
              <strong className="mono" style={{ fontSize: 15 }}>{macro.sensex_level != null ? macro.sensex_level.toLocaleString("en-IN", { maximumFractionDigits: 0 }) : "\u2014"}</strong>
            </div>
            <div className="veda-summary-card">
              <small>USD / INR</small>
              <strong className="mono" style={{ fontSize: 15 }}>{macro.usdinr != null ? `\u20B9${macro.usdinr.toFixed(2)}` : "\u2014"}</strong>
            </div>
            <div className="veda-summary-card">
              <small>RBI Bank rate</small>
              <strong className="mono" style={{ fontSize: 15 }}>{macro.bank_rate}%</strong>
            </div>
          </div>
          {/* Nifty 50 valuations */}
          <div>
            <div style={{ fontSize: 10, color: "var(--ink-4)", marginBottom: 8, textTransform: "uppercase", letterSpacing: "0.08em" }}>Nifty 50 — source: NSE India</div>
            <div className="veda-portfolio-summary">
              <div className="veda-summary-card">
                <small>P/E</small>
                <strong className="mono" style={{
                  fontSize: 15,
                  color: peIndicator(macro.nifty_pe)?.color ?? "var(--ink)",
                }}>
                  {macro.nifty_pe != null ? `${macro.nifty_pe.toFixed(2)}x` : "\u2014"}
                </strong>
                {peIndicator(macro.nifty_pe) && (
                  <div style={{
                    fontSize: 9, color: peIndicator(macro.nifty_pe).color,
                    marginTop: 2, lineHeight: 1.3,
                  }}>
                    {peIndicator(macro.nifty_pe).label}
                  </div>
                )}
              </div>
              <div className="veda-summary-card">
                <small>P/B</small>
                <strong className="mono" style={{ fontSize: 15 }}>{macro.nifty_pb != null ? `${macro.nifty_pb.toFixed(2)}x` : "\u2014"}</strong>
              </div>
              <div className="veda-summary-card">
                <small>Div yield</small>
                <strong className="mono" style={{ fontSize: 15 }}>{macro.nifty_dy != null ? `${macro.nifty_dy.toFixed(2)}%` : "\u2014"}</strong>
              </div>
            </div>
          </div>
          {/* Nifty Midcap 150 valuations */}
          <div>
            <div style={{ fontSize: 10, color: "var(--ink-4)", marginBottom: 8, textTransform: "uppercase", letterSpacing: "0.08em" }}>Nifty Midcap 150 — source: NSE India</div>
            <div className="veda-portfolio-summary">
              <div className="veda-summary-card">
                <small>P/E</small>
                <strong className="mono" style={{
                  fontSize: 15,
                  color: peIndicator(macro.midcap150_pe)?.color ?? "var(--ink)",
                }}>
                  {macro.midcap150_pe != null ? `${macro.midcap150_pe.toFixed(2)}x` : "\u2014"}
                </strong>
                {peIndicator(macro.midcap150_pe) && (
                  <div style={{
                    fontSize: 9, color: peIndicator(macro.midcap150_pe).color,
                    marginTop: 2, lineHeight: 1.3,
                  }}>
                    {peIndicator(macro.midcap150_pe).label}
                  </div>
                )}
              </div>
              <div className="veda-summary-card">
                <small>P/B</small>
                <strong className="mono" style={{ fontSize: 15 }}>{macro.midcap150_pb != null ? `${macro.midcap150_pb.toFixed(2)}x` : "\u2014"}</strong>
              </div>
            </div>
          </div>
          <small style={{ color: "var(--ink-4)", fontSize: 10 }}>As of {macro.as_of}</small>
        </div>
      )}
    </div>
  );
}
