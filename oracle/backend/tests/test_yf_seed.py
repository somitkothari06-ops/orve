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


def test_seed_harvests_splits_and_unadjusts_prices():
    conn = _conn()
    # Yahoo's Close is ALREADY split-adjusted: pre-split rows show 50, not the
    # true traded 100. The seed must store the un-adjusted raw (100).
    df = _yf_history(["2015-01-01", "2015-06-01"], [50.0, 50.0], splits=[0.0, 2.0])
    n, s = yf_seed.seed_symbol("INFY", "INE009A01021", conn, fetch_history=lambda t: df)
    assert s == 1
    row = conn.execute("SELECT action_type, ratio_num, ratio_den, source FROM corporate_actions").fetchone()
    assert row == ("SPLIT", 2.0, 1.0, "YFINANCE")
    pre = conn.execute("SELECT close FROM eod_prices WHERE trade_date='2015-01-01'").fetchone()[0]
    post = conn.execute("SELECT close FROM eod_prices WHERE trade_date='2015-06-01'").fetchone()[0]
    assert pre == 100.0  # un-adjusted back to true raw
    assert post == 50.0  # on/after ex-date untouched


def test_seeded_split_makes_series_continuous():
    conn = _conn()
    # Yahoo-style input: continuous split-adjusted series (500 throughout) with
    # a 2:1 split marker. Stored raw must be 1000 pre-split / 500 post, and the
    # re-adjusted series must be continuous again.
    df = _yf_history(
        ["2015-01-01", "2015-01-02", "2015-06-01", "2015-06-02"],
        [500.0, 500.0, 500.0, 500.0], splits=[0.0, 0.0, 2.0, 0.0])
    yf_seed.seed_symbol("INFY", "INE009A01021", conn, fetch_history=lambda t: df)
    raw_pre = conn.execute("SELECT close FROM eod_prices WHERE trade_date='2015-01-01'").fetchone()[0]
    assert raw_pre == 1000.0
    adj = adjusted_history(conn, "INE009A01021")
    assert adj["Close"].pct_change().abs().max() < 0.30  # no fake crash at the split
    assert abs(float(adj["Close"].iloc[0]) - 500.0) < 0.01  # lines up with post-split level


def test_seed_blends_raw_with_official_bhavcopy_across_split():
    """The exact real-world failure this guards: official bhavcopy rows are raw,
    Yahoo rows are split-adjusted. After un-adjusting, both eras must form ONE
    consistent raw series that the adjustment engine makes continuous."""
    conn = _conn()
    # Official (raw) rows around a 2020 split: 1000 before, 500 after.
    conn.execute("INSERT INTO eod_prices VALUES "
                 "('INE009A01021','2019-06-01','INFY','EQ',1000,1000,1000,1000,1000,1000,0,NULL,NULL,'NSE','now')")
    conn.execute("INSERT INTO eod_prices VALUES "
                 "('INE009A01021','2020-06-02','INFY','EQ',500,500,500,500,500,2000,0,NULL,NULL,'NSE','now')")
    conn.commit()
    # Yahoo seed covering 2015 (already ÷2 by Yahoo) with the split marker in 2020.
    df = _yf_history(["2015-01-01", "2020-06-01"], [500.0, 500.0], splits=[0.0, 2.0])
    yf_seed.seed_symbol("INFY", "INE009A01021", conn, fetch_history=lambda t: df)
    adj = adjusted_history(conn, "INE009A01021")
    # Whole history should sit flat at 500 — no boundary jump, no double adjustment.
    assert adj["Close"].pct_change().abs().max() < 0.30
    assert abs(float(adj["Close"].iloc[0]) - 500.0) < 0.01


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


def test_seed_is_resumable_skips_already_seeded():
    conn = _conn()
    # Two active NSE symbols; one already has YFINANCE rows (seeded last run).
    conn.execute("INSERT INTO eod_prices VALUES ('INE_A','2026-07-01','AAA','EQ',1,1,1,1,1,1,0,NULL,NULL,'NSE','now')")
    conn.execute("INSERT INTO eod_prices VALUES ('INE_B','2026-07-01','BBB','EQ',1,1,1,1,1,1,0,NULL,NULL,'NSE','now')")
    conn.execute("INSERT INTO eod_prices VALUES ('INE_A','2015-01-01','AAA','EQ',1,1,1,1,1,1,0,NULL,NULL,'YFINANCE','now')")
    conn.commit()
    full = {s for s, _ in yf_seed._known_symbols(conn)}
    remaining = {s for s, _ in yf_seed._known_symbols(conn, skip_seeded=True)}
    assert full == {"AAA", "BBB"}
    assert remaining == {"BBB"}  # AAA already seeded -> skipped on resume


def test_timeout_skips_symbol_and_logs_it(monkeypatch):
    import app.data.ingest.yf_seed as ys
    conn = _conn()
    conn.execute("INSERT INTO eod_prices VALUES ('INE_H','2026-07-01','HANG','EQ',1,1,1,1,1,1,0,NULL,NULL,'NSE','now')")
    conn.commit()
    # Force the timeout path deterministically.
    monkeypatch.setattr(ys, "_fetch_with_timeout",
                        lambda fn, t, s: (_ for _ in ()).throw(ys._SeedTimeout()))
    r, s = ys.seed_symbol("HANG", "INE_H", conn, fetch_history=None)
    assert (r, s) == (0, 0)
    # logged as skipped, and excluded from the resumable target list
    row = conn.execute("SELECT status FROM ingest_log WHERE job='yf_seed' AND target_date='HANG'").fetchone()
    assert row[0] == "SKIPPED"
    assert "HANG" not in {sym for sym, _ in ys._known_symbols(conn, skip_seeded=True)}
