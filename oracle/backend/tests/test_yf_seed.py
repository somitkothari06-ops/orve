"""yfinance deep-history seed tests (offline). Verifies raw rows are stored,
official rows are never overwritten (INSERT OR IGNORE), splits are harvested,
and the seed blends correctly with the adjustment layer."""

import sqlite3
from datetime import date

import pandas as pd

from app.data import store
from app.data.ingest import yf_seed
from app.data.adjust import adjusted_history


def _conn():
    c = sqlite3.connect(":memory:")
    store.ensure_schema(c)
    return c


def _yf_history(dates, close, splits=None):
    """Build a yfinance-shaped raw history DataFrame."""
    idx = pd.DatetimeIndex([pd.Timestamp(d) for d in dates])
    n = len(dates)
    return pd.DataFrame({
        "Open": close, "High": close, "Low": close, "Close": close,
        "Volume": [1000] * n,
        "Dividends": [0.0] * n,
        "Stock Splits": splits if splits is not None else [0.0] * n,
    }, index=idx)


def test_seed_inserts_raw_rows_tagged_yfinance():
    conn = _conn()
    df = _yf_history(["2015-01-01", "2015-01-02"], [100.0, 101.0])
    n, s = yf_seed.seed_symbol("INFY", "INE009A01021", conn, fetch_history=lambda t: df)
    assert n == 2
    src = conn.execute("SELECT DISTINCT source FROM eod_prices").fetchone()[0]
    assert src == "YFINANCE"


def test_seed_never_overwrites_official_rows():
    conn = _conn()
    # official bhavcopy row exists for 2020-01-01 at 500
    conn.execute("INSERT INTO eod_prices VALUES "
                 "('INE009A01021','2020-01-01','INFY','EQ',500,500,500,500,500,1,0,NULL,NULL,'NSE','now')")
    conn.commit()
    # yfinance tries to seed the same date at a different price + an older date
    df = _yf_history(["2015-01-01", "2020-01-01"], [100.0, 999.0])
    yf_seed.seed_symbol("INFY", "INE009A01021", conn, fetch_history=lambda t: df)
    # official 2020 row untouched; 2015 filled from yfinance
    assert conn.execute("SELECT close, source FROM eod_prices WHERE trade_date='2020-01-01'").fetchone() == (500.0, "NSE")
    assert conn.execute("SELECT close, source FROM eod_prices WHERE trade_date='2015-01-01'").fetchone() == (100.0, "YFINANCE")


def test_seed_harvests_splits():
    conn = _conn()
    df = _yf_history(["2015-01-01", "2015-06-01"], [100.0, 50.0], splits=[0.0, 2.0])
    n, s = yf_seed.seed_symbol("INFY", "INE009A01021", conn, fetch_history=lambda t: df)
    assert s == 1
    row = conn.execute("SELECT action_type, ratio_num, ratio_den, source FROM corporate_actions").fetchone()
    assert row == ("SPLIT", 2.0, 1.0, "YFINANCE")


def test_seeded_split_makes_series_continuous():
    conn = _conn()
    # raw: 1000 before the 2:1 split, 500 after — a fake -50% without adjustment
    df = _yf_history(
        ["2015-01-01", "2015-01-02", "2015-06-01", "2015-06-02"],
        [1000.0, 1000.0, 500.0, 500.0], splits=[0.0, 0.0, 2.0, 0.0])
    yf_seed.seed_symbol("INFY", "INE009A01021", conn, fetch_history=lambda t: df)
    adj = adjusted_history(conn, "INE009A01021")
    assert adj["Close"].pct_change().abs().max() < 0.30  # no fake crash at the split


def test_seed_all_iterates_known_symbols():
    conn = _conn()
    # Recent trade dates so they fall inside the active window; plus a junk
    # rights symbol that must be filtered out.
    conn.execute("INSERT INTO eod_prices VALUES "
                 "('INE1','2026-07-01','AAA','EQ',1,1,1,1,1,1,0,NULL,NULL,'NSE','now')")
    conn.execute("INSERT INTO eod_prices VALUES "
                 "('INE2','2026-07-01','BBB','EQ',1,1,1,1,1,1,0,NULL,NULL,'NSE','now')")
    conn.execute("INSERT INTO eod_prices VALUES "
                 "('INE3','2026-07-01','CCC-RE','EQ',1,1,1,1,1,1,0,NULL,NULL,'NSE','now')")
    conn.commit()
    df = _yf_history(["2015-01-01"], [10.0])
    total = yf_seed.seed_all(conn, fetch_history=lambda t: df, sleep=lambda s: None)
    assert total["symbols"] == 2 and total["rows"] == 2
