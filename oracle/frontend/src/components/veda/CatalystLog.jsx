import { useEffect, useState, useCallback } from "react";
import { Plus, Zap } from "lucide-react";
import { vedaAddCatalyst, vedaListCatalysts } from "../../api";
import { motion, AnimatePresence } from "../motion";
import { classNames } from "./shared";

export default function CatalystLog() {
  const [catalysts, setCatalysts] = useState([]);
  const [tickerFilter, setTickerFilter] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ ticker: "", event_type: "", headline: "", description: "", source_url: "", event_date: "", estimated_value_inr: "", materiality: "medium" });

  const load = useCallback(async () => {
    try {
      const data = await vedaListCatalysts(tickerFilter || undefined);
      setCatalysts(data.catalysts);
    } catch { setCatalysts([]); }
  }, [tickerFilter]);

  useEffect(() => { load(); }, [load]);

  async function submit(e) {
    e.preventDefault();
    try {
      await vedaAddCatalyst(form.ticker, form.event_type, form.headline, form.description,
        form.source_url || undefined, form.event_date || undefined,
        form.estimated_value_inr ? parseFloat(form.estimated_value_inr) : undefined,
        form.materiality);
      setShowForm(false);
      setForm({ ticker: "", event_type: "", headline: "", description: "", source_url: "", event_date: "", estimated_value_inr: "", materiality: "medium" });
      load();
    } catch { /* best-effort */ }
  }

  return (
    <div className="veda-section">
      <div className="veda-section-header">
        <div className="veda-section-title"><Zap size={16} /><span>Catalyst Tracker</span></div>
        <div className="veda-toolbar">
          <input
            value={tickerFilter}
            onChange={(e) => setTickerFilter(e.target.value)}
            placeholder="Filter by ticker…"
            className="veda-input-sm"
          />
          <button className="veda-btn" onClick={() => setShowForm(!showForm)}>
            <Plus size={14} /> Add catalyst
          </button>
        </div>
      </div>

      <AnimatePresence>
        {showForm && (
          <motion.form
            initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }} className="veda-catalyst-form"
            onSubmit={submit}
          >
            <div className="veda-form-row">
              <input placeholder="Ticker *" value={form.ticker} onChange={(e) => setForm({ ...form, ticker: e.target.value })} required />
              <input placeholder="Event type * (earnings, buyback, fpo…)" value={form.event_type} onChange={(e) => setForm({ ...form, event_type: e.target.value })} required />
              <input placeholder="Headline *" value={form.headline} onChange={(e) => setForm({ ...form, headline: e.target.value })} required />
            </div>
            <div className="veda-form-row">
              <input placeholder="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              <input placeholder="Source URL" value={form.source_url} onChange={(e) => setForm({ ...form, source_url: e.target.value })} />
              <input type="date" value={form.event_date} onChange={(e) => setForm({ ...form, event_date: e.target.value })} />
            </div>
            <div className="veda-form-row">
              <input type="number" placeholder="Est. value (₹ Cr)" value={form.estimated_value_inr} onChange={(e) => setForm({ ...form, estimated_value_inr: e.target.value })} />
              <select value={form.materiality} onChange={(e) => setForm({ ...form, materiality: e.target.value })}>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
              <button type="submit" className="veda-btn"><Plus size={14} /> Save</button>
            </div>
          </motion.form>
        )}
      </AnimatePresence>

      {catalysts.length === 0 ? (
        <div className="veda-empty"><Zap size={20} /><span>No catalyst events logged yet.</span></div>
      ) : (
        <div className="veda-catalyst-list">
          {catalysts.map((c) => (
            <div key={c.id} className="veda-catalyst-item">
              <div className="veda-catalyst-meta">
                <span className="mono">{c.ticker}</span>
                <span className={classNames("catalyst-type", c.event_type)}>{c.event_type}</span>
                <span className={classNames("materiality-badge", c.materiality)}>{c.materiality}</span>
                <span className="mono">{c.event_date}</span>
              </div>
              <div className="veda-catalyst-headline">{c.headline}</div>
              {c.description && <div className="veda-catalyst-desc">{c.description}</div>}
              {c.source_url && <a href={c.source_url} target="_blank" rel="noreferrer" className="veda-catalyst-source">Source</a>}
              {c.estimated_value_inr != null && <div className="veda-catalyst-value">₹{c.estimated_value_inr} Cr</div>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
