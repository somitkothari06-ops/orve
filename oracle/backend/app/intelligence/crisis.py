"""Crisis simulator (ORVE Engine premium feature #10).

Replays the user's *current* portfolio through a real historical crisis window
using the 2018+ price archive we now own, and shows — viscerally and factually —
how far it would have fallen and whether/when it recovered.

  "Through the COVID-19 crash your current portfolio would have fallen 38%,
   bottoming on 2020-03-23, and recovered its starting value by 2020-08-11."

Purely historical/descriptive (SEBI-safe): it re-prices today's holdings on
past prices. It is not a prediction. Portfolio drawdown is computed on a proper
aligned, forward-filled value series (not the sum of each stock's own trough,
which would overstate the fall since stocks bottom on different days).
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict


@dataclass(frozen=True)
class Crisis:
    key: str
    name: str
    start: str   # ISO date
    end: str     # ISO date
    blurb: str


# Windows chosen to span peak -> trough -> recovery, all inside the 2018+ archive.
CRISES: dict[str, Crisis] = {
    "covid": Crisis("covid", "COVID-19 crash", "2020-01-14", "2020-08-31",
                    "The fastest 30%+ drawdown in market history, and a sharp recovery."),
    "rate_hike_2022": Crisis("rate_hike_2022", "2022 rate-hike selloff", "2022-01-01", "2022-07-31",
                             "Global central banks hiking into inflation; growth/tech derated hard."),
    "nbfc_2018": Crisis("nbfc_2018", "2018 NBFC / IL&FS crisis", "2018-08-01", "2019-03-31",
                        "A credit shock that hit mid/small-caps far harder than the index."),
}


@dataclass
class HoldingImpact:
    ticker: str
    shares: float
    start_price: float
    trough_price: float
    end_price: float
    start_value: float
    end_value: float
    drawdown_pct: float       # start -> trough (worst point)
    net_pct: float            # start -> end


@dataclass
class CrisisResult:
    available: bool
    crisis_key: str | None = None
    crisis_name: str | None = None
    start: str | None = None
    end: str | None = None
    start_value: float | None = None
    trough_value: float | None = None
    trough_date: str | None = None
    end_value: float | None = None
    max_drawdown_pct: float | None = None
    net_pct: float | None = None
    recovered: bool | None = None
    recovery_date: str | None = None
    worst_holding: str | None = None
    excluded: list = field(default_factory=list)   # tickers with no data in window
    holdings: list = field(default_factory=list)
    headline: str = ""
    detail: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _window(series: list[tuple], start: str, end: str) -> list[tuple]:
    return [(d, c) for (d, c) in series if start <= d <= end and c is not None]


def simulate_crisis(holdings: list[dict], series_map: dict[str, list[tuple]],
                    crisis: Crisis, currency: str = "₹") -> CrisisResult:
    """`holdings` = [{ticker, shares}]. `series_map` = {ticker: [(date, close)]}
    ascending. Pure function — DB wrapper is `simulate_for` below."""
    # Keep only holdings with usable data in the window.
    usable, excluded = [], []
    for h in holdings:
        t = h.get("ticker")
        shares = h.get("shares") or 0
        win = _window(series_map.get(t, []), crisis.start, crisis.end)
        if shares <= 0 or len(win) < 2:
            excluded.append(t)
            continue
        usable.append((t, shares, win))

    if not usable:
        return CrisisResult(False, crisis_key=crisis.key, crisis_name=crisis.name,
                            excluded=excluded, headline="Not enough history to simulate",
                            detail="None of your holdings have price data in this crisis window.")

    # Build an aligned, forward-filled portfolio value series over the union of dates.
    all_dates = sorted({d for (_, _, win) in usable for (d, _) in win})
    last_price: dict[str, float] = {}
    idx: dict[str, int] = {t: 0 for (t, _, _) in usable}

    port_series: list[tuple] = []
    for day in all_dates:
        total = 0.0
        for (t, shares, win) in usable:
            # advance this ticker's cursor to the latest quote on/before `day`
            i = idx[t]
            while i < len(win) and win[i][0] <= day:
                last_price[t] = win[i][1]
                i += 1
            idx[t] = i
            if t in last_price:
                total += last_price[t] * shares
        port_series.append((day, total))

    start_value = port_series[0][1]
    end_value = port_series[-1][1]

    # Max drawdown from the running peak, plus the trough date.
    peak = port_series[0][1]
    trough_value = start_value
    trough_date = port_series[0][0]
    max_dd = 0.0
    for (day, val) in port_series:
        if val > peak:
            peak = val
        dd = (val - peak) / peak * 100 if peak else 0.0
        if dd < max_dd:
            max_dd = dd
        if val < trough_value:
            trough_value = val
            trough_date = day

    # Recovery: first date after the trough where value >= start_value.
    recovered = False
    recovery_date = None
    seen_trough = False
    for (day, val) in port_series:
        if day == trough_date:
            seen_trough = True
        if seen_trough and val >= start_value:
            recovered = True
            recovery_date = day
            break

    # Per-holding impact.
    impacts = []
    worst = None
    for (t, shares, win) in usable:
        sp = win[0][1]
        ep = win[-1][1]
        tp = min(c for (_, c) in win)
        dd = (tp - sp) / sp * 100 if sp else 0.0
        net = (ep - sp) / sp * 100 if sp else 0.0
        impacts.append(HoldingImpact(t, shares, round(sp, 2), round(tp, 2), round(ep, 2),
                                     round(sp * shares, 2), round(ep * shares, 2),
                                     round(dd, 1), round(net, 1)).__dict__)
        if worst is None or dd < worst[1]:
            worst = (t, dd)

    cs = currency
    net_pct = (end_value - start_value) / start_value * 100 if start_value else 0.0
    if recovered:
        rec_clause = f"and recovered its starting value by {recovery_date}"
    else:
        rec_clause = f"and had NOT recovered by {crisis.end} (still {net_pct:+.0f}% at the end)"
    headline = f"{crisis.name}: your portfolio would have fallen {abs(max_dd):.0f}%"
    detail = (f"Re-pricing your current holdings through {crisis.name} "
              f"({crisis.start} → {crisis.end}): worst drawdown {abs(max_dd):.0f}% "
              f"bottoming on {trough_date}, {rec_clause}. Hardest hit: {worst[0]} "
              f"({worst[1]:.0f}% at its low). Historical replay, not a forecast.")

    return CrisisResult(
        True, crisis_key=crisis.key, crisis_name=crisis.name, start=crisis.start, end=crisis.end,
        start_value=round(start_value, 2), trough_value=round(trough_value, 2), trough_date=trough_date,
        end_value=round(end_value, 2), max_drawdown_pct=round(max_dd, 1), net_pct=round(net_pct, 1),
        recovered=recovered, recovery_date=recovery_date, worst_holding=worst[0] if worst else None,
        excluded=excluded, holdings=impacts, headline=headline, detail=detail,
    )


def simulate_for(holdings: list[dict], crisis_key: str, resolve_ticker=None, conn=None) -> CrisisResult:
    """DB-connected wrapper: pull each holding's adjusted history from
    market_data.db and simulate. `holdings` = [{ticker, shares}]."""
    crisis = CRISES.get(crisis_key)
    if crisis is None:
        return CrisisResult(False, headline="Unknown crisis", detail=f"No crisis named '{crisis_key}'.")

    from app.data import store
    own = conn is None
    if own:
        conn = store.connect()
    try:
        series_map: dict[str, list[tuple]] = {}
        for h in holdings:
            t = h.get("ticker")
            try:
                isin = store.resolve_isin(t, conn)
                if not isin:
                    continue
                df = store.adjusted_history(isin, start=crisis.start, conn=conn)
                if df is not None and not df.empty:
                    series_map[t] = [(str(d.date()) if hasattr(d, "date") else str(d), float(c))
                                     for d, c in zip(df.index, df["Close"])]
            except Exception:
                continue
        return simulate_crisis(holdings, series_map, crisis)
    finally:
        if own:
            conn.close()
