"""DB-first price serving (Spec 3 Phase 2.6), behind the ORVE_PRICES_FROM_DB
flag. Verifies ticker->ISIN resolution, that the flag serves adjusted DB data,
that a miss falls back to yfinance, and that the flag OFF keeps yfinance."""

import sqlite3
from datetime import date, timedelta

from app.data import store


def _conn():
    c = sqlite3.connect(":memory:")
    store.ensure_schema(c)
    return c


def _seed(conn, isin, symbol, level, days=5):
    base = date(2026, 6, 1)
    rows = [(isin, (base + timedelta(days=i)).isoformat(), symbol, "EQ",
             level, level, level, level, level, 1000, 0, None, None, "NSE", "now")
            for i in range(days)]
    conn.executemany("INSERT OR REPLACE INTO eod_prices VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()


def test_resolve_isin_from_eod_prices():
    conn = _conn()
    _seed(conn, "INE009A01021", "INFY", 1500.0)
    assert store.resolve_isin("INFY.NS", conn) == "INE009A01021"
    assert store.resolve_isin("INFY", conn) == "INE009A01021"
    assert store.resolve_isin("UNKNOWN.NS", conn) is None


def test_resolve_isin_prefers_symbol_map():
    conn = _conn()
    _seed(conn, "INE_OLD", "ACME", 100.0)
    conn.execute("INSERT INTO symbol_map (symbol, isin, valid_from, valid_to) VALUES ('ACME','INE_NEW','2020-01-01',NULL)")
    conn.commit()
    assert store.resolve_isin("ACME.NS", conn) == "INE_NEW"


def test_flag_on_serves_from_db(monkeypatch):
    conn = _conn()
    _seed(conn, "INE009A01021", "INFY", 1500.0)
    monkeypatch.setenv("ORVE_PRICES_FROM_DB", "1")
    monkeypatch.setattr(store, "connect", lambda: conn)
    # yfinance must NOT be called when the DB can serve
    monkeypatch.setattr(store.fetch, "price_history",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("yfinance called")))
    df = store.get_price_history("INFY.NS", "1y")
    assert not df.empty and float(df["Close"].iloc[-1]) == 1500.0


def test_flag_on_but_unknown_ticker_falls_back(monkeypatch):
    conn = _conn()  # empty DB
    monkeypatch.setenv("ORVE_PRICES_FROM_DB", "1")
    monkeypatch.setattr(store, "connect", lambda: conn)
    called = {}
    def fake_yf(ticker, period, **k):
        called["hit"] = ticker
        import pandas as pd
        return pd.DataFrame({"Close": [1.0]})
    monkeypatch.setattr(store.fetch, "price_history", fake_yf)
    df = store.get_price_history("NOSUCH.NS", "1y")
    assert called["hit"] == "NOSUCH.NS" and not df.empty


def test_flag_off_uses_yfinance(monkeypatch):
    monkeypatch.delenv("ORVE_PRICES_FROM_DB", raising=False)
    called = {}
    def fake_yf(ticker, period, **k):
        called["hit"] = ticker
        import pandas as pd
        return pd.DataFrame({"Close": [42.0]})
    monkeypatch.setattr(store.fetch, "price_history", fake_yf)
    df = store.get_price_history("INFY.NS", "1y")
    assert called["hit"] == "INFY.NS" and float(df["Close"].iloc[-1]) == 42.0
