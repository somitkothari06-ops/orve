"""yfinance historical seed (Spec 3 — optional deep-history backfill).

Fills price history OLDER than what NSE's official bhavcopy archive serves, so
the app can show a long, "complete" chart. This is a lower-provenance source
(tagged source='YFINANCE') and is used only to backfill gaps — it never
overwrites official bhavcopy rows.

Two correctness rules make this safe to blend with the official pipeline:

1. RAW prices only. We fetch yfinance with auto_adjust=False so its OHLC is
   unadjusted, exactly like bhavcopy — then our own adjust.py applies splits
   uniformly across the whole series. (Storing yfinance's *adjusted* prices
   would double-adjust once our layer runs.)
2. INSERT OR IGNORE. Official rows always win; yfinance only fills (isin,
   trade_date) slots we don't already have — i.e. the older history.

We also harvest the split events yfinance reports (its 'Stock Splits' column,
which already folds bonuses in) into corporate_actions, so pre-bhavcopy splits
adjust correctly. ISINs come from our own eod_prices (symbols we already ingested
from 2018+); symbols we've never seen (delisted before our window) are skipped.
"""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import time
from datetime import date, datetime, timedelta, timezone

from app.data import store
from app.data.ingest.bhavcopy import EodRow

logger = logging.getLogger(__name__)

# Per-symbol wall-clock cap. yfinance has no hard timeout, so a single slow
# symbol can freeze the whole seed. We interrupt it with SIGALRM and move on.
_SYMBOL_TIMEOUT_S = 40


class _SeedTimeout(Exception):
    pass


def _on_alarm(signum, frame):  # pragma: no cover — signal path
    raise _SeedTimeout()


def _fetch_with_timeout(fetch_history, ticker: str, seconds: int):
    """Run fetch_history(ticker) but abort after `seconds` via SIGALRM (main
    thread, Unix). Falls back to a plain call where SIGALRM isn't available."""
    if not hasattr(signal, "SIGALRM"):
        return fetch_history(ticker)
    old = signal.signal(signal.SIGALRM, _on_alarm)
    signal.alarm(seconds)
    try:
        return fetch_history(ticker)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def _log_skip(conn, symbol: str) -> None:
    """Record a symbol we gave up on (timeout) so resumed runs skip it instead
    of hanging on it again."""
    conn.execute(
        "INSERT OR REPLACE INTO ingest_log (job, target_date, status, rows, error, ran_at) "
        "VALUES ('yf_seed', ?, 'SKIPPED', 0, 'timeout', ?)",
        (symbol, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()

# yfinance logs its own 404/"possibly delisted" noise at ERROR before raising —
# we already handle those per-symbol, so keep them out of the seed log.
logging.getLogger("yfinance").setLevel(logging.CRITICAL)

# Only seed symbols yfinance could plausibly have: regular equities that traded
# within this window. Skips long-dead shells and rights/when-issued markers.
_ACTIVE_WINDOW_DAYS = 730


def _unadjust_factors(df) -> "dict":
    """Per-row multiplier to convert Yahoo's split-adjusted OHLC back to TRUE
    raw traded prices.

    CRITICAL correctness detail: even with auto_adjust=False, Yahoo's Close is
    ALREADY back-adjusted for splits (only dividends are excluded). Our
    eod_prices table holds raw bhavcopy prices and adjust.py divides by split
    factors — so storing Yahoo rows as-is would get split-adjusted TWICE (a
    2:1 split would show pre-split history at a quarter of reality). We invert
    Yahoo's adjustment here: multiply each row before an ex-date by the product
    of all later split factors, so seeded rows are raw and one engine adjusts
    everything consistently.
    """
    factors = []  # (timestamp, factor) ascending
    if "Stock Splits" in df.columns:
        for ts, ratio in df["Stock Splits"].items():
            f = _num(ratio)
            if f and f > 0 and f != 1.0:
                factors.append((ts, f))
    cum = {}
    for ts in df.index:
        m = 1.0
        for ex_ts, f in factors:
            if ts < ex_ts:
                m *= f
        cum[ts] = m
    return cum


def rows_from_history(df, symbol: str, isin: str) -> list[EodRow]:
    """Convert a yfinance .history(auto_adjust=False) DataFrame into raw-price
    EodRows (series 'EQ'; delivery/turnover/prev_close left NULL — yfinance
    doesn't provide them). Yahoo's split adjustment is inverted so stored
    prices are true raw, matching bhavcopy convention."""
    cum = _unadjust_factors(df)
    rows: list[EodRow] = []
    for ts, r in df.iterrows():
        trade_date = ts.date().isoformat() if hasattr(ts, "date") else str(ts)[:10]
        m = cum.get(ts, 1.0)
        vol = _num(r.get("Volume"))
        rows.append(EodRow(
            isin=isin, trade_date=trade_date, symbol=symbol, series="EQ",
            open=_scale(_num(r.get("Open")), m), high=_scale(_num(r.get("High")), m),
            low=_scale(_num(r.get("Low")), m), close=_scale(_num(r.get("Close")), m),
            prev_close=None,
            volume=int(vol / m) if vol is not None and m else _int(vol),
            turnover=None, delivery_qty=None, delivery_pct=None,
        ))
    return rows


def _scale(v, m):
    return v * m if v is not None else None


def splits_from_history(df, isin: str) -> list[tuple]:
    """Extract (isin, ex_date, 'SPLIT', ratio, 1, raw_text) from yfinance's
    'Stock Splits' column. A value of 2.0 = 2-for-1 (factor 2); yfinance already
    represents bonuses this way, matching adjust.action_factor's SPLIT = num/den."""
    out = []
    if "Stock Splits" not in df.columns:
        return out
    for ts, ratio in df["Stock Splits"].items():
        try:
            f = float(ratio)
        except (TypeError, ValueError):
            continue
        if f and f > 0 and f != 1.0:
            ex_date = ts.date().isoformat() if hasattr(ts, "date") else str(ts)[:10]
            out.append((isin, ex_date, "SPLIT", f, 1.0, f"yfinance split {f}"))
    return out


def _num(v):
    try:
        f = float(v)
        return f if f == f else None  # drop NaN
    except (TypeError, ValueError):
        return None


def _int(v):
    f = _num(v)
    return int(f) if f is not None else None


def _known_symbols(conn, active_window_days: int = _ACTIVE_WINDOW_DAYS,
                   skip_seeded: bool = False) -> list[tuple[str, str]]:
    """(symbol, isin) pairs worth seeding: regular EQ-series equities that
    traded within the active window, with clean alphanumeric symbols (skips
    rights/when-issued markers like FOO-RE that yfinance never lists).

    skip_seeded=True drops symbols that already have YFINANCE rows — this makes
    the seed RESUMABLE: if it stalls or is killed, re-running continues from
    where it stopped instead of re-fetching everything. (Left False by default
    so callers computing the total universe / progress denominator see the full
    list.)"""
    cutoff = (date.today() - timedelta(days=active_window_days)).isoformat()
    rows = conn.execute(
        "SELECT symbol, isin, MAX(trade_date) AS mx FROM eod_prices "
        "WHERE series='EQ' GROUP BY symbol HAVING mx >= ?",
        (cutoff,),
    )
    targets = [(s, i) for s, i, _mx in rows if s and s.isalnum()]
    if skip_seeded:
        seeded = {r[0] for r in conn.execute(
            "SELECT DISTINCT symbol FROM eod_prices WHERE source='YFINANCE'")}
        skipped = {r[0] for r in conn.execute(
            "SELECT DISTINCT target_date FROM ingest_log WHERE job='yf_seed' AND status='SKIPPED'")}
        exclude = seeded | skipped
        targets = [(s, i) for s, i in targets if s not in exclude]
    return targets


def seed_symbol(symbol: str, isin: str, conn, *, fetch_history=None) -> tuple[int, int]:
    """Seed one symbol's deep history. Returns (rows_filled, splits_found).
    Uses INSERT OR IGNORE so official rows are never overwritten."""
    use_timeout = fetch_history is None
    if fetch_history is None:
        from app.data import fetch
        fetch_history = lambda t: fetch.price_history(t, "max", use_session=True, auto_adjust=False)  # noqa: E731
    try:
        if use_timeout:
            df = _fetch_with_timeout(fetch_history, f"{symbol}.NS", _SYMBOL_TIMEOUT_S)
        else:
            df = fetch_history(f"{symbol}.NS")
    except _SeedTimeout:
        logger.warning("yf seed TIMEOUT for %s (>%ss) — skipping (won't retry)", symbol, _SYMBOL_TIMEOUT_S)
        _log_skip(conn, symbol)
        return (0, 0)
    except Exception as exc:  # noqa: BLE001 — best-effort per symbol
        logger.warning("yf seed fetch failed for %s: %s", symbol, exc)
        return (0, 0)
    if df is None or df.empty:
        return (0, 0)

    rows = rows_from_history(df, symbol, isin)
    now = datetime.now(timezone.utc).isoformat()
    conn.executemany(
        "INSERT OR IGNORE INTO eod_prices "
        "(isin, trade_date, symbol, series, open, high, low, close, prev_close, "
        " volume, turnover, delivery_qty, delivery_pct, source, ingested_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [(r.isin, r.trade_date, r.symbol, r.series, r.open, r.high, r.low, r.close,
          r.prev_close, r.volume, r.turnover, r.delivery_qty, r.delivery_pct, "YFINANCE", now)
         for r in rows],
    )
    splits = splits_from_history(df, isin)
    if splits:
        conn.executemany(
            "INSERT OR IGNORE INTO corporate_actions "
            "(isin, ex_date, action_type, ratio_num, ratio_den, amount, raw_text, source) "
            "VALUES (?,?,?,?,?,?,?,?)",
            [(i, ex, at, n, d, None, raw, "YFINANCE") for (i, ex, at, n, d, raw) in splits],
        )
    conn.commit()
    return (len(rows), len(splits))


def seed_all(conn=None, *, symbols=None, fetch_history=None, throttle: float = 1.0, sleep=time.sleep) -> dict:
    """Seed deep history for every known symbol (or a given list of (symbol,isin))."""
    own = conn is None
    if own:
        conn = store.connect()
    try:
        # Resumable: skip symbols already seeded so a re-run continues, not restarts.
        targets = symbols if symbols is not None else _known_symbols(conn, skip_seeded=True)
        n_targets = len(targets)
        logger.info("yf seed starting: %d symbols left to seed (resumable)", n_targets)
        total = {"symbols": 0, "rows": 0, "splits": 0}
        for symbol, isin in targets:
            r, s = seed_symbol(symbol, isin, conn, fetch_history=fetch_history)
            total["symbols"] += 1
            total["rows"] += r
            total["splits"] += s
            # Heartbeat every 50 symbols so the log shows progress, not silence.
            if total["symbols"] % 50 == 0:
                logger.info("yf seed progress: %d/%d symbols, %d rows filled",
                            total["symbols"], n_targets, total["rows"])
            if throttle:
                sleep(throttle)
        logger.info("yf seed complete: %s", total)
        return total
    finally:
        if own:
            conn.close()


def main(argv: list[str] | None = None) -> int:  # pragma: no cover
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser(description="Seed deep price history from yfinance (INSERT OR IGNORE)")
    ap.add_argument("--symbol", help="seed a single NSE symbol (e.g. INFY)")
    args = ap.parse_args(argv)
    conn = store.connect()
    try:
        if args.symbol:
            isin = store.resolve_isin(args.symbol, conn)
            if not isin:
                logger.error("no ISIN known for %s (ingest official data first)", args.symbol)
                return 1
            r, s = seed_symbol(args.symbol, isin, conn)
            logger.info("seeded %s: %d rows, %d splits", args.symbol, r, s)
        else:
            seed_all(conn)
        return 0
    finally:
        conn.close()


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
