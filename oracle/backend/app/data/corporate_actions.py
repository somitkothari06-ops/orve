"""NSE-native corporate actions (dividends / bonuses / splits).

yfinance's dividend & split history comes from the same rate-limited Yahoo
endpoints that fail on Render's shared IP. NSE India publishes the same data
natively at /api/corporates-corporateActions, and it's reachable from Render
(the options tab already uses the NSE session). This module fetches and parses
it into the shape the /corporate-actions route already returns, so it's a
drop-in fallback. Never raises — returns fetch_failed on any error.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime

logger = logging.getLogger(__name__)


def _iso(ex_date: str | None) -> str | None:
    """'05-Jun-2026' -> '2026-06-05'. Returns the raw string if unparseable."""
    if not ex_date:
        return None
    try:
        return datetime.strptime(ex_date.strip(), "%d-%b-%Y").strftime("%Y-%m-%d")
    except ValueError:
        return ex_date


def _dividend_amount(subject: str) -> float | None:
    """Extract a rupee amount from e.g. 'Dividend - Rs 6 Per Share'."""
    m = re.search(r"rs\.?\s*([\d]+\.?[\d]*)", subject.lower())
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            return None
    return None


def get_nse_corporate_actions(ticker: str) -> dict:
    """Return {dividends, splits, currency, fetch_failed} from NSE for `ticker`.

    dividends: [{date, amount, currency, label}]  (newest first)
    splits:    [{date, ratio, label}]             (bonuses & splits, newest first)
    """
    symbol = ticker.split(".")[0].upper()
    try:
        from jugaad_data.nse.live import NSELive
        n = NSELive()
        url = (
            "https://www.nseindia.com/api/corporates-corporateActions"
            f"?index=equities&symbol={symbol}"
        )
        resp = n.s.get(url, headers=n.s.headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:  # noqa: BLE001 — best-effort; degrade gracefully
        logger.warning("NSE corporate actions failed for %s: %s", ticker, exc)
        return {"ticker": ticker, "currency": "INR", "dividends": [], "splits": [], "fetch_failed": True}

    if not isinstance(data, list):
        return {"ticker": ticker, "currency": "INR", "dividends": [], "splits": [], "fetch_failed": True}

    dividends: list[dict] = []
    splits: list[dict] = []
    for row in data:
        subject = (row.get("subject") or "").strip()
        if not subject:
            continue
        date = _iso(row.get("exDate"))
        low = subject.lower()
        if "dividend" in low:
            dividends.append({
                "date": date,
                "amount": _dividend_amount(subject),
                "currency": "INR",
                "label": subject,
            })
        elif "bonus" in low or "split" in low:
            # e.g. "Bonus 1:1", "Face Value Split (Sub-Division) - From Rs 10 to Rs 5"
            m = re.search(r"(\d+\s*:\s*\d+)", subject)
            splits.append({
                "date": date,
                "ratio": m.group(1).replace(" ", "") if m else None,
                "label": subject,
            })

    return {
        "ticker": ticker,
        "currency": "INR",
        "dividends": dividends[:20],
        "splits": splits[:20],
        "fetch_failed": False,
        "source": "nse",
    }
