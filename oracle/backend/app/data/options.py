"""Live NSE options chain via jugaad-data NSELive.

NSELive warms up a session by visiting the equity quotes page, then hits
/api/option-chain-v3 which works from that session. This is the same
mechanism jugaad-data uses for stock_quote — no extra tricks needed.

Only works for F&O eligible stocks (those in NSE's F&O segment).
Index options (NIFTY, BANKNIFTY) use a separate method and are not
handled here.
"""
from __future__ import annotations

import warnings


def _get_live():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        from jugaad_data.nse.live import NSELive  # type: ignore
    return NSELive()


def _max_pain(rows: list[dict]) -> float | None:
    """Classic max-pain calculation: strike where total dollar loss to option
    buyers is minimised (i.e. where writers keep the most premium).

    For each candidate strike K:
      CE pain = sum over all strikes > K of (strike - K) * CE_OI
      PE pain = sum over all strikes < K of (K - strike) * PE_OI
      total pain = CE pain + PE pain
    Max pain = K with minimum total pain.
    """
    strike_data: dict[float, tuple[int, int]] = {}
    for row in rows:
        sp = float(row.get("strikePrice", 0))
        ce_oi = int(row.get("CE", {}).get("openInterest", 0) or 0)
        pe_oi = int(row.get("PE", {}).get("openInterest", 0) or 0)
        strike_data[sp] = (ce_oi, pe_oi)

    if not strike_data:
        return None

    strikes = sorted(strike_data.keys())
    min_pain = float("inf")
    max_pain_strike = strikes[0]

    for k in strikes:
        ce_pain = sum(
            (s - k) * strike_data[s][0]
            for s in strikes if s > k
        )
        pe_pain = sum(
            (k - s) * strike_data[s][1]
            for s in strikes if s < k
        )
        pain = ce_pain + pe_pain
        if pain < min_pain:
            min_pain = pain
            max_pain_strike = k

    return max_pain_strike


def get_options_chain(symbol: str, expiry: str | None = None) -> dict:
    """Return live options chain for an NSE F&O stock.

    symbol: bare NSE symbol (e.g. "INFY", not "INFY.NS")
    expiry: "DD-Mon-YYYY" e.g. "28-Jul-2026" — defaults to nearest expiry

    Returns:
        fetch_failed: bool
        underlying_price: float
        expiry: str (active expiry)
        expiry_dates: list[str]
        pcr: float (put-call ratio by OI)
        max_pain: float
        total_ce_oi: int
        total_pe_oi: int
        market_open: bool — False when market is closed (data is from last close)
        rows: list of {strike, ce: {...}, pe: {...}}
    """
    bare = symbol.replace(".NS", "").replace(".BO", "").upper()

    try:
        nse = _get_live()

        # Get available expiries first
        contract_info = nse.option_chain_contract_info(bare)
        expiry_dates: list[str] = contract_info.get("expiryDates", [])

        if not expiry_dates:
            return {"fetch_failed": True, "error": f"{bare} has no F&O contracts (not in NSE F&O segment)", "rows": []}

        active_expiry = expiry if expiry in expiry_dates else expiry_dates[0]

        raw = nse.equities_option_chain(bare, expiry=active_expiry)
        records = raw.get("records", {})
        data_rows = records.get("data", [])
        underlying = records.get("underlyingValue") or 0

    except Exception as e:
        return {"fetch_failed": True, "error": str(e), "rows": []}

    # Build normalised rows
    rows = []
    total_ce_oi = 0
    total_pe_oi = 0

    for row in data_rows:
        sp = row.get("strikePrice", 0)
        ce = row.get("CE")
        pe = row.get("PE")

        def _side(d):
            if not d:
                return None
            return {
                "ltp":        d.get("lastPrice") or 0,
                "oi":         int(d.get("openInterest") or 0),
                "oi_change":  int(d.get("changeinOpenInterest") or 0),
                "iv":         d.get("impliedVolatility") or 0,
                "volume":     int(d.get("totalTradedVolume") or 0),
                "pchange":    d.get("pChange") or 0,
            }

        ce_norm = _side(ce)
        pe_norm = _side(pe)

        if ce_norm:
            total_ce_oi += ce_norm["oi"]
        if pe_norm:
            total_pe_oi += pe_norm["oi"]

        rows.append({"strike": sp, "ce": ce_norm, "pe": pe_norm})

    rows.sort(key=lambda r: r["strike"])

    pcr = round(total_pe_oi / total_ce_oi, 3) if total_ce_oi else 0
    mp = _max_pain(data_rows)

    # Detect if market is open: NSE trading hours 9:15–15:30 IST Mon–Fri
    from datetime import datetime, timezone, timedelta as _td
    _now_ist = datetime.now(timezone.utc) + _td(hours=5, minutes=30)
    _weekday = _now_ist.weekday()
    _time = _now_ist.hour * 60 + _now_ist.minute
    market_open = _weekday < 5 and 555 <= _time <= 930  # 9:15–15:30 IST

    return {
        "fetch_failed":     False,
        "symbol":           bare,
        "underlying_price": underlying,
        "expiry":           active_expiry,
        "expiry_dates":     expiry_dates,
        "pcr":              pcr,
        "max_pain":         mp,
        "total_ce_oi":      total_ce_oi,
        "total_pe_oi":      total_pe_oi,
        "market_open":      market_open,
        "rows":             rows,
    }
