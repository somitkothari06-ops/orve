"""Simple in-process TTL cache for API responses.

Why not Redis/memcached? ORVE is a single-process app. An in-process dict
is zero-dependency and sub-millisecond. Good enough until there are multiple
workers behind a load balancer.

TTL strategy:
- /analyze: 10 min — price moves slowly, indicators are the same within a session
- /peers:   15 min — fundamentals don't change minute-to-minute
- /earnings: 60 min — earnings dates are published quarterly
- /macro-context: 5 min — NSE index data refreshes every few minutes

Cache is keyed by (endpoint, ticker). Invalidated on server restart (intentional —
a fresh deploy should always fetch fresh data).
"""
from __future__ import annotations

import time
from typing import Any


class TTLCache:
    def __init__(self):
        self._store: dict[str, tuple[Any, float]] = {}

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if time.monotonic() > expires_at:
            del self._store[key]
            return None
        return value

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        self._store[key] = (value, time.monotonic() + ttl_seconds)

    def delete(self, key: str) -> None:
        self._store.pop(key, None)

    def clear(self) -> None:
        self._store.clear()

    def stats(self) -> dict:
        now = time.monotonic()
        live = {k: v for k, (v, exp) in self._store.items() if exp > now}
        return {"entries": len(live), "keys": list(live.keys())}


# Module-level singleton — shared across all requests in the process
cache = TTLCache()

# TTL constants
TTL_ANALYZE  = 10 * 60   # 10 min
TTL_PEERS    = 15 * 60   # 15 min
TTL_EARNINGS = 60 * 60   # 60 min
TTL_MACRO    =  5 * 60   #  5 min
TTL_BIZ      = 24 * 60 * 60  # 24 hr — business description rarely changes
TTL_HOLDING  =  6 * 60 * 60  #  6 hr — shareholding updates quarterly
TTL_QUOTE    =  5 * 60       #  5 min — live price quote
TTL_BULK     = 30 * 60       # 30 min — bulk deals refresh after market close
TTL_OPTIONS  =  3 * 60       #  3 min — options chain is live, refresh often
