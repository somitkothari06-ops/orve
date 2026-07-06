"""Phase 6 — EOD/EOW/Macro reporting.

Honest summaries: what moved and a plausible why, variance flags beyond a
threshold, portfolio-vs-Nifty/vs-bank. Information and variance-flagging only.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from math import sqrt

from app.data import store

VARIANCE_THRESHOLD_PCT = 2.0  # Flag moves above this
BANK_RATE = 6.5  # Indian bank rate %
NIFTY_TICKER = "^NSEI"
SENSEX_TICKER = "^BSESN"
USDINR_TICKER = "USDINR=X"

# NSE publishes real-time P/E, P/B, and dividend yield for all indices via
# their public allIndices API — no key, no cost, no proxies needed.
NSE_ALL_INDICES_URL = "https://www.nseindia.com/api/allIndices"
NSE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Referer": "https://www.nseindia.com/",
}


@dataclass
class PriceMove:
    ticker: str
    company_name: str | None
    move_pct: float
    direction: str  # "up" | "down" | "flat"
    reason_hint: str | None = None

    def to_dict(self) -> dict:
        return {
            "ticker": self.ticker,
            "company_name": self.company_name,
            "move_pct": round(self.move_pct, 2),
            "direction": self.direction,
            "reason_hint": self.reason_hint,
        }


@dataclass
class VarianceFlag:
    ticker: str
    metric: str
    actual: float
    expected: float
    variance_pct: float
    detail: str

    def to_dict(self) -> dict:
        return {
            "ticker": self.ticker,
            "metric": self.metric,
            "actual": round(self.actual, 2),
            "expected": round(self.expected, 2),
            "variance_pct": round(self.variance_pct, 2),
            "detail": self.detail,
        }


@dataclass
class ReportSection:
    title: str
    items: list
    summary: str | None = None

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "items": [i.to_dict() if hasattr(i, "to_dict") else i for i in self.items],
            "summary": self.summary,
        }


@dataclass
class EODReport:
    as_of: str
    period: str  # "EOD" | "EOW" | "MONTHLY"
    market_movers: list[PriceMove]
    portfolio_movers: list[PriceMove]
    variance_flags: list[VarianceFlag]
    portfolio_value: float | None
    daily_pnl: float | None
    portfolio_vs_nifty: float | None

    def to_dict(self) -> dict:
        return {
            "as_of": self.as_of,
            "period": self.period,
            "market_movers": [m.to_dict() for m in self.market_movers],
            "portfolio_movers": [m.to_dict() for m in self.portfolio_movers],
            "variance_flags": [f.to_dict() for f in self.variance_flags],
            "portfolio_value": round(self.portfolio_value, 2) if self.portfolio_value else None,
            "daily_pnl": round(self.daily_pnl, 2) if self.daily_pnl else None,
            "portfolio_vs_nifty": round(self.portfolio_vs_nifty, 2) if self.portfolio_vs_nifty else None,
        }


@dataclass
class EOWReport:
    as_of: str
    weekly_return_pct: float | None
    top_gainers: list[PriceMove]
    top_losers: list[PriceMove]
    variance_flags: list[VarianceFlag]
    portfolio_value: float | None
    nifty_weekly_return: float | None
    alpha_pct: float | None
    sectors: dict[str, float] | None

    def to_dict(self) -> dict:
        return {
            "as_of": self.as_of,
            "weekly_return_pct": round(self.weekly_return_pct, 2) if self.weekly_return_pct else None,
            "top_gainers": [m.to_dict() for m in self.top_gainers],
            "top_losers": [m.to_dict() for m in self.top_losers],
            "variance_flags": [f.to_dict() for f in self.variance_flags],
            "portfolio_value": round(self.portfolio_value, 2) if self.portfolio_value else None,
            "nifty_weekly_return": round(self.nifty_weekly_return, 2) if self.nifty_weekly_return else None,
            "alpha_pct": round(self.alpha_pct, 2) if self.alpha_pct else None,
            "sectors": self.sectors,
        }


@dataclass
class MacroReport:
    as_of: str
    bank_rate: float
    nifty_level: float | None
    sensex_level: float | None
    nifty_pe: float | None
    nifty_pb: float | None
    nifty_dy: float | None
    midcap150_pe: float | None
    midcap150_pb: float | None
    usdinr: float | None
    summary: str | None = None

    def to_dict(self) -> dict:
        return {
            "as_of": self.as_of,
            "bank_rate": self.bank_rate,
            "nifty_level": self.nifty_level,
            "sensex_level": self.sensex_level,
            "nifty_pe": round(self.nifty_pe, 2) if self.nifty_pe else None,
            "nifty_pb": round(self.nifty_pb, 2) if self.nifty_pb else None,
            "nifty_dy": round(self.nifty_dy, 2) if self.nifty_dy else None,
            "midcap150_pe": round(self.midcap150_pe, 2) if self.midcap150_pe else None,
            "midcap150_pb": round(self.midcap150_pb, 2) if self.midcap150_pb else None,
            "usdinr": round(self.usdinr, 2) if self.usdinr else None,
            "summary": self.summary,
        }


def _current_price(ticker: str) -> float | None:
    try:
        hist = store.price_history(ticker, "5d", use_session=False)
        if not hist.empty:
            return float(hist["Close"].iloc[-1])
    except Exception:
        pass
    return None


def _price_move(ticker: str, company_name: str | None = None) -> PriceMove | None:
    try:
        hist = store.price_history(ticker, "5d", use_session=False)
        if hist.empty or len(hist) < 2:
            return None
        prev_close = float(hist["Close"].iloc[-2])
        curr_close = float(hist["Close"].iloc[-1])
        if prev_close <= 0:
            return None
        move = ((curr_close - prev_close) / prev_close) * 100
        direction = "up" if move > 0.5 else ("down" if move < -0.5 else "flat")
        return PriceMove(ticker=ticker, company_name=company_name, move_pct=move, direction=direction)
    except Exception:
        return None


def build_eod_report(
    holdings: list[dict],
    ranking_snapshots: list[dict],
) -> EODReport:
    """Build an end-of-day report."""
    as_of = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d %H:%M IST")
    portfolio_movers = []
    market_movers = []
    variance_flags = []
    portfolio_value = 0.0
    prev_value = 0.0

    for h in holdings:
        ticker = h.get("ticker", "")
        cname = h.get("company_name")
        move = _price_move(ticker, cname)
        if move:
            portfolio_movers.append(move)
        curr_val = h.get("current_value", 0) or 0
        cost = h.get("cost_basis", 0) or 0
        portfolio_value += curr_val
        prev_value += cost

    daily_pnl = portfolio_value - prev_value if portfolio_value and prev_value else None

    nifty_move = _price_move(NIFTY_TICKER, "Nifty 50")
    if nifty_move:
        market_movers.append(nifty_move)

    portfolio_vs_nifty = None
    if daily_pnl and prev_value > 0:
        port_return = daily_pnl / prev_value * 100
        if nifty_move:
            portfolio_vs_nifty = port_return - nifty_move.move_pct

    # Variance flags: check upside vs actual price move
    for snap in ranking_snapshots:
        ticker = snap.get("ticker", "")
        upside = snap.get("upside_pct")
        snap_price = snap.get("current_price")
        if upside is not None and snap_price is not None and snap_price > 0:
            current_price = _current_price(ticker)
            if current_price is not None:
                actual_move_pct = ((current_price - snap_price) / snap_price) * 100
                variance = abs(actual_move_pct - upside)
                if variance > VARIANCE_THRESHOLD_PCT:
                    variance_flags.append(VarianceFlag(
                        ticker=ticker,
                        metric="upside_vs_price",
                        actual=round(actual_move_pct, 2),
                        expected=upside,
                        variance_pct=round(variance, 2),
                        detail=f"Expected {upside:+.1f}% upside, price moved {actual_move_pct:+.2f}% since analysis",
                    ))

    return EODReport(
        as_of=as_of,
        period="EOD",
        market_movers=market_movers[:5],
        portfolio_movers=sorted(portfolio_movers, key=lambda m: abs(m.move_pct), reverse=True)[:10],
        variance_flags=variance_flags[:5],
        portfolio_value=portfolio_value or None,
        daily_pnl=daily_pnl,
        portfolio_vs_nifty=portfolio_vs_nifty,
    )


def build_eow_report(
    holdings: list[dict],
    ranking_snapshots: list[dict],
) -> EOWReport:
    """Build an end-of-week report."""
    as_of = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d %H:%M IST")
    gainers = []
    losers = []
    variance_flags = []
    portfolio_value = 0.0
    total_cost = 0.0
    sector_map: dict[str, float] = {}

    for h in holdings:
        ticker = h.get("ticker", "")
        cname = h.get("company_name")
        move = _price_move(ticker, cname)
        if move:
            if move.move_pct > 0:
                gainers.append(move)
            elif move.move_pct < 0:
                losers.append(move)
        curr_val = h.get("current_value", 0) or 0
        cost = h.get("cost_basis", 0) or 0
        portfolio_value += curr_val
        total_cost += cost
        sec = h.get("sector", "Other")
        sector_map[sec] = sector_map.get(sec, 0) + curr_val

    gainers.sort(key=lambda m: m.move_pct, reverse=True)
    losers.sort(key=lambda m: m.move_pct)

    weekly_return = ((portfolio_value / total_cost) - 1) * 100 if total_cost > 0 else None

    nifty_hist = store.price_history(NIFTY_TICKER, "1wk", use_session=False)
    nifty_weekly = None
    if not nifty_hist.empty and len(nifty_hist) >= 2:
        nifty_weekly = ((nifty_hist["Close"].iloc[-1] / nifty_hist["Close"].iloc[0]) - 1) * 100

    alpha = (weekly_return - nifty_weekly) if weekly_return is not None and nifty_weekly is not None else None

    for snap in ranking_snapshots:
        ticker = snap.get("ticker", "")
        upside = snap.get("upside_pct")
        snap_price = snap.get("current_price")
        if upside is not None and snap_price is not None and snap_price > 0:
            current_price = _current_price(ticker)
            if current_price is not None:
                actual_move_pct = ((current_price - snap_price) / snap_price) * 100
                variance = abs(actual_move_pct - upside)
                if variance > VARIANCE_THRESHOLD_PCT:
                    variance_flags.append(VarianceFlag(
                        ticker=ticker,
                        metric="upside_vs_price",
                        actual=round(actual_move_pct, 2),
                        expected=upside,
                        variance_pct=round(variance, 2),
                        detail=f"Expected {upside:+.1f}% upside, price moved {actual_move_pct:+.2f}% since analysis",
                    ))

    sector_pct = {k: round(v / portfolio_value * 100, 1) for k, v in sorted(sector_map.items(), key=lambda x: x[1], reverse=True)} if portfolio_value > 0 else None

    return EOWReport(
        as_of=as_of,
        weekly_return_pct=weekly_return,
        top_gainers=gainers[:5],
        top_losers=losers[:5],
        variance_flags=variance_flags[:5],
        portfolio_value=portfolio_value or None,
        nifty_weekly_return=nifty_weekly,
        alpha_pct=alpha,
        sectors=sector_pct,
    )


def _fetch_price(ticker: str) -> float | None:
    try:
        hist = store.price_history(ticker, "5d", use_session=False)
        return float(hist["Close"].iloc[-1]) if not hist.empty else None
    except Exception:
        return None


def _fetch_nse_indices() -> dict[str, dict]:
    """Fetch real P/E, P/B, and dividend yield from NSE's public allIndices API.

    Returns a dict keyed by index name (e.g. 'NIFTY 50', 'NIFTY MIDCAP 150').
    Fields: pe, pb, dy (dividend yield %), last (price level).
    No API key required — NSE publishes this freely.
    """
    import json as _json
    import urllib.request as _req
    try:
        request = _req.Request(NSE_ALL_INDICES_URL, headers=NSE_HEADERS)
        with _req.urlopen(request, timeout=10) as resp:
            data = _json.loads(resp.read())
        return {
            row["index"]: {
                "pe": float(row["pe"]) if row.get("pe") not in (None, "", "0") else None,
                "pb": float(row["pb"]) if row.get("pb") not in (None, "", "0") else None,
                "dy": float(row["dy"]) if row.get("dy") not in (None, "", "0") else None,
                "last": float(row["last"]) if row.get("last") else None,
            }
            for row in data.get("data", [])
            if row.get("index")
        }
    except Exception:
        return {}


def build_macro_report() -> MacroReport:
    """Build a macro snapshot from NSE's public API (real data, no proxies)."""
    as_of = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d %H:%M IST")

    nse = _fetch_nse_indices()
    nifty = nse.get("NIFTY 50", {})
    midcap = nse.get("NIFTY MIDCAP 150", {})

    # Fallback to yfinance for Sensex and USD/INR (NSE doesn't cover those)
    sensex_level = _fetch_price(SENSEX_TICKER)
    usdinr = _fetch_price(USDINR_TICKER)

    summary_parts = [f"Bank rate: {BANK_RATE}%"]
    if nifty.get("last"):
        summary_parts.append(f"Nifty: {nifty['last']:,.0f}")
    if nifty.get("pe"):
        summary_parts.append(f"P/E: {nifty['pe']:.1f}x")
    if nifty.get("dy"):
        summary_parts.append(f"Yield: {nifty['dy']:.2f}%")
    if midcap.get("pe"):
        summary_parts.append(f"Midcap 150 P/E: {midcap['pe']:.1f}x")
    if usdinr:
        summary_parts.append(f"USD/INR: {usdinr:.2f}")

    return MacroReport(
        as_of=as_of,
        bank_rate=BANK_RATE,
        nifty_level=nifty.get("last"),
        sensex_level=round(sensex_level, 0) if sensex_level else None,
        nifty_pe=nifty.get("pe"),
        nifty_pb=nifty.get("pb"),
        nifty_dy=nifty.get("dy"),
        midcap150_pe=midcap.get("pe"),
        midcap150_pb=midcap.get("pb"),
        usdinr=usdinr,
        summary=" | ".join(summary_parts),
    )
