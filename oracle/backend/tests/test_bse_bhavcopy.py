"""BSE bhavcopy twin tests (offline). Verifies source tagging, that dual-listed
ISINs keep the NSE row (INSERT OR IGNORE), and the >2% cross-check flag."""

import sqlite3
from datetime import date

from app.data import store
from app.data.ingest import bse_bhavcopy as bse
from app.data.ingest.bhavcopy import parse_udiff


def _conn():
    c = sqlite3.connect(":memory:")
    store.ensure_schema(c)
    return c


def _bse_csv(isin, close, n_pad=1200):
    """A BSE UDiFF CSV with one meaningful row + padding to clear MIN_ROWS."""
    header = "TradDt,ISIN,TckrSymb,SctySrs,OpnPric,HghPric,LwPric,ClsPric,PrvsClsgPric,TtlTradgVol,TtlTrfVal"
    lines = [header, f"2026-07-03,{isin},TEST,EQ,{close},{close},{close},{close},{close},100,1000"]
    for i in range(n_pad):
        lines.append(f"2026-07-03,INEPAD{i:05d},PAD{i},EQ,10,10,10,10,10,10,100")
    return "\n".join(lines) + "\n"


def test_ingest_bse_tags_source_bse():
    conn = _conn()
    status = bse.ingest_bse(date(2026, 7, 3), conn=conn,
                            fetch=lambda t, session=None: _bse_csv("INE_BSEONLY", 500.0))
    assert status == "SUCCESS"
    src = conn.execute("SELECT source FROM eod_prices WHERE isin='INE_BSEONLY'").fetchone()[0]
    assert src == "BSE"


def test_dual_listed_keeps_nse_row():
    conn = _conn()
    # NSE already has this ISIN for the date at 500
    conn.execute("INSERT INTO eod_prices VALUES "
                 "('INE_DUAL','2026-07-03','TEST','EQ',500,500,500,500,500,1,0,NULL,NULL,'NSE','now')")
    conn.commit()
    bse.ingest_bse(date(2026, 7, 3), conn=conn,
                   fetch=lambda t, session=None: _bse_csv("INE_DUAL", 501.0))  # within 2%
    row = conn.execute("SELECT close, source FROM eod_prices WHERE isin='INE_DUAL'").fetchone()
    assert row == (500.0, "NSE")  # NSE preserved, BSE ignored


def test_cross_check_flags_large_divergence():
    conn = _conn()
    conn.execute("INSERT INTO eod_prices VALUES "
                 "('INE_DUAL','2026-07-03','TEST','EQ',500,500,500,500,500,1,0,NULL,NULL,'NSE','now')")
    conn.commit()
    rows = parse_udiff(_bse_csv("INE_DUAL", 600.0), date(2026, 7, 3))  # +20% vs NSE
    flagged = bse.cross_check(rows, conn)
    assert "INE_DUAL" in flagged


def test_cross_check_ignores_small_divergence():
    conn = _conn()
    conn.execute("INSERT INTO eod_prices VALUES "
                 "('INE_DUAL','2026-07-03','TEST','EQ',500,500,500,500,500,1,0,NULL,NULL,'NSE','now')")
    conn.commit()
    rows = parse_udiff(_bse_csv("INE_DUAL", 505.0), date(2026, 7, 3))  # +1%
    assert bse.cross_check(rows, conn) == []


def test_empty_on_no_file():
    conn = _conn()
    status = bse.ingest_bse(date(2026, 7, 3), conn=conn, fetch=lambda t, session=None: None)
    assert status == "EMPTY"
