"""Ticker autocomplete (friction reduction): a user shouldn't have to know
the exact Yahoo ticker symbol. Wraps yfinance's search endpoint so a query
like "tata capital" or "hdfc bank" resolves to the right symbol — the user
picks from real company names instead of guessing suffixes (.NS vs .BO) or
exact spellings.

Best-effort like the screener.in module: any failure (network, API change)
returns an empty list, never raises — autocomplete is a convenience, not a
load-bearing data source, so it must never block the user from just typing
a ticker directly and hitting enter.
"""

from __future__ import annotations

import yfinance as yf

MAX_RESULTS = 8

# Only NSE and BSE — this is an India-focused research tool.
_ALLOWED_EXCHANGES = {"NSI", "BSE"}


def search_tickers(query: str, max_results: int = MAX_RESULTS) -> list[dict]:
    query = (query or "").strip()
    if len(query) < 2:
        return []
    try:
        # Over-fetch raw results since most get filtered out below.
        results = yf.Search(query, max_results=max_results * 4).quotes
    except Exception:  # noqa: BLE001 — autocomplete is best-effort, never raise into the UI
        return []

    out = []
    seen_base: set[str] = set()
    for r in results:
        symbol = r.get("symbol")
        name = r.get("shortname") or r.get("longname")
        if not symbol or not name:
            continue
        # This is a single-stock equity research tool — futures, currencies,
        # indices and crypto quotes from yfinance's generic search are noise.
        if r.get("quoteType") not in ("EQUITY", "ETF"):
            continue
        exchange = r.get("exchange", "")
        if exchange not in _ALLOWED_EXCHANGES:
            continue
        # Filter out mutual fund scheme codes (0P0001..., 0P0000...) on BSE
        if symbol.startswith("0P"):
            continue
        # Deduplicate same base ticker across exchanges
        # (e.g. WIPRO.NS and WIPRO.BO — keep only the first/best one).
        base = symbol.split(".")[0]
        if base in seen_base:
            continue
        seen_base.add(base)
        out.append({"symbol": symbol, "name": name, "exchange": exchange, "type": r.get("quoteType")})

    # Indian listings (.NS/.BO) first — this tool is India-focused.
    out.sort(key=lambda r: 0 if r["symbol"].endswith((".NS", ".BO")) else 1)
    out = out[:max_results]

    # If nothing came back and the query looks like a bare NSE symbol
    # (all uppercase letters/digits, no dot, ≤20 chars), inject a direct
    # .NS candidate so the user can still proceed without knowing suffixes.
    if not out and query.upper() == query and "." not in query and len(query) <= 20 and query.isalnum():
        out = [{"symbol": f"{query}.NS", "name": query, "exchange": "NSI", "type": "EQUITY"}]

    return out
