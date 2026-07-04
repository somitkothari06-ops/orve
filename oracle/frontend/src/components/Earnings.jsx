import { useEffect, useState } from "react"
import { TrendingUp, TrendingDown, Minus, Calendar, Target, Zap, Clock } from "lucide-react"
import { getEarningsCalendar } from "../api"

function UpcomingResultsBanner({ ticker }) {
  const [cal, setCal] = useState(null)
  useEffect(() => { getEarningsCalendar().then(setCal).catch(() => {}) }, [])
  if (!cal) return null
  const bare = (ticker || "").replace(".NS","").replace(".BO","").toUpperCase()
  const match = (cal.events || []).find(e => e.symbol === bare)
  if (!match) return null
  return (
    <div style={{
      background: "rgba(99,102,241,0.08)", border: "1px solid rgba(99,102,241,0.2)",
      borderRadius: 8, padding: "10px 16px", display: "flex", alignItems: "center", gap: 10,
      fontSize: 12, marginBottom: 16,
    }}>
      <Calendar size={14} style={{ color: "#818cf8", flexShrink: 0 }} />
      <span style={{ color: "#c7d2fe", fontWeight: 600 }}>Results expected in {match.days_away}d</span>
      <span style={{ color: "var(--ink-4)" }}>— {match.purpose}</span>
    </div>
  )
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api"

function fetchEarnings(ticker) {
  return fetch(`${API_BASE}/earnings/${ticker}`).then(r => {
    if (!r.ok) throw new Error(`HTTP ${r.status}`)
    return r.json()
  })
}

// ── Shimmer skeleton ──────────────────────────────────────────────────────────
function Shimmer({ className = "" }) {
  return <div className={`animate-pulse bg-white/10 rounded ${className}`} />
}
function LoadingSkeleton() {
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[...Array(4)].map((_, i) => <Shimmer key={i} className="h-24" />)}
      </div>
      <Shimmer className="h-64" />
    </div>
  )
}

// ── Stat card ────────────────────────────────────────────────────────────────
function StatCard({ icon: Icon, label, value, sub, accent }) {
  const colors = {
    green: "text-emerald-400",
    red:   "text-red-400",
    amber: "text-amber-400",
    blue:  "text-blue-400",
    grey:  "text-zinc-400",
  }
  return (
    <div className="bg-white/5 border border-white/10 rounded-xl p-4 flex flex-col gap-2">
      <div className="flex items-center gap-2 text-zinc-400 text-xs font-medium uppercase tracking-widest">
        <Icon size={13} />
        {label}
      </div>
      <div className={`text-2xl font-bold ${colors[accent] ?? "text-white"}`}>{value ?? "—"}</div>
      {sub && <div className="text-xs text-zinc-500">{sub}</div>}
    </div>
  )
}

// ── Next earnings card ────────────────────────────────────────────────────────
function NextEarningsCard({ next }) {
  if (!next || next.days_away < -30) {
    return (
      <div className="bg-white/5 border border-white/10 rounded-xl p-5">
        <div className="flex items-center gap-2 text-zinc-400 text-sm font-medium mb-2">
          <Calendar size={14} />
          Next Earnings
        </div>
        <p className="text-zinc-500 text-sm">No upcoming earnings date available</p>
      </div>
    )
  }

  const isImminent = next.days_away >= 0 && next.days_away <= 14
  const isPast = next.days_away < 0

  return (
    <div className={`rounded-xl p-5 border ${isImminent
      ? "bg-amber-500/10 border-amber-500/30"
      : "bg-white/5 border-white/10"}`}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-zinc-400 text-sm font-medium">
          <Calendar size={14} />
          Next Earnings
        </div>
        {isImminent && (
          <span className="text-xs font-semibold text-amber-400 bg-amber-400/10 px-2 py-0.5 rounded-full flex items-center gap-1">
            <Zap size={10} /> Imminent
          </span>
        )}
        {isPast && (
          <span className="text-xs text-zinc-500">Date may be stale</span>
        )}
      </div>
      <div className="mt-3 flex items-end gap-4 flex-wrap">
        <div>
          <div className="text-2xl font-bold text-white">{next.date}</div>
          <div className="text-xs text-zinc-500 mt-0.5 flex items-center gap-1">
            <Clock size={10} />
            {next.days_away >= 0 ? `${next.days_away} days away` : `${Math.abs(next.days_away)} days ago`}
          </div>
        </div>
        {next.eps_estimate != null && (
          <div className="text-right">
            <div className="text-xs text-zinc-500 uppercase tracking-wider">Expected Profit/Share</div>
            <div className="text-xl font-semibold text-white">₹{next.eps_estimate}</div>
            <div className="text-xs text-zinc-600 mt-0.5">analyst consensus EPS</div>
          </div>
        )}
      </div>
    </div>
  )
}

// ── Surprise bar ──────────────────────────────────────────────────────────────
function SurpriseBar({ pct }) {
  if (pct == null) return <span className="text-zinc-600 text-sm">—</span>
  const clamped = Math.max(-30, Math.min(30, pct))
  const width = Math.abs(clamped) / 30 * 100
  const positive = pct >= 0
  return (
    <div className="flex items-center gap-2 w-full">
      <div className="flex-1 flex items-center justify-center h-5 relative">
        {/* centre line */}
        <div className="absolute inset-x-0 top-1/2 -translate-y-1/2 h-px bg-white/10" />
        {/* bar from centre */}
        <div
          className={`absolute top-1/2 -translate-y-1/2 h-3 rounded-sm transition-all ${positive ? "bg-emerald-500/70 left-1/2" : "bg-red-500/70 right-1/2"}`}
          style={{ width: `${width / 2}%` }}
        />
      </div>
      <span className={`text-sm font-medium w-14 text-right tabular-nums ${positive ? "text-emerald-400" : "text-red-400"}`}>
        {positive ? "+" : ""}{pct.toFixed(1)}%
      </span>
    </div>
  )
}

// ── Beat/miss pill ────────────────────────────────────────────────────────────
function BeatPill({ beat }) {
  if (beat == null) return <span className="text-zinc-600 text-xs">—</span>
  return beat
    ? <span className="text-xs font-semibold text-emerald-400 bg-emerald-400/10 px-2 py-0.5 rounded-full" title="Earned more than analysts expected">Beat estimate</span>
    : <span className="text-xs font-semibold text-red-400 bg-red-400/10 px-2 py-0.5 rounded-full" title="Earned less than analysts expected">Missed estimate</span>
}

// ── History table ─────────────────────────────────────────────────────────────
function HistoryTable({ history }) {
  if (!history || history.length === 0) {
    return <p className="text-zinc-500 text-sm">No historical earnings data available.</p>
  }
  // Screener mode: no analyst estimates → show reported EPS + YoY growth instead
  // of beat/miss-vs-estimate. Detected when no row carries an estimate.
  const hasEstimates = history.some((h) => h.eps_estimate != null)

  if (!hasEstimates) {
    return (
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-white/10 text-zinc-500 text-xs uppercase tracking-wider">
              <th className="py-2 text-left font-medium">Quarter</th>
              <th className="py-2 text-right font-medium">Reported Profit/Share</th>
              <th className="py-2 pl-4 font-medium text-right">YoY growth</th>
            </tr>
          </thead>
          <tbody>
            {history.map((h, i) => (
              <tr key={i} className="border-b border-white/5 hover:bg-white/3 transition-colors">
                <td className="py-2.5 text-zinc-300 tabular-nums">{h.date}</td>
                <td className="py-2.5 text-right font-medium tabular-nums text-zinc-200">
                  {h.reported_eps != null ? `₹${h.reported_eps}` : "—"}
                </td>
                <td className={`py-2.5 pl-4 text-right font-medium tabular-nums ${
                  h.growth_yoy_pct == null ? "text-zinc-600" : h.growth_yoy_pct >= 0 ? "text-emerald-400" : "text-red-400"
                }`}>
                  {h.growth_yoy_pct == null ? "—" : `${h.growth_yoy_pct >= 0 ? "+" : ""}${h.growth_yoy_pct}%`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    )
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-white/10 text-zinc-500 text-xs uppercase tracking-wider">
            <th className="py-2 text-left font-medium">Quarter</th>
            <th className="py-2 text-right font-medium">Est. Profit/Share</th>
            <th className="py-2 text-right font-medium">Actual Profit/Share</th>
            <th className="py-2 pl-4 font-medium text-center">Result</th>
            <th className="py-2 pl-4 font-medium">Beat estimate by</th>
          </tr>
        </thead>
        <tbody>
          {history.map((h, i) => (
            <tr key={i} className="border-b border-white/5 hover:bg-white/3 transition-colors">
              <td className="py-2.5 text-zinc-300 tabular-nums">{h.date}</td>
              <td className="py-2.5 text-right text-zinc-400 tabular-nums">
                {h.eps_estimate != null ? `₹${h.eps_estimate}` : "—"}
              </td>
              <td className={`py-2.5 text-right font-medium tabular-nums ${h.beat ? "text-emerald-400" : "text-red-400"}`}>
                {h.reported_eps != null ? `₹${h.reported_eps}` : "—"}
              </td>
              <td className="py-2.5 pl-4 text-center">
                <BeatPill beat={h.beat} />
              </td>
              <td className="py-2.5 pl-4 w-40">
                <SurpriseBar pct={h.surprise_pct} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// ── Trend icon ────────────────────────────────────────────────────────────────
function TrendIcon({ trend }) {
  if (trend === "improving") return <TrendingUp size={14} className="text-emerald-400" />
  if (trend === "deteriorating") return <TrendingDown size={14} className="text-red-400" />
  return <Minus size={14} className="text-zinc-400" />
}

// ── Streak label ──────────────────────────────────────────────────────────────
function streakLabel(streak) {
  if (!streak || !streak.count) return "—"
  return `${streak.count}Q ${streak.direction === "beat" ? "beat streak" : "miss streak"}`
}
function streakAccent(streak) {
  if (!streak) return "grey"
  return streak.direction === "beat" ? "green" : "red"
}

// ── Analyst View ─────────────────────────────────────────────────────────────
const CONSENSUS_COLOR = {
  "Strong Buy":   { text: "text-emerald-400", bg: "bg-emerald-400/10", border: "border-emerald-400/20" },
  "Buy":          { text: "text-emerald-300", bg: "bg-emerald-300/10", border: "border-emerald-300/20" },
  "Hold":         { text: "text-amber-400",   bg: "bg-amber-400/10",   border: "border-amber-400/20"   },
  "Underperform": { text: "text-orange-400",  bg: "bg-orange-400/10",  border: "border-orange-400/20"  },
  "Sell":         { text: "text-red-400",     bg: "bg-red-400/10",     border: "border-red-400/20"     },
}

function AnalystView({ av }) {
  if (!av) return null
  const { total_analysts, buy_count, hold_count, sell_count, consensus, price_targets: pt } = av
  const colors = CONSENSUS_COLOR[consensus] ?? CONSENSUS_COLOR["Hold"]

  const buyPct  = total_analysts > 0 ? (buy_count  / total_analysts) * 100 : 0
  const holdPct = total_analysts > 0 ? (hold_count / total_analysts) * 100 : 0
  const sellPct = total_analysts > 0 ? (sell_count / total_analysts) * 100 : 0

  return (
    <div className="bg-white/5 border border-white/10 rounded-xl p-5 space-y-5">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h3 className="text-sm font-semibold text-zinc-300">What Analysts Think</h3>
          <p className="text-xs text-zinc-500 mt-0.5">{total_analysts} analysts covering this stock</p>
        </div>
        {consensus && (
          <span className={`text-sm font-bold px-4 py-1.5 rounded-full border ${colors.text} ${colors.bg} ${colors.border}`}>
            {consensus}
          </span>
        )}
      </div>

      {/* Buy / Hold / Sell bar */}
      {total_analysts > 0 && (
        <div className="space-y-2">
          <div className="flex rounded-full overflow-hidden h-3">
            <div className="bg-emerald-500 transition-all" style={{ width: `${buyPct}%` }} title={`${buy_count} Buy`} />
            <div className="bg-amber-400 transition-all"   style={{ width: `${holdPct}%` }} title={`${hold_count} Hold`} />
            <div className="bg-red-500 transition-all"     style={{ width: `${sellPct}%` }} title={`${sell_count} Sell`} />
          </div>
          <div className="flex gap-4 text-xs text-zinc-400">
            <span><span className="text-emerald-400 font-semibold">{buy_count}</span> say Buy</span>
            <span><span className="text-amber-400 font-semibold">{hold_count}</span> say Hold</span>
            <span><span className="text-red-400 font-semibold">{sell_count}</span> say Sell</span>
          </div>
        </div>
      )}

      {/* Price targets */}
      {pt?.mean && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 pt-2 border-t border-white/5">
          <div>
            <div className="text-xs text-zinc-500 mb-1">Current Price</div>
            <div className="text-base font-semibold text-white">₹{pt.current?.toLocaleString("en-IN") ?? "—"}</div>
          </div>
          <div>
            <div className="text-xs text-zinc-500 mb-1">Analyst Target (avg)</div>
            <div className="text-base font-semibold text-emerald-400">₹{pt.mean?.toLocaleString("en-IN") ?? "—"}</div>
            {pt.upside_pct != null && (
              <div className={`text-xs font-medium mt-0.5 ${pt.upside_pct >= 0 ? "text-emerald-500" : "text-red-400"}`}>
                {pt.upside_pct >= 0 ? "+" : ""}{pt.upside_pct}% potential upside
              </div>
            )}
          </div>
          <div>
            <div className="text-xs text-zinc-500 mb-1">Most Optimistic</div>
            <div className="text-base font-semibold text-zinc-200">₹{pt.high?.toLocaleString("en-IN") ?? "—"}</div>
          </div>
          <div>
            <div className="text-xs text-zinc-500 mb-1">Most Conservative</div>
            <div className="text-base font-semibold text-zinc-200">₹{pt.low?.toLocaleString("en-IN") ?? "—"}</div>
          </div>
        </div>
      )}

      <p className="text-xs text-zinc-600 italic">
        Source: analyst estimates aggregated by Yahoo Finance. These are predictions, not guarantees.
      </p>
    </div>
  )
}

// ── Main component ────────────────────────────────────────────────────────────
export default function Earnings({ data }) {
  const ticker = data?.ticker
  const [earningsData, setEarningsData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!ticker) return
    setLoading(true)
    setError(null)
    setEarningsData(null)
    fetchEarnings(ticker)
      .then(setEarningsData)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [ticker])

  if (!ticker) return null

  if (loading) return (
    <div className="p-6 space-y-6">
      <div className="text-zinc-400 text-sm">Loading earnings data…</div>
      <LoadingSkeleton />
    </div>
  )

  if (error) return (
    <div className="p-6">
      <div className="bg-red-500/10 border border-red-500/20 rounded-xl p-5 text-red-400 text-sm">
        {error}
        <button
          className="ml-4 text-xs underline text-red-300"
          onClick={() => { setError(null); setLoading(true); fetchEarnings(ticker).then(setEarningsData).catch(e => setError(e.message)).finally(() => setLoading(false)) }}
        >Retry</button>
      </div>
    </div>
  )

  if (!earningsData) return null

  const { source, next_earnings, history, streak, beat_rate, avg_surprise_pct, avg_growth_yoy_pct, trend, analyst_view, no_data_reason } = earningsData
  const isScreener = source === "screener"

  if (no_data_reason && !history?.length) {
    return (
      <div className="p-6">
        <div className="bg-white/5 border border-white/10 rounded-xl p-6 text-center text-zinc-500">
          {no_data_reason}
        </div>
      </div>
    )
  }

  return (
    <div className="p-6 space-y-6 max-w-5xl mx-auto">

      <UpcomingResultsBanner ticker={ticker} />

      {/* Header */}
      <div>
        <h2 className="text-lg font-semibold text-white">Earnings Tracker</h2>
        <p className="text-sm text-zinc-500 mt-0.5">{data.company_name} · last {history?.length ?? 0} reported quarters</p>
      </div>

      {isScreener && (
        <div className="bg-amber-400/5 border border-amber-400/20 rounded-xl px-4 py-3 text-xs text-amber-300/80">
          Showing <span className="font-semibold">actual reported results</span> from screener.in. Analyst
          estimates (and therefore beat/miss vs. consensus) aren't available for this stock — figures below
          are real EPS and year-over-year growth.
        </div>
      )}

      {/* Next earnings */}
      {!isScreener && <NextEarningsCard next={next_earnings} />}

      {/* Stat cards */}
      {isScreener ? (
        <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
          <StatCard
            icon={TrendingUp}
            label="Avg YoY EPS Growth"
            value={avg_growth_yoy_pct != null ? `${avg_growth_yoy_pct > 0 ? "+" : ""}${avg_growth_yoy_pct}%` : "—"}
            sub="average year-over-year growth across reported quarters"
            accent={avg_growth_yoy_pct > 0 ? "green" : avg_growth_yoy_pct < 0 ? "red" : "grey"}
          />
          <StatCard
            icon={Target}
            label="Latest EPS"
            value={history?.[0]?.reported_eps != null ? `₹${history[0].reported_eps}` : "—"}
            sub={`reported ${history?.[0]?.date ?? ""}`}
            accent="grey"
          />
          <div className="bg-white/5 border border-white/10 rounded-xl p-4 flex flex-col gap-2">
            <div className="flex items-center gap-2 text-zinc-400 text-xs font-medium uppercase tracking-widest">
              <TrendIcon trend={trend} />
              EPS Growth Trend
            </div>
            <div className={`text-2xl font-bold capitalize ${trend === "improving" ? "text-emerald-400" : trend === "deteriorating" ? "text-amber-400" : "text-zinc-300"}`}>
              {trend === "deteriorating" ? "Slowing" : trend === "improving" ? "Accelerating" : trend ?? "—"}
            </div>
            <div className="text-xs text-zinc-500">
              {trend === "deteriorating" ? "Growing, but slower each quarter" : trend === "improving" ? "Growing faster each quarter" : "Growth is steady"}
            </div>
          </div>
        </div>
      ) : (
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard
          icon={Target}
          label="Beat Rate"
          value={beat_rate != null ? `${beat_rate}%` : "—"}
          sub={`earned more than expected in ${Math.round((beat_rate ?? 0) / 100 * (history?.length ?? 0))} of last ${history?.length ?? 0} quarters`}
          accent={beat_rate >= 70 ? "green" : beat_rate >= 50 ? "amber" : "red"}
        />
        <StatCard
          icon={TrendingUp}
          label="Avg Beat Margin"
          value={avg_surprise_pct != null ? `${avg_surprise_pct > 0 ? "+" : ""}${avg_surprise_pct}%` : "—"}
          sub="how much they beat/missed estimates on average"
          accent={avg_surprise_pct > 0 ? "green" : avg_surprise_pct < 0 ? "red" : "grey"}
        />
        <StatCard
          icon={Zap}
          label="Current Streak"
          value={streakLabel(streak)}
          sub={streak ? `${streak.count} consecutive` : undefined}
          accent={streakAccent(streak)}
        />
        <div className="bg-white/5 border border-white/10 rounded-xl p-4 flex flex-col gap-2">
          <div className="flex items-center gap-2 text-zinc-400 text-xs font-medium uppercase tracking-widest">
            <TrendIcon trend={trend} />
            Beat Margin Trend
          </div>
          <div className={`text-2xl font-bold capitalize ${trend === "improving" ? "text-emerald-400" : trend === "deteriorating" ? "text-amber-400" : "text-zinc-300"}`}>
            {trend === "deteriorating" ? "Shrinking" : trend === "improving" ? "Growing" : trend ?? "—"}
          </div>
          <div className="text-xs text-zinc-500">
            {trend === "deteriorating" ? "Still beating, but by less each quarter" : trend === "improving" ? "Beating by more each quarter" : "Beat margins are steady"}
          </div>
        </div>
      </div>
      )}

      {/* Analyst view */}
      {!isScreener && <AnalystView av={analyst_view} />}

      {/* History table */}
      <div className="bg-white/5 border border-white/10 rounded-xl p-5">
        <h3 className="text-sm font-semibold text-zinc-300 mb-4">Quarterly Earnings History</h3>
        <HistoryTable history={history} />
      </div>

    </div>
  )
}
