"""Lightweight quote endpoint — price, day change, key ratios.

Much faster than /analyze because it skips DCF, valuation engine,
indicators, LLM, and all the heavy lifting. Used by Watchlist and
Portfolio to load many stocks quickly.

Uses the shared curl_cffi Chrome session (so it isn't rate-limited harder
than the rest of the app) and falls back to screener.in for .NS/.BO tickers
when yfinance returns nothing — the same resilience the /analyze path has.
"""
from __future__ import annotations
import logging

import yfinance as yf

logger = logging.getLogger(__name__)


def _screener_quote(ticker: str) -> dict | None:
    """Best-effort quote from screener.in when yfinance is rate-limited.
    Returns None if screener also has nothing."""
    if not ticker.upper().endswith((".NS", ".BO")):
        return None
    try:
        from app.data.screener import scrape_screener, build_yfinance_info_from_screener
        sr = scrape_screener(ticker)
        if sr.fetch_failed or not sr.fundamentals_raw:
            return None
        info = build_yfinance_info_from_screener(sr.fundamentals_raw, sr.company_name, sr.financials_raw)
        price = info.get("currentPrice") or info.get("regularMarketPrice")
        return {
            "ticker": ticker,
            "fetch_failed": False,
            "source": "screener",
            "company_name": info.get("shortName") or info.get("longName", ticker),
            "price": price,
            "currency": "INR",
            "day_change_pct": None,  # screener top-ratios has no intraday change
            "market_cap": info.get("marketCap"),
            "trailing_pe": info.get("trailingPE"),
            "week_52_high": info.get("fiftyTwoWeekHigh"),
            "week_52_low": info.get("fiftyTwoWeekLow"),
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "volume": None,
        }
    except Exception as exc:  # noqa: BLE001 — best-effort fallback
        logger.warning("screener quote fallback failed for %s: %s", ticker, exc)
        return None


def get_quote(ticker: str) -> dict:
    """Return a lightweight quote dict for one ticker. Never raises —
    returns fetch_failed=True on any error so the caller can handle it."""
    try:
        from app.data.fetch import _YF_SESSION
        info = yf.Ticker(ticker, session=_YF_SESSION).info
        if not info or not (info.get("currentPrice") or info.get("regularMarketPrice")):
            raise ValueError("empty yfinance info")

        price = info.get("currentPrice") or info.get("regularMarketPrice")
        prev_close = info.get("previousClose") or info.get("regularMarketPreviousClose")
        day_change_pct = None
        if price and prev_close and prev_close > 0:
            day_change_pct = round((price - prev_close) / prev_close * 100, 2)

        return {
            "ticker": ticker,
            "fetch_failed": False,
            "source": "yfinance",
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
        # yfinance failed (rate-limited or empty) — try screener before giving up
        fallback = _screener_quote(ticker)
        if fallback is not None:
            return fallback
        return {"ticker": ticker, "fetch_failed": True, "fetch_failed_reason": str(exc)}
