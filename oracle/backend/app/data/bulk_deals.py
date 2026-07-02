"""NSE bulk and block deal data via jugaad-data archives.

Uses NSEArchives.bulk_deals_raw() which hits nsearchives.nseindia.com — a
static-file CDN that doesn't require Akamai session cookies. No browser
spoofing needed.

The archive only provides the CURRENT DAY's data (refreshed after market
close). We cache for 30 minutes during market hours and filter by symbol
server-side so the UI gets a clean list.
"""
from __future__ import annotations

import csv
import io
import warnings
from datetime import date, timedelta


def _fetch_bulk_csv(target_date: date | None = None) -> str:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        from jugaad_data.nse.archives import NSEArchives  # type: ignore
    a = NSEArchives()
    if target_date:
        from jugaad_data.nse.archives import Bhavcopy
        raw = a._call_url(Bhavcopy.bulk_deal, target_date.year, target_date.month, target_date.day)
        return raw
    return a.bulk_deals_raw()


def _parse_bulk_csv(text: str) -> list[dict]:
    """Parse the bulk deals CSV into a list of dicts."""
    rows = []
    reader = csv.DictReader(io.StringIO(text))
    for row in reader:
        rows.append({
            "date":          (row.get("Date") or "").strip(),
            "symbol":        (row.get("Symbol") or "").strip().upper(),
            "security_name": (row.get("Security Name") or "").strip(),
            "client_name":   (row.get("Client Name") or "").strip(),
            "side":          (row.get("Buy/Sell") or "").strip().upper(),
            "quantity":      _safe_int(row.get("Quantity Traded")),
            "price":         _safe_float(row.get("Trade Price / Wght. Avg. Price")),
            "remarks":       (row.get("Remarks") or "").strip(),
        })
    return rows


def _safe_float(s) -> float | None:
    try:
        return float(str(s).replace(",", "").strip())
    except Exception:
        return None


def _safe_int(s) -> int | None:
    try:
        return int(str(s).replace(",", "").strip())
    except Exception:
        return None


def get_bulk_deals(symbol: str | None = None) -> dict:
    """Return today's bulk deals, optionally filtered by symbol.

    Falls back to the previous trading day on weekends/holidays when the
    NSE archive file doesn't exist yet (it only updates after market close).

    symbol should be the bare NSE symbol (e.g. "INFY", not "INFY.NS").
    """
    text = None
    error = None
    for offset in range(5):
        try:
            d = date.today() - timedelta(days=offset)
            if d.weekday() >= 5:
                continue
            text = _fetch_bulk_csv(d)
            break
        except Exception as e:
            error = e
            continue
    if text is None:
        return {"fetch_failed": True, "error": str(error), "deals": [], "date": None}

    try:
        all_deals = _parse_bulk_csv(text)
    except Exception as e:
        return {"fetch_failed": True, "error": str(e), "deals": [], "date": None}

    if symbol:
        bare = symbol.replace(".NS", "").replace(".BO", "").upper()
        deals = [d for d in all_deals if d["symbol"] == bare]
    else:
        deals = all_deals

    # Infer date from first row
    deal_date = all_deals[0]["date"] if all_deals else str(date.today())

    return {
        "fetch_failed": False,
        "date": deal_date,
        "symbol": symbol,
        "total_market_deals": len(all_deals),
        "deals": deals,
    }
