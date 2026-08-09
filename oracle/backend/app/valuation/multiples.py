"""Multiples-based valuation: current P/E, EV/EBITDA, P/B vs. the stock's
own historical averages. Peer comparison is out of scope for Phase 1."""

from dataclasses import dataclass

import pandas as pd


@dataclass
class MultiplesSnapshot:
    pe_current: float | None
    pe_historical_avg: float | None
    ev_ebitda_current: float | None
    pb_current: float | None
    pb_historical_avg: float | None
    implied_value_per_share: float | None


def historical_pe_series(price_history: pd.DataFrame, trailing_eps: float) -> pd.Series:
    """Approximate historical P/E using current trailing EPS against
    historical closes. A true historical-EPS series would need quarterly
    fundamentals not exposed simply by yfinance; this is a reasonable
    Phase 1 proxy and is labelled as such in the UI.

    Requires trailing_eps > 0: a negative current EPS (e.g. a recent
    exceptional-charge or loss quarter) applied backward across years of
    positive prices produces an entirely negative "P/E" series whose mean
    is a nonsensical number like -91.7x — caught live on CROMPTON.NS, whose
    trailing EPS was -3.75 at the time. When current earnings are negative
    or zero, this proxy has no valid interpretation and should say so
    (empty series -> pe_historical_avg stays None) rather than show a
    number that reads as real."""
    if not trailing_eps or trailing_eps <= 0:
        return pd.Series(dtype=float)
    return price_history["Close"] / trailing_eps


def compute_multiples(
    price_history: pd.DataFrame,
    info: dict,
    book_value_per_share: float | None,
) -> MultiplesSnapshot:
    trailing_pe = info.get("trailingPE")
    if trailing_pe is not None and (trailing_pe < 0 or trailing_pe > 500):
        trailing_pe = None
    trailing_eps = info.get("trailingEps")
    enterprise_value = info.get("enterpriseValue")
    ebitda = info.get("ebitda")
    price_to_book = info.get("priceToBook")
    if price_to_book is not None and price_to_book < 0:
        price_to_book = None
    current_price = float(price_history["Close"].iloc[-1])

    pe_hist_avg = None
    if trailing_eps:
        pe_series = historical_pe_series(price_history, trailing_eps)
        pe_series = pe_series.replace([float("inf"), float("-inf")], pd.NA).dropna()
        if not pe_series.empty:
            pe_hist_avg = float(pe_series.mean())

    pb_hist_avg = None
    if book_value_per_share:
        pb_series = price_history["Close"] / book_value_per_share
        pb_hist_avg = float(pb_series.mean())

    ev_ebitda = (enterprise_value / ebitda) if (enterprise_value and ebitda) else None
    if ev_ebitda is not None and (ev_ebitda < 0 or ev_ebitda > 200):
        ev_ebitda = None

    implied_value_per_share = None
    if pe_hist_avg and trailing_eps:
        implied_value_per_share = pe_hist_avg * trailing_eps

    return MultiplesSnapshot(
        pe_current=trailing_pe,
        pe_historical_avg=pe_hist_avg,
        ev_ebitda_current=ev_ebitda,
        pb_current=price_to_book,
        pb_historical_avg=pb_hist_avg,
        implied_value_per_share=implied_value_per_share,
    )
