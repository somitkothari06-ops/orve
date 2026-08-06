"""Portfolio correlation & risk-contribution engine (ORVE Engine feature).

The existing /veda/portfolio endpoint already flags concentration by CAPITAL
weight (>25% in one name). That misses the more dangerous case: five stocks
at 20% each look diversified by weight, but if they're all correlated 0.9
(e.g. five PSU banks, or five auto-ancillary names riding the same input-cost
cycle), the portfolio has nowhere near five independent bets — it has one.

This module adds RISK weight alongside capital weight: each position's share
of total portfolio VARIANCE, not just its share of capital. A small, highly
correlated position can dominate portfolio risk while looking harmless by
capital weight alone — that gap is the whole point of this feature.

Method: daily log returns over the trailing window (default 1y) for every
held ticker, from store.get_price_history() (same source valuation/technicals
already use — no new data path). Correlation matrix + risk contribution via
the standard risk-budgeting decomposition:
    portfolio variance = w^T Σ w
    risk contribution_i = w_i * (Σw)_i / portfolio_variance
(Roncalli, "Introduction to Risk Parity and Budgeting" — the standard
formula; no exotic optimisation, just variance decomposition.)

Honest-degradation rules (same discipline as forensic_score.py):
  - fewer than 2 holdings -> available=False, "need at least 2 positions"
  - a ticker with no price history -> excluded from the matrix, listed in
    `excluded` with a reason, rest of the calc proceeds on what's available
  - fewer than 60 overlapping trading days across holdings -> available=False
    (a correlation from a handful of days is noise, not signal)
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

MIN_HOLDINGS = 2
MIN_OVERLAPPING_DAYS = 60


def _log_returns(price_history: pd.DataFrame) -> pd.Series | None:
    try:
        close = price_history["Close"].dropna()
        if len(close) < 2:
            return None
        return np.log(close / close.shift(1)).dropna()
    except (KeyError, TypeError):
        return None


def compute_portfolio_risk(holdings: list[dict], period: str = "1y") -> dict:
    """holdings: [{"ticker": str, "shares": float, "current_price": float}, ...]
    (current_price supplied by caller — routes already fetch live quotes for
    the portfolio summary endpoint, so we don't re-fetch here.)
    """
    from app.data import store

    if len(holdings) < MIN_HOLDINGS:
        return {"available": False, "reason": f"Need at least {MIN_HOLDINGS} positions to compute correlation"}

    returns_by_ticker: dict[str, pd.Series] = {}
    excluded: list[dict] = []
    capital_weight: dict[str, float] = {}

    values = {h["ticker"]: (h.get("shares") or 0) * (h.get("current_price") or 0) for h in holdings}
    total_value = sum(values.values())
    if total_value <= 0:
        return {"available": False, "reason": "Portfolio has no positive market value"}

    for h in holdings:
        ticker = h["ticker"]
        capital_weight[ticker] = values.get(ticker, 0) / total_value
        try:
            df = store.get_price_history(ticker, period=period)
            ret = _log_returns(df) if df is not None and not df.empty else None
        except Exception as exc:
            logger.warning("portfolio_risk: price fetch failed for %s: %s", ticker, exc)
            ret = None
        if ret is None or len(ret) < 20:
            excluded.append({"ticker": ticker, "reason": "Insufficient price history"})
            continue
        returns_by_ticker[ticker] = ret

    if len(returns_by_ticker) < MIN_HOLDINGS:
        return {
            "available": False,
            "reason": "Fewer than 2 holdings have enough price history",
            "excluded": excluded,
        }

    returns_df = pd.DataFrame(returns_by_ticker).dropna()
    if len(returns_df) < MIN_OVERLAPPING_DAYS:
        return {
            "available": False,
            "reason": f"Only {len(returns_df)} overlapping trading days across holdings "
                      f"(need {MIN_OVERLAPPING_DAYS}+ for a stable correlation estimate)",
            "excluded": excluded,
        }

    tickers = list(returns_df.columns)
    cov = returns_df.cov().values  # daily covariance
    corr = returns_df.corr()

    # Renormalise capital weights over just the tickers we could price —
    # excluded positions don't participate in the risk decomposition, but
    # their capital weight among priced holdings still needs to sum to 1.
    priced_total = sum(capital_weight[t] for t in tickers)
    w = np.array([capital_weight[t] / priced_total if priced_total > 0 else 0 for t in tickers])

    portfolio_variance = float(w @ cov @ w)
    if portfolio_variance <= 0:
        return {"available": False, "reason": "Degenerate portfolio variance (identical/zero-variance holdings)"}

    marginal_contrib = cov @ w  # (Σw)_i
    risk_contrib = w * marginal_contrib / portfolio_variance  # sums to 1

    positions = []
    for i, ticker in enumerate(tickers):
        positions.append({
            "ticker": ticker,
            "capital_weight_pct": round(w[i] * 100, 1),
            "risk_weight_pct": round(float(risk_contrib[i]) * 100, 1),
            # the signal: risk share much bigger than capital share = hidden concentration
            "risk_vs_capital_gap_pct": round((float(risk_contrib[i]) - w[i]) * 100, 1),
        })
    positions.sort(key=lambda p: p["risk_weight_pct"], reverse=True)

    # Flag pairs with correlation > 0.75 — the concrete, actionable output.
    high_corr_pairs = []
    for i in range(len(tickers)):
        for j in range(i + 1, len(tickers)):
            c = float(corr.iloc[i, j])
            if c > 0.75:
                high_corr_pairs.append({"a": tickers[i], "b": tickers[j], "correlation": round(c, 2)})
    high_corr_pairs.sort(key=lambda p: p["correlation"], reverse=True)

    top_risk_share = sum(p["risk_weight_pct"] for p in positions[:2]) if len(positions) >= 2 else None
    headline = None
    if top_risk_share is not None and len(positions) >= 3:
        top_names = " + ".join(p["ticker"].replace(".NS", "").replace(".BO", "") for p in positions[:2])
        headline = f"{top_risk_share:.0f}% of your portfolio's risk comes from just {top_names}"

    return {
        "available": True,
        "period": period,
        "overlapping_trading_days": len(returns_df),
        "positions": positions,
        "high_correlation_pairs": high_corr_pairs,
        "headline": headline,
        "excluded": excluded,
    }
