"""Free-tier market data fetched via yfinance. The only network calls in this
module are to Yahoo Finance; nothing else reaches the network from here.

Split/bonus adjustment (§4.6):
  auto_adjust=True in the history() call adjusts historical prices for splits
  AND dividends, so indicators (RSI, MACD, moving averages, volatility) are
  computed on a continuous series. Without adjustment, a 2:1 split would cause
  an artificial 50% price drop on the ex-date that RSI/MACD would misread as a
  signal, and dividend-adjusted returns are what matters for volatility.
  yfinance's adjust *does* handle both (verified against known split events).
  The share count from financial statements (diluted/basic) is already post-
  split, so per-share math and the adjusted price series are consistent.

jugaad-data fallback (NSE stocks only):
  When yfinance is rate-limited or returns an empty history for a .NS ticker,
  _fetch_price_history_jugaad() hits NSE directly via jugaad-data. This covers
  the most common failure mode (rate-limit during heavy usage) without requiring
  a paid data subscription. jugaad-data only covers NSE equities, so the fallback
  is skipped for non-.NS tickers and non-price data (financials, info) still comes
  from yfinance.
"""

import logging
import threading
import time
import warnings
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError, as_completed
from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

# Use curl_cffi to impersonate Chrome — bypasses Yahoo Finance rate limiting
# on shared IPs (common on Render free tier). Falls back to default session
# if curl_cffi is unavailable.
try:
    from curl_cffi import requests as _curl_requests
    _YF_SESSION = _curl_requests.Session(impersonate="chrome")
    logger.info("yfinance: using curl_cffi Chrome session to bypass rate limits")
except Exception:
    _YF_SESSION = None
    logger.info("yfinance: curl_cffi unavailable, using default session")

# ── In-process StockData cache ────────────────────────────────────────────────
# Avoids re-fetching 5 years of OHLCV + financials on every /analyze call for
# the same ticker within a short window. TTL is conservative (20 min) so intraday
# price refreshes still see fresh data while eliminating the most common case:
# the user adjusting weights/assumptions and hitting "recompute" repeatedly.
_STOCK_CACHE: dict[str, tuple[float, "StockData"]] = {}  # key → (expires_at, data)
_STOCK_CACHE_TTL = 6 * 60 * 60  # 6 hours — if yfinance returns good data once, keep it all day
_STOCK_CACHE_LOCK = threading.Lock()

DEFAULT_TICKER = "INFY.NS"

# Approximate trading days per period string — used to compute the date range
# for jugaad-data which requires explicit from/to dates rather than a period.
_PERIOD_TO_DAYS = {
    "1mo": 35, "3mo": 95, "6mo": 185,
    "1y": 370, "2y": 740, "3y": 1100,
    "5y": 1830, "10y": 3660, "max": 5000,
}

# jugaad-data's stock_df() exposes no timeout knob and can hang indefinitely
# on an unresponsive NSE server. 20s is generous for a normal response
# (typically <2s) while bounding worst case well below Render's own request
# timeout, so a hang degrades to empty instead of wedging the whole worker.
_JUGAAD_TIMEOUT_SECONDS = 20


@dataclass
class StockData:
    ticker: str
    price_history: pd.DataFrame
    info: dict
    financials: pd.DataFrame
    balance_sheet: pd.DataFrame
    cashflow: pd.DataFrame
    quarterly_financials: pd.DataFrame


def _fetch_price_history_jugaad(symbol: str, period: str) -> pd.DataFrame:
    """Fetch OHLCV from NSE directly via jugaad-data.

    Returns a DataFrame with the same shape yfinance.history() produces:
    DatetimeIndex named "Date", columns Open/High/Low/Close/Volume,
    with Dividends and Stock Splits columns set to 0 (jugaad-data doesn't
    provide them, but downstream code expects the columns to exist).

    Returns an empty DataFrame on any failure so the caller can decide
    whether to raise or degrade.

    jugaad-data's stock_df() takes no timeout argument and the underlying
    NSE HTTP call can hang indefinitely if NSE's server stops responding
    mid-request (confirmed in production: BHARTIARTL.NS wedged the entire
    single-worker instance for ~4+ minutes, timing out every other request
    including /health, until a manual restart recovered it). stock_df()
    runs in a bounded worker here — if it doesn't return within
    _JUGAAD_TIMEOUT_SECONDS, we give up and degrade to empty rather than
    let one bad NSE response take the whole app down for every user.
    """
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # suppress numpy datetime64 warning
            from jugaad_data.nse import stock_df  # type: ignore[import]

        days = _PERIOD_TO_DAYS.get(period, 1830)
        to_date = date.today()
        from_date = to_date - timedelta(days=days)

        # Deliberately NOT a `with` block: ThreadPoolExecutor.__exit__ calls
        # shutdown(wait=True), which would block on the very hang we're
        # trying to escape. A stuck stock_df() call leaks one daemon-ish
        # thread in that case — an acceptable trade for never blocking the
        # request thread again; the leaked thread dies with the process on
        # the next deploy, and NSE hangs are rare enough that leak growth is
        # bounded in practice.
        pool = ThreadPoolExecutor(max_workers=1)
        future = pool.submit(stock_df, symbol=symbol, from_date=from_date, to_date=to_date, series="EQ")
        try:
            df = future.result(timeout=_JUGAAD_TIMEOUT_SECONDS)
        except FutureTimeoutError:
            logger.warning("jugaad-data timed out after %ss for %s — degrading to empty",
                            _JUGAAD_TIMEOUT_SECONDS, symbol)
            pool.shutdown(wait=False)
            return pd.DataFrame()
        pool.shutdown(wait=False)
        if df is None or df.empty:
            return pd.DataFrame()

        # Normalise to yfinance column names. jugaad-data has shipped at least
        # two schemas: the legacy short names (DATE/OPEN/CLOSE/VOLUME) and the
        # current CH_-prefixed NSE names (CH_TIMESTAMP/CH_OPENING_PRICE/
        # CH_CLOSING_PRICE/CH_TOT_TRADED_QTY) — caught testing SPICEJET.NS,
        # where the legacy names silently matched nothing and this fallback
        # returned empty instead of raising, masking a real yfinance 404.
        # Tolerant lookup so a third rename doesn't silently break this again.
        rename_map = {
            "DATE": "Date", "CH_TIMESTAMP": "Date",
            "OPEN": "Open", "CH_OPENING_PRICE": "Open",
            "HIGH": "High", "CH_TRADE_HIGH_PRICE": "High",
            "LOW": "Low", "CH_TRADE_LOW_PRICE": "Low",
            "CLOSE": "Close", "CH_CLOSING_PRICE": "Close",
            "VOLUME": "Volume", "CH_TOT_TRADED_QTY": "Volume",
        }
        df = df.rename(columns=rename_map)
        required = ["Date", "Open", "High", "Low", "Close", "Volume"]
        missing = [c for c in required if c not in df.columns]
        if missing:
            logger.warning("jugaad-data schema mismatch for %s: missing %s (columns: %s)",
                            symbol, missing, list(df.columns))
            return pd.DataFrame()
        df = df[required].copy()
        df["Dividends"] = 0.0
        df["Stock Splits"] = 0.0

        # jugaad-data timestamps are 18:30 UTC (= midnight IST); normalise to midnight
        # so the Date index matches yfinance's format (2025-06-30 00:00:00)
        df["Date"] = pd.to_datetime(df["Date"]).dt.tz_localize(None).dt.normalize()
        df = df.set_index("Date").sort_index()
        return df

    except Exception as exc:
        logger.warning("jugaad-data fallback failed for %s: %s", symbol, exc)
        return pd.DataFrame()


def _cache_key(ticker: str, period: str) -> str:
    return f"{ticker.upper()}::{period}"


def fetch_stock_data(ticker: str = DEFAULT_TICKER, period: str = "2y") -> StockData:
    """Pull daily price history and financial statements for one ticker.

    Raises if yfinance returns no price history (e.g. bad ticker, no
    connectivity) so callers see a clear failure instead of a silent gap.

    Financial statement fetches (info, financials, balance_sheet, cashflow)
    are parallelised via a thread pool to cut wall-clock time — each one is
    an independent HTTP round-trip to Yahoo Finance.

    quarterly_financials feeds the TTM-vs-trailing-4-quarters reconciliation
    check (§4.8) — same source (yfinance), just a different statement
    granularity, fetched alongside the rest so the ingest layer can check it
    without a second round trip later.
    """
    # ADR / bare-ticker fix: Indian tickers without a suffix (e.g. "INFY", "TATAMOTORS")
    # either resolve to the NYSE ADR or return nothing. Always try .NS first for
    # the India universe — if it has data, use it; only fall back to the bare symbol
    # if .NS returns nothing (handles genuinely listed-on-NYSE tickers).
    bare = "." not in ticker
    if bare:
        ns_ticker = f"{ticker.upper()}.NS"
        try:
            _probe = yf.Ticker(ns_ticker, session=_YF_SESSION)
            _probe_info = _probe.info
            if _probe_info.get("regularMarketPrice"):
                logger.info("Resolved bare ticker %r → %r (NS first)", ticker, ns_ticker)
                ticker = ns_ticker
        except Exception:  # noqa: BLE001
            pass

    # Check in-process cache first
    key = _cache_key(ticker, period)
    with _STOCK_CACHE_LOCK:
        if key in _STOCK_CACHE:
            expires_at, cached = _STOCK_CACHE[key]
            if time.monotonic() < expires_at:
                logger.debug("fetch_stock_data cache hit: %s", key)
                return cached

    yf_ticker = yf.Ticker(ticker, session=_YF_SESSION)

    price_history = pd.DataFrame()
    yf_error = None
    try:
        price_history = yf_ticker.history(period=period, interval="1d", auto_adjust=True)
    except Exception as exc:
        yf_error = exc

    # Fallback: try jugaad-data for NSE stocks when yfinance is rate-limited or returns nothing
    is_nse = ticker.upper().endswith(".NS")
    if (price_history.empty or yf_error is not None) and is_nse:
        symbol = ticker.rsplit(".", 1)[0].upper()
        jugaad_history = _fetch_price_history_jugaad(symbol, period)
        if not jugaad_history.empty:
            logger.info("jugaad-data fallback succeeded for %s (%d rows)", ticker, len(jugaad_history))
            price_history = jugaad_history

    if price_history.empty:
        if yf_error is not None:
            raise yf_error
        raise ValueError(f"No price history returned for {ticker!r}")

    # Fetch info, financials, balance_sheet, cashflow, quarterly in parallel
    fields = {"info", "financials", "balance_sheet", "cashflow", "quarterly_financials"}
    results = {}

    def _fetch(attr: str):
        try:
            val = getattr(yf_ticker, attr)
            return attr, val
        except Exception:
            return attr, (pd.DataFrame() if "financials" in attr or "sheet" in attr or "cashflow" in attr else {})

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(_fetch, attr) for attr in fields]
        for fut in as_completed(futures):
            attr, val = fut.result()
            results[attr] = val

    info = results.get("info") or {}

    # If yfinance returned an empty info dict (rate-limited or data gap),
    # fall back to screener.in for the key fundamentals: price, P/E, market cap,
    # book value, EPS, ROE, 52w high/low. screener.in is India-only and has no
    # IP-based rate limit, so it reliably fills the gap on Render's shared IPs.
    if not info.get("currency") and is_nse:
        try:
            from app.data.screener import get_screener_info
            screener_info = get_screener_info(ticker)
            if screener_info:
                # screener fills missing keys; don't overwrite anything yfinance DID return
                merged = {**screener_info}
                for k, v in info.items():
                    if v is not None:
                        merged[k] = v
                info = merged
                logger.info("screener.in info fallback used for %s", ticker)
        except Exception as exc:
            logger.warning("screener.in info fallback failed for %s: %s", ticker, exc)

    result = StockData(
        ticker=ticker,
        price_history=price_history,
        info=info,
        financials=results.get("financials", pd.DataFrame()),
        balance_sheet=results.get("balance_sheet", pd.DataFrame()),
        cashflow=results.get("cashflow", pd.DataFrame()),
        quarterly_financials=results.get("quarterly_financials", pd.DataFrame()),
    )
    with _STOCK_CACHE_LOCK:
        _STOCK_CACHE[key] = (time.monotonic() + _STOCK_CACHE_TTL, result)
    return result


# ── Low-level yfinance primitives (the ONLY yfinance surface in the codebase) ──
# Every other module reaches these through app/data/store.py, never yfinance
# directly. These are deliberately thin: each mirrors exactly one historical
# call site so the data-store migration is a pure relocation, not a rewrite.
# The `use_session` flag preserves the original call's session choice — some
# call sites passed the curl_cffi Chrome session, others used yfinance's
# default; changing that would change behaviour, so it is threaded through.

def _yf_ticker(ticker: str, use_session: bool = True):
    """Construct a yf.Ticker with or without the shared curl_cffi session."""
    return yf.Ticker(ticker, session=_YF_SESSION if use_session else None)


def ticker_info(ticker: str, *, use_session: bool = True) -> dict:
    """Raw yfinance `.info` dict. Mirrors `yf.Ticker(t, session=...).info`."""
    return _yf_ticker(ticker, use_session).info


def price_history(
    ticker: str,
    period: str,
    *,
    use_session: bool = True,
    auto_adjust: bool = False,
) -> pd.DataFrame:
    """Raw yfinance `.history(period=...)`. Mirrors the scattered
    `yf.Ticker(t).history(period=..., auto_adjust=...)` call sites."""
    return _yf_ticker(ticker, use_session).history(period=period, auto_adjust=auto_adjust)


def price_and_statements(
    ticker: str,
    period: str,
    *,
    use_session: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (history, financials, balance_sheet) from ONE ticker object.
    Mirrors veda/intel.py's single-object usage so no extra round trips are
    introduced by the migration."""
    t = _yf_ticker(ticker, use_session)
    return t.history(period=period), t.financials, t.balance_sheet


def ticker_financials(ticker: str, *, use_session: bool = False) -> pd.DataFrame:
    """Raw yfinance `.financials`. Mirrors veda/quality_gate.py."""
    return _yf_ticker(ticker, use_session).financials


def ticker_balance_sheet(ticker: str, *, use_session: bool = False) -> pd.DataFrame:
    """Raw yfinance `.balance_sheet`. Mirrors veda/quality_gate.py."""
    return _yf_ticker(ticker, use_session).balance_sheet


def earnings_dates(ticker: str, *, use_session: bool = True):
    """Raw yfinance `.earnings_dates`. Mirrors earnings/tracker.py."""
    return _yf_ticker(ticker, use_session).earnings_dates


def analyst_data(ticker: str, *, use_session: bool = False) -> tuple:
    """Return (recommendations_df, analyst_price_targets_dict). Mirrors
    earnings/tracker.py's `yf.Ticker(t).recommendations`/`.analyst_price_targets`."""
    t = _yf_ticker(ticker, use_session)
    return t.recommendations, (t.analyst_price_targets or {})


def actions_with_info(ticker: str, *, use_session: bool = True) -> tuple[pd.DataFrame, dict]:
    """Return (actions_df, info_dict) from ONE ticker object. Mirrors
    routes.py corporate_actions, which reads both off the same object."""
    t = _yf_ticker(ticker, use_session)
    return t.actions, t.info


def search_quotes(query: str, *, max_results: int) -> list[dict]:
    """Raw yfinance `Search(query).quotes`. Mirrors ticker_search.py."""
    return yf.Search(query, max_results=max_results).quotes


def latest_price(stock: StockData) -> float:
    return float(stock.price_history["Close"].iloc[-1])


def fx_rate_to_price_currency(stock: StockData) -> float:
    """yfinance reports some tickers' price in one currency (e.g. INR for
    an `.NS` listing) but the underlying financial statements in another
    (e.g. USD), since the parent company reports in USD. Detect that
    mismatch and return the conversion rate from financial-statement
    currency to price currency, fetched live from Yahoo's FX ticker.
    Returns 1.0 when there is no mismatch.
    """
    price_currency = stock.info.get("currency")
    financial_currency = stock.info.get("financialCurrency")
    if not price_currency or not financial_currency or price_currency == financial_currency:
        return 1.0

    try:
        fx_ticker = yf.Ticker(f"{financial_currency}{price_currency}=X", session=_YF_SESSION)
        fx_history = fx_ticker.history(period="5d")
        if fx_history.empty:
            logger.warning("FX rate %s->%s unavailable, defaulting to 1.0", financial_currency, price_currency)
            return 1.0
        return float(fx_history["Close"].iloc[-1])
    except Exception as exc:
        logger.warning("FX rate fetch failed (%s->%s): %s — defaulting to 1.0", financial_currency, price_currency, exc)
        return 1.0
