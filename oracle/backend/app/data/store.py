"""app/data/store.py — the single Data Store choke point.

Every module that needs market data (prices, quotes, company info, statements,
corporate actions, ticker search) goes through THIS module. Callers never
reach the market-data vendor directly and never know where the data
physically came from.

Phase 1 (current state) is a PURE RELOCATION. The store delegates to the
low-level primitives in `app/data/fetch.py` — the only module permitted to
touch the vendor package. Behaviour is byte-for-byte identical to the old
inline call sites; the `use_session` flags below preserve each site's original
session choice. Later phases swap the internals to serve from our own ingested
`market_data.db` first, with the fallback chain writing through — and NO caller
changes when that happens. That is the whole point of the choke point.

Local DB: `market_data.db`, deliberately SEPARATE from the app DB (`oracle.db`).
A corruption or rebuild of market data must never be able to touch user data
(portfolios, alerts, journal). Phase 1 creates the schema (Task 1.2) and
demonstrates the write-through on the quote path; Phases 2–3 fill the price and
fundamentals tables from our own ingestion.

Provenance reuses `contract.py`'s `Source` enum (Source.MARKET_DATA) — we do
not invent a parallel taxonomy.
"""

from __future__ import annotations

import logging
import os
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor, TimeoutError as _FutureTimeoutError
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from app.data import fetch
from app.data.contract import Source

logger = logging.getLogger(__name__)

# ── market_data.db location — beside oracle.db, but a distinct file ────────────
_MARKET_DB_PATH = Path(__file__).resolve().parents[3] / "data" / "market_data.db"
_SCHEMA_LOCK = threading.Lock()
_schema_ready = False

_SCHEMA_DDL = """
CREATE TABLE IF NOT EXISTS eod_prices (
  isin TEXT NOT NULL, trade_date TEXT NOT NULL,
  symbol TEXT NOT NULL, series TEXT NOT NULL,
  open REAL, high REAL, low REAL, close REAL, prev_close REAL,
  volume INTEGER, turnover REAL,
  delivery_qty INTEGER, delivery_pct REAL,
  source TEXT NOT NULL, ingested_at TEXT NOT NULL,
  PRIMARY KEY (isin, trade_date)
);
CREATE TABLE IF NOT EXISTS symbol_map (
  symbol TEXT NOT NULL, isin TEXT NOT NULL,
  valid_from TEXT NOT NULL, valid_to TEXT,
  company_name TEXT, PRIMARY KEY (symbol, valid_from)
);
CREATE TABLE IF NOT EXISTS corporate_actions (
  isin TEXT NOT NULL, ex_date TEXT NOT NULL,
  action_type TEXT NOT NULL,
  ratio_num REAL, ratio_den REAL, amount REAL,
  raw_text TEXT, source TEXT, PRIMARY KEY (isin, ex_date, action_type)
);
CREATE TABLE IF NOT EXISTS ingest_log (
  job TEXT NOT NULL, target_date TEXT NOT NULL,
  status TEXT NOT NULL,
  rows INTEGER, error TEXT, ran_at TEXT NOT NULL,
  PRIMARY KEY (job, target_date, ran_at)
);
-- Phase 1 write-through cache for quotes. Keyed by symbol (not ISIN yet — the
-- symbol↔ISIN master arrives in Phase 3). Kept distinct from eod_prices, whose
-- rows are unadjusted official bhavcopy figures from Phase 2 ingestion.
CREATE TABLE IF NOT EXISTS quote_cache (
  symbol TEXT NOT NULL, as_of TEXT NOT NULL,
  payload TEXT NOT NULL, source TEXT NOT NULL,
  cached_at TEXT NOT NULL,
  PRIMARY KEY (symbol, as_of)
);
"""


# Split the DDL into individual statements so schema creation works on both
# sqlite3 (local/dev/tests) and libSQL/Turso (prod) — libSQL has no executescript.
_SCHEMA_STATEMENTS = [s.strip() for s in _SCHEMA_DDL.split(";") if s.strip() and not s.strip().startswith("--")]


_TURSO_QUERY_TIMEOUT_SECONDS = 18

# Methods that do real network I/O against Turso — bounded below so a Turso-side
# hang (a real, observed failure mode: multi-second TLS handshake timeouts hit
# during today's bulk sync) degrades one request instead of blocking the whole
# single-worker app for every user. libsql.connect()'s own `timeout` kwarg
# governs local lock-wait semantics, not the underlying HTTP round-trip, so it
# does not cover this — confirmed live in production: a hung Turso call inside
# the delivery-signal path stalled the entire instance (including /health)
# for minutes until a manual restart, well past the request's own deadline.
_BOUNDED_METHODS = {"execute", "executemany", "executescript", "commit", "cursor", "close"}


class _TimeoutBoundedCursor:
    """Wraps a cursor so fetchone/fetchall/fetchmany are also bounded — the
    actual network round-trip could land on either execute() or the fetch
    call depending on whether the client buffers eagerly, so both sides need
    the same guard rather than assuming one or the other."""

    def __init__(self, cursor, pool: ThreadPoolExecutor, timeout_seconds: float):
        self._cursor = cursor
        self._pool = pool
        self._timeout = timeout_seconds

    def _bounded(self, fn, *args, **kwargs):
        future = self._pool.submit(fn, *args, **kwargs)
        try:
            return future.result(timeout=self._timeout)
        except _FutureTimeoutError as exc:
            logger.error("Turso cursor call timed out after %ss (%s)", self._timeout, fn.__name__)
            raise TimeoutError(f"Turso operation '{fn.__name__}' timed out after {self._timeout}s") from exc

    def execute(self, *args, **kwargs):
        return self._bounded(self._cursor.execute, *args, **kwargs)

    def fetchone(self, *args, **kwargs):
        return self._bounded(self._cursor.fetchone, *args, **kwargs)

    def fetchall(self, *args, **kwargs):
        return self._bounded(self._cursor.fetchall, *args, **kwargs)

    def fetchmany(self, *args, **kwargs):
        return self._bounded(self._cursor.fetchmany, *args, **kwargs)

    def __iter__(self):
        return iter(self._bounded(self._cursor.fetchall))

    def __getattr__(self, name):
        return getattr(self._cursor, name)


class _TimeoutBoundedConnection:
    """Wraps a DB-API connection so the network-I/O-bearing methods run in a
    single-worker pool with a hard timeout. Only used for the Turso branch —
    local sqlite3 (dev/tests) is always fast and file-backed, no hang risk."""

    def __init__(self, conn, timeout_seconds: float = _TURSO_QUERY_TIMEOUT_SECONDS):
        self._conn = conn
        self._timeout = timeout_seconds
        self._pool = ThreadPoolExecutor(max_workers=1)

    def _bounded(self, fn, *args, **kwargs):
        future = self._pool.submit(fn, *args, **kwargs)
        try:
            return future.result(timeout=self._timeout)
        except _FutureTimeoutError as exc:
            logger.error("Turso call timed out after %ss (%s)", self._timeout, fn.__name__)
            raise TimeoutError(f"Turso operation '{fn.__name__}' timed out after {self._timeout}s") from exc

    def execute(self, *args, **kwargs):
        raw_cursor = self._bounded(self._conn.execute, *args, **kwargs)
        return _TimeoutBoundedCursor(raw_cursor, self._pool, self._timeout)

    def executemany(self, *args, **kwargs):
        return self._bounded(self._conn.executemany, *args, **kwargs)

    def executescript(self, *args, **kwargs):
        return self._bounded(self._conn.executescript, *args, **kwargs)

    def commit(self, *args, **kwargs):
        return self._bounded(self._conn.commit, *args, **kwargs)

    def cursor(self, *args, **kwargs):
        raw_cursor = self._bounded(self._conn.cursor, *args, **kwargs)
        return _TimeoutBoundedCursor(raw_cursor, self._pool, self._timeout)

    def close(self, *args, **kwargs):
        try:
            self._bounded(self._conn.close, *args, **kwargs)
        finally:
            self._pool.shutdown(wait=False)

    def __getattr__(self, name):
        # Anything not explicitly bounded above (e.g. attribute access,
        # rollback) falls through to the real connection unchanged.
        return getattr(self._conn, name)


def _dbapi_connect():
    """Return a DB-API connection to the market-data store.

    Production (Turso): if TURSO_DATABASE_URL is set, connect to the hosted
    libSQL database — SQLite-compatible, so every execute/executemany/commit in
    this codebase works unchanged. The ingester (GitHub Actions) writes to it and
    the Render app reads from it; neither keeps data on anyone's laptop. Wrapped
    in _TimeoutBoundedConnection so a Turso-side hang can't wedge the app.

    Dev / tests / no-env: a local sqlite3 file at market_data.db. This is the
    default and the only path exercised by the test suite.
    """
    url = os.getenv("TURSO_DATABASE_URL")
    token = os.getenv("TURSO_AUTH_TOKEN")
    if url:
        import libsql  # provided by the `libsql` package; only needed in prod
        # Remote connection to the Turso primary. (Embedded-replica mode — a
        # synced local file for faster reads — is a later optimisation.)
        raw_conn = libsql.connect(database=url, auth_token=token)
        return _TimeoutBoundedConnection(raw_conn)
    _MARKET_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(str(_MARKET_DB_PATH))


def _conn():
    """Open a connection to the market-data store, creating the schema once."""
    global _schema_ready
    conn = _dbapi_connect()
    if not _schema_ready:
        with _SCHEMA_LOCK:
            if not _schema_ready:
                ensure_schema(conn)
                _schema_ready = True
    return conn


def market_db_path() -> Path:
    """Expose the DB path for ops/health checks and tests."""
    return _MARKET_DB_PATH


def connect() -> sqlite3.Connection:
    """Public handle to market_data.db with the schema ensured. Used by the
    ingestion jobs (Phase 2) and anything that reads/writes the local tables."""
    return _conn()


def last_ingested_date(conn=None) -> str | None:
    """Most recent trade_date with a SUCCESS ingest, or None. Powers the app's
    'Data as of …' freshness banner and staleness alerting."""
    own = conn is None
    if own:
        conn = connect()
    try:
        row = conn.execute(
            "SELECT MAX(target_date) FROM ingest_log WHERE status = 'SUCCESS'"
        ).fetchone()
        return row[0] if row else None
    finally:
        if own:
            conn.close()


def ensure_schema(conn) -> None:
    """Create the market-data schema on an arbitrary connection (a test's temp
    DB, or a fresh Turso database). Idempotent — every table is CREATE TABLE IF
    NOT EXISTS. Runs statements individually so it works on libSQL too (no
    executescript there)."""
    for stmt in _SCHEMA_STATEMENTS:
        conn.execute(stmt)
    conn.commit()


# ── Typed return shapes (Task 1.1). Every datum carries as_of + source. ────────

@dataclass
class Quote:
    ticker: str
    price: float | None
    prev_close: float | None
    day_change_pct: float | None
    currency: str
    as_of: date
    source: Source
    is_delayed: bool = True


@dataclass
class CompanyInfo:
    ticker: str
    name: str | None
    sector: str | None
    industry: str | None
    shares_outstanding: float | None
    market_cap: float | None
    as_of: date
    source: Source


@dataclass
class Fundamentals:
    """Fields that valuation/build.py and Fundamentals.jsx actually consume,
    surfaced from the raw yfinance info dict. Enumerated here so a future
    primary-source (XBRL) implementation has an explicit contract to satisfy:
      trailing_pe, forward_pe, price_to_book, market_cap, enterprise_value,
      ebitda, total_debt, total_cash, free_cashflow, trailing_eps,
      book_value, return_on_equity, revenue, profit_margins, currency.
    """
    ticker: str
    raw: dict
    as_of: date
    source: Source


# ── Raw passthrough accessors — the Phase-1 migration workhorses ──────────────
# These return EXACTLY what the old inline yfinance calls returned, so the 12
# call sites change only which module they import from. Screener/NSE fallback
# logic stays in the callers (it is not yfinance and does not belong to the
# choke point yet); only the yfinance primitive itself moves here.

def ticker_info(ticker: str, *, use_session: bool = True) -> dict:
    """Raw yfinance `.info` dict."""
    return fetch.ticker_info(ticker, use_session=use_session)


def probe_info(ticker: str) -> dict:
    """`.info` via yfinance's default session (session=None). Used by the
    ticker-search `.NS` probe fallback."""
    return fetch.ticker_info(ticker, use_session=False)


def price_history(
    ticker: str,
    period: str,
    *,
    use_session: bool = True,
    auto_adjust: bool = False,
) -> pd.DataFrame:
    """Raw yfinance `.history(period=...)`."""
    return fetch.price_history(
        ticker, period, use_session=use_session, auto_adjust=auto_adjust
    )


def price_and_statements(
    ticker: str,
    period: str,
    *,
    use_session: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(history, financials, balance_sheet) from one ticker object."""
    return fetch.price_and_statements(ticker, period, use_session=use_session)


def ticker_financials(ticker: str, *, use_session: bool = False) -> pd.DataFrame:
    """Raw yfinance `.financials`."""
    return fetch.ticker_financials(ticker, use_session=use_session)


def ticker_balance_sheet(ticker: str, *, use_session: bool = False) -> pd.DataFrame:
    """Raw yfinance `.balance_sheet`."""
    return fetch.ticker_balance_sheet(ticker, use_session=use_session)


def earnings_dates(ticker: str, *, use_session: bool = True):
    """Raw yfinance `.earnings_dates`."""
    return fetch.earnings_dates(ticker, use_session=use_session)


def analyst_data(ticker: str, *, use_session: bool = False) -> tuple:
    """(recommendations_df, analyst_price_targets_dict)."""
    return fetch.analyst_data(ticker, use_session=use_session)


def actions_with_info(ticker: str, *, use_session: bool = True) -> tuple[pd.DataFrame, dict]:
    """(actions_df, info_dict) from one ticker object."""
    return fetch.actions_with_info(ticker, use_session=use_session)


def search_quotes(query: str, *, max_results: int) -> list[dict]:
    """Raw yfinance `Search(query).quotes` list."""
    return fetch.search_quotes(query, max_results=max_results)


# ── Typed convenience API (Task 1.1) + quote write-through demo (Gate 3.3) ─────

def _today_ist() -> date:
    """Today's date in IST (UTC+5:30) — the exchange calendar ORVE runs on."""
    return (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date()


# Rough calendar-day spans per yfinance period string, for DB-served windows.
_PERIOD_DAYS = {
    "1mo": 31, "3mo": 93, "6mo": 186, "1y": 366, "2y": 731,
    "3y": 1097, "5y": 1827, "10y": 3653, "max": 36525,
}


def _period_start(period: str) -> str:
    days = _PERIOD_DAYS.get(period, 731)
    return (_today_ist() - timedelta(days=days)).isoformat()


def resolve_isin(ticker: str, conn) -> str | None:
    """Map a ticker like 'INFY.NS' to its ISIN using our own data. Prefers the
    symbol_map master; falls back to the most recent eod_prices row for the
    symbol. Returns None if we've never ingested it."""
    sym = ticker.split(".")[0].upper()
    row = conn.execute(
        "SELECT isin FROM symbol_map WHERE symbol=? AND valid_to IS NULL LIMIT 1", (sym,)
    ).fetchone()
    if row:
        return row[0]
    row = conn.execute(
        "SELECT isin FROM eod_prices WHERE symbol=? ORDER BY trade_date DESC LIMIT 1", (sym,)
    ).fetchone()
    return row[0] if row else None


def _price_history_from_db(ticker: str, period: str) -> pd.DataFrame | None:
    """Adjusted history for `ticker` from our own DB, or None if we can't serve
    it (unknown symbol / no rows) so the caller can fall back."""
    conn = connect()
    try:
        isin = resolve_isin(ticker, conn)
        if not isin:
            return None
        df = adjusted_history(isin, start=_period_start(period), conn=conn)
        return df if df is not None and not df.empty else None
    finally:
        conn.close()


def get_price_history(ticker: str, period: str = "2y") -> pd.DataFrame:
    """Adjusted daily OHLCV (same shape yfinance.history returns).

    When ORVE_PRICES_FROM_DB=1 (the Phase-2.6 flip), serve from our own ingested
    market_data.db first and fall back to yfinance only on a miss. The flag is
    OFF by default so nothing changes in production until we've validated the
    DB series against yfinance — flipping it is a one-env-var switch, no code
    change and no caller change.
    """
    if os.getenv("ORVE_PRICES_FROM_DB") == "1":
        try:
            df = _price_history_from_db(ticker, period)
            if df is not None:
                logger.info("get_price_history: served %s from market_data.db", ticker)
                return df
        except Exception as exc:  # noqa: BLE001 — never let DB issues break prices
            logger.warning("DB price serve failed for %s: %s — falling back", ticker, exc)
    return fetch.price_history(ticker, period, use_session=True, auto_adjust=True)


def adjusted_history(isin: str, start: str | None = None, conn: sqlite3.Connection | None = None) -> pd.DataFrame:
    """Split/bonus-adjusted OHLCV for `isin` from local market_data.db (Task 2.5).
    Continuous series across splits, matching yfinance auto_adjust. Empty
    DataFrame if the instrument has no ingested rows yet."""
    from app.data import adjust
    own = conn is None
    if own:
        conn = connect()
    try:
        return adjust.adjusted_history(conn, isin, start)
    finally:
        if own:
            conn.close()


def _read_cached_quote(symbol: str, as_of: str) -> dict | None:
    conn = _conn()
    try:
        row = conn.execute(
            "SELECT payload FROM quote_cache WHERE symbol=? AND as_of=?",
            (symbol.upper(), as_of),
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    import json
    return json.loads(row[0])


def _write_cached_quote(symbol: str, as_of: str, payload: dict, source: str) -> None:
    import json
    conn = _conn()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO quote_cache (symbol, as_of, payload, source, cached_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (symbol.upper(), as_of, json.dumps(payload), source,
             datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def get_quote(ticker: str) -> Quote:
    """Last close / prev close / day change for one ticker, with write-through
    to market_data.db. The FIRST call for a ticker+day fetches via the fallback
    chain and writes through; the SECOND serves from the DB (logged) — this is
    the mechanism Phase 2 generalises to full EOD serving.

    Note: this typed accessor is additive. The byte-sensitive lightweight quote
    used by Watchlist/Portfolio still lives in api/quote.py; this does not alter
    it. Phases 2+ migrate that path onto this write-through once DB serving is
    proven safe.
    """
    symbol = ticker.upper()
    as_of = _today_ist().isoformat()

    cached = _read_cached_quote(symbol, as_of)
    if cached is not None:
        logger.info("store.get_quote: served %s from market_data.db (as_of %s)", symbol, as_of)
        return Quote(
            ticker=ticker,
            price=cached.get("price"),
            prev_close=cached.get("prev_close"),
            day_change_pct=cached.get("day_change_pct"),
            currency=cached.get("currency", "INR"),
            as_of=date.fromisoformat(as_of),
            source=Source.MARKET_DATA,
        )

    info = ticker_info(ticker, use_session=True)
    price = info.get("currentPrice") or info.get("regularMarketPrice")
    prev_close = info.get("previousClose") or info.get("regularMarketPreviousClose")
    day_change_pct = None
    if price and prev_close and prev_close > 0:
        day_change_pct = round((price - prev_close) / prev_close * 100, 2)
    currency = info.get("currency", "INR")

    payload = {"price": price, "prev_close": prev_close,
               "day_change_pct": day_change_pct, "currency": currency}
    _write_cached_quote(symbol, as_of, payload, Source.MARKET_DATA.value)
    logger.info("store.get_quote: fetched %s live, wrote through to market_data.db", symbol)

    return Quote(
        ticker=ticker, price=price, prev_close=prev_close,
        day_change_pct=day_change_pct, currency=currency,
        as_of=date.fromisoformat(as_of), source=Source.MARKET_DATA,
    )


def get_company_info(ticker: str) -> CompanyInfo:
    """Name/sector/industry/shares/market-cap, from the raw info dict."""
    info = ticker_info(ticker, use_session=True)
    return CompanyInfo(
        ticker=ticker,
        name=info.get("shortName") or info.get("longName"),
        sector=info.get("sector"),
        industry=info.get("industry"),
        shares_outstanding=info.get("sharesOutstanding"),
        market_cap=info.get("marketCap"),
        as_of=_today_ist(),
        source=Source.MARKET_DATA,
    )


def get_fundamentals(ticker: str) -> Fundamentals:
    """The fundamentals fields consumed by valuation/build.py and
    Fundamentals.jsx, surfaced from the raw info dict (see docstring above)."""
    info = ticker_info(ticker, use_session=True)
    return Fundamentals(
        ticker=ticker, raw=info, as_of=_today_ist(), source=Source.MARKET_DATA,
    )
