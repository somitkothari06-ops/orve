"""Lightweight quote endpoint — price, day change, key ratios.

Much faster than /analyze because it skips DCF, valuation engine,
indicators, LLM, and all the heavy lifting. Used by Watchlist and
Portfolio to load many stocks quickly.
"""
from __future__ import annotations
import yfinance as yf


def get_quote(ticker: str) -> dict:
    """Return a lightweight quote dict for one ticker. Never raises —
    returns fetch_failed=True on any error so the caller can handle it."""
    try:
        info = yf.Ticker(ticker).info
        if not info:
            return {"ticker": ticker, "fetch_failed": True}

        price = info.get("currentPrice") or info.get("regularMarketPrice")
        prev_close = info.get("previousClose") or info.get("regularMarketPreviousClose")
        day_change_pct = None
        if price and prev_close and prev_close > 0:
            day_change_pct = round((price - prev_close) / prev_close * 100, 2)

        return {
            "ticker": ticker,
            "fetch_failed": False,
            "company_name": info.get("shortName") or info.get("longName", ticker),
            "price": price,
            "currency": info.get("currency", "INR"),
            "day_change_pct": day_change_pct,
            "market_cap": info.get("marketCap"),
            "trailing_pe": info.get("trailingPE"),
            "week_52_high": info.get("fiftyTwoWeekHigh"),
            "week_52_low": info.get("fiftyTwoWeekLow"),
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "volume": info.get("regularMarketVolume"),
        }
    except Exception as exc:
        return {"ticker": ticker, "fetch_failed": True, "fetch_failed_reason": str(exc)}
