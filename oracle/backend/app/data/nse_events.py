"""NSE earnings/results event calendar.

Fetches upcoming corporate result announcements from NSE's event calendar API
and filters to tickers that are tracked in OrveScoreSnapshot.
"""

from __future__ import annotations

import logging
import time
from datetime import date, timedelta

logger = logging.getLogger(__name__)

_CACHE: dict = {}
_CACHE_TTL = 3600  # 1 hour

_NSE_EVENT_URL = "https://www.nseindia.com/api/event-calendar"


def _fetch_nse_events() -> list[dict]:
    try:
        from curl_cffi.requests import Session as CurlSession
        session = CurlSession(impersonate="chrome")
        session.get("https://www.nseindia.com", timeout=8)
        resp = session.get(_NSE_EVENT_URL, timeout=8)
        if resp.status_code == 200:
            return resp.json() or []
    except Exception as e:
        logger.debug("NSE event calendar fetch failed: %s", e)
    return []


def get_earnings_calendar() -> dict:
    """Return upcoming result announcements for tracked tickers, next 30 days."""
    now = time.time()
    if _CACHE.get("ts") and now - _CACHE["ts"] < _CACHE_TTL:
        return _CACHE["data"]

    raw = _fetch_nse_events()

    today = date.today()
    cutoff = today + timedelta(days=30)

    # Get tracked tickers from DB
    tracked_symbols: set[str] = set()
    try:
        from app.db.session import get_session
        from app.db.models import OrveScoreSnapshot
        session = get_session()
        try:
            snaps = session.query(OrveScoreSnapshot.ticker).distinct().all()
            for (t,) in snaps:
                bare = t.replace(".NS", "").replace(".BO", "").upper()
                tracked_symbols.add(bare)
        finally:
            session.close()
    except Exception as e:
        logger.debug("get_earnings_calendar: could not load tracked tickers: %s", e)

    events = []
    for item in raw:
        try:
            symbol = (item.get("symbol") or "").strip().upper()
            purpose = (item.get("purpose") or "").lower()
            event_date_str = (item.get("date") or "").strip()

            # Only result/earnings events
            if not any(kw in purpose for kw in ("result", "quarterly", "annual", "q1", "q2", "q3", "q4", "financial")):
                continue

            # Parse date
            try:
                from datetime import datetime
                event_date = datetime.strptime(event_date_str, "%d-%b-%Y").date()
            except Exception:
                continue

            if event_date < today or event_date > cutoff:
                continue

            is_tracked = symbol in tracked_symbols
            events.append({
                "symbol": symbol,
                "company_name": item.get("companyName") or item.get("company") or symbol,
                "event_date": event_date.isoformat(),
                "purpose": item.get("purpose") or "",
                "is_tracked": is_tracked,
                "days_away": (event_date - today).days,
            })
        except Exception:
            continue

    events.sort(key=lambda e: e["event_date"])

    out = {
        "events": events,
        "tracked_count": sum(1 for e in events if e["is_tracked"]),
        "total_count": len(events),
        "fetched_date": today.isoformat(),
    }
    _CACHE["ts"] = now
    _CACHE["data"] = out
    return out
