"""NSE bhavcopy ingester tests (Spec 3 Phase 2.1). Fully offline — network
downloads are mocked; parsers run against synthetic UDiFF and legacy fixtures.

These cover the edge cases the spec calls out: dual-format parsing, delivery
NULL-vs-0, series filtering, idempotent upsert, holiday/weekend EMPTY, trading-
day FAILED-after-retries, muhurat (file exists on a holiday), sub-threshold
row counts, and HTML-error-page-as-zip.
"""

import io
import sqlite3
import zipfile
from datetime import date

from app.data import store
from app.data.ingest import bhavcopy as bc


# ── fixtures ──────────────────────────────────────────────────────────────────

def _udiff_csv(n_rows: int = 3, with_delivery: bool = True) -> str:
    header = ("TradDt,BizDt,Sgmt,ISIN,TckrSymb,SctySrs,OpnPric,HghPric,LwPric,"
              "ClsPric,LastPric,PrvsClsgPric,TtlTradgVol,TtlTrfVal,DelvQty,DelvPer")
    lines = [header]
    for i in range(n_rows):
        deliv = "50000,45.5" if with_delivery else ","
        lines.append(
            f"2026-07-03,2026-07-03,CM,INE00{i:04d}01,SYM{i},EQ,"
            f"100.0,110.0,99.0,105.0,105.0,98.0,200000,21000000,{deliv}"
        )
    # a derivative / non-EQ row that must be filtered out
    lines.append("2026-07-03,2026-07-03,CM,INE9999901,FUTX,FUT,1,1,1,1,1,1,1,1,,")
    return "\n".join(lines) + "\n"


def _legacy_csv(n_rows: int = 3) -> str:
    header = "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,LAST,PREVCLOSE,TOTTRDQTY,TOTTRDVAL,TIMESTAMP,TOTALTRADES,ISIN"
    lines = [header]
    for i in range(n_rows):
        lines.append(f"SYM{i},EQ,100,110,99,105,105,98,200000,21000000,03-JUL-2019,1500,INE00{i:04d}01")
    lines.append("SYMX,BE,10,10,10,10,10,10,100,1000,03-JUL-2019,5,INE9999901")  # BE kept
    lines.append("NIFTYFUT,FUTIDX,1,1,1,1,1,1,1,1,03-JUL-2019,1,INEZZZZ01")       # dropped
    return "\n".join(lines) + "\n"


def _mem_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    store.ensure_schema(conn)
    return conn


def _zip_bytes(csv_text: str, name: str = "bhav.csv") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(name, csv_text)
    return buf.getvalue()


# ── parser tests ──────────────────────────────────────────────────────────────

def test_parse_udiff_maps_columns_and_filters_series():
    rows = bc.parse_udiff(_udiff_csv(3), date(2026, 7, 3))
    assert len(rows) == 3  # FUT row filtered out
    r = rows[0]
    assert r.symbol == "SYM0" and r.series == "EQ"
    assert r.isin == "INE00000001"
    assert r.trade_date == "2026-07-03"
    assert r.close == 105.0 and r.prev_close == 98.0
    assert r.volume == 200000 and r.turnover == 21000000.0
    assert r.delivery_qty == 50000 and r.delivery_pct == 45.5


def test_parse_udiff_missing_delivery_is_null_not_zero():
    rows = bc.parse_udiff(_udiff_csv(2, with_delivery=False), date(2026, 7, 3))
    assert all(r.delivery_qty is None and r.delivery_pct is None for r in rows)


def test_parse_legacy_maps_columns_and_keeps_eq_and_be():
    rows = bc.parse_legacy(_legacy_csv(3), date(2019, 7, 3))
    assert len(rows) == 4  # 3 EQ + 1 BE, FUTIDX dropped
    eq = [r for r in rows if r.symbol == "SYM0"][0]
    assert eq.close == 105.0 and eq.prev_close == 98.0
    assert eq.isin == "INE00000001"
    assert eq.delivery_qty is None and eq.delivery_pct is None  # legacy has no delivery


def test_isin_falls_back_to_symbol_when_absent():
    csv_text = ("TradDt,ISIN,TckrSymb,SctySrs,ClsPric\n"
                "2026-07-03,,ABC,EQ,100\n")
    rows = bc.parse_udiff(csv_text, date(2026, 7, 3))
    assert rows[0].isin == "ABC"


# ── persistence / idempotency ─────────────────────────────────────────────────

def test_upsert_is_idempotent():
    conn = _mem_conn()
    rows = bc.parse_udiff(_udiff_csv(5), date(2026, 7, 3))
    bc.upsert_rows(rows, "NSE", conn)
    bc.upsert_rows(rows, "NSE", conn)  # second run must not duplicate
    n = conn.execute("SELECT COUNT(*) FROM eod_prices").fetchone()[0]
    assert n == 5


def test_upsert_replaces_on_rerun():
    conn = _mem_conn()
    rows = bc.parse_udiff(_udiff_csv(1), date(2026, 7, 3))
    bc.upsert_rows(rows, "NSE", conn)
    rows[0].close = 999.0
    bc.upsert_rows(rows, "NSE", conn)
    close = conn.execute("SELECT close FROM eod_prices").fetchone()[0]
    assert close == 999.0


# ── orchestration: SUCCESS / EMPTY / FAILED / muhurat ─────────────────────────

def test_ingest_success_writes_rows_and_log(monkeypatch):
    conn = _mem_conn()
    monkeypatch.setattr(bc, "download_bhavcopy", lambda t, session=None: (_udiff_csv(1200), "udiff"))
    status = bc.ingest_nse(date(2026, 7, 3), conn=conn, fetch_delivery=lambda t, session=None: {})
    assert status == "SUCCESS"
    assert conn.execute("SELECT COUNT(*) FROM eod_prices").fetchone()[0] == 1200
    log = conn.execute("SELECT status, rows FROM ingest_log").fetchone()
    assert log == ("SUCCESS", 1200)


def test_ingest_empty_on_holiday(monkeypatch):
    conn = _mem_conn()
    monkeypatch.setattr(bc, "download_bhavcopy", lambda t, session=None: (None, "udiff"))
    # 2026-08-15 Independence Day (a Saturday too) — definitely a holiday
    status = bc.ingest_nse(date(2026, 8, 15), conn=conn)
    assert status == "EMPTY"
    assert conn.execute("SELECT status FROM ingest_log").fetchone()[0] == "EMPTY"


def test_ingest_failed_on_trading_day_after_retries(monkeypatch):
    conn = _mem_conn()
    monkeypatch.setattr(bc, "download_bhavcopy", lambda t, session=None: (None, "udiff"))
    slept = []
    # 2026-07-03 is a Friday, not a known holiday → should retry then FAIL
    status = bc.ingest_nse(date(2026, 7, 3), conn=conn, retries=3,
                           backoff=(0, 0, 0), sleep=slept.append)
    assert status == "FAILED"
    assert len(slept) == 2  # retried twice before the 3rd (final) attempt
    assert conn.execute("SELECT status FROM ingest_log").fetchone()[0] == "FAILED"


def test_muhurat_file_on_holiday_is_ingested(monkeypatch):
    """Diwali is a holiday, but a muhurat session produces a real file — trust it."""
    conn = _mem_conn()
    monkeypatch.setattr(bc, "download_bhavcopy", lambda t, session=None: (_udiff_csv(1100), "udiff"))
    status = bc.ingest_nse(date(2026, 11, 9), conn=conn, fetch_delivery=lambda t, session=None: {})  # Diwali 2026 (holiday)
    assert status == "SUCCESS"
    assert conn.execute("SELECT COUNT(*) FROM eod_prices").fetchone()[0] == 1100


def test_subthreshold_rowcount_on_trading_day_fails(monkeypatch):
    conn = _mem_conn()
    monkeypatch.setattr(bc, "download_bhavcopy", lambda t, session=None: (_udiff_csv(10), "udiff"))
    status = bc.ingest_nse(date(2026, 7, 3), conn=conn, retries=1, backoff=(0,), sleep=lambda s: None)
    assert status == "FAILED"  # 10 rows < MIN_ROWS → invalid


# ── download validation ───────────────────────────────────────────────────────

def test_extract_csv_rejects_html_error_page():
    html = b"<html><body>Access Denied</body></html>"
    assert bc._extract_csv(html) is None  # not a zip


def test_extract_csv_reads_csv_from_zip():
    z = _zip_bytes("a,b\n1,2\n")
    assert bc._extract_csv(z) == "a,b\n1,2\n"


def test_url_format_picks_udiff_after_cutover_and_legacy_before():
    assert "BhavCopy_NSE_CM" in bc._udiff_url(date(2026, 7, 3))
    legacy = bc._legacy_url(date(2019, 7, 3))
    assert "cm03JUL2019bhav.csv.zip" in legacy


# ── backfill (Task 2.3) ───────────────────────────────────────────────────────

def test_backfill_skips_already_done_days():
    conn = _mem_conn()
    # Pre-mark 2026-07-01 SUCCESS and 2026-07-02 EMPTY in ingest_log.
    bc.log_ingest(conn, "nse_bhavcopy", date(2026, 7, 1), "SUCCESS", 1200, None)
    bc.log_ingest(conn, "nse_bhavcopy", date(2026, 7, 2), "EMPTY", 0, None)
    calls = []
    def fake_ingest(d, series=None, conn=None, session=None, **kwargs):
        calls.append(d)
        return "SUCCESS"
    summary = bc.backfill(date(2026, 7, 1), date(2026, 7, 3), conn=conn,
                          ingest=fake_ingest, sleep=lambda s: None)
    # Only 07-03 should actually be ingested; 07-01/07-02 skipped.
    assert calls == [date(2026, 7, 3)]
    assert summary["SKIPPED"] == 2 and summary["SUCCESS"] == 1


def test_backfill_throttles_only_after_network_days():
    conn = _mem_conn()
    slept = []
    def fake_ingest(d, series=None, conn=None, session=None, **kwargs):
        # weekends return EMPTY (no network); weekdays SUCCESS (network)
        return "EMPTY" if d.weekday() >= 5 else "SUCCESS"
    # 2026-07-03 Fri (SUCCESS), 07-04 Sat (EMPTY), 07-05 Sun (EMPTY), 07-06 Mon (SUCCESS)
    bc.backfill(date(2026, 7, 3), date(2026, 7, 6), conn=conn,
                ingest=fake_ingest, throttle=2.0, sleep=slept.append)
    # throttle only after the two SUCCESS days, and not after the final day.
    # 07-03, 07-04, 07-05 each throttle; 07-06 is last (no throttle).
    assert slept == [2.0, 2.0, 2.0]


def test_backfill_counts_failures():
    conn = _mem_conn()
    def fake_ingest(d, series=None, conn=None, session=None, **kwargs):
        return "FAILED"
    summary = bc.backfill(date(2026, 7, 6), date(2026, 7, 6), conn=conn,
                          ingest=fake_ingest, sleep=lambda s: None)
    assert summary["FAILED"] == 1


# ── delivery merge (sec_bhavdata_full) ────────────────────────────────────────

def _delivery_csv():
    # NSE's real header has leading spaces on most columns; replicate that.
    header = ("SYMBOL, SERIES, DATE1, PREV_CLOSE, DELIV_QTY, DELIV_PER")
    return "\n".join([
        header,
        "SYM0, EQ, 03-JUL-2026, 98, 120000, 60.5",
        "SYM1, EQ, 03-JUL-2026, 98, -, -",          # dash -> NULL, not 0
    ]) + "\n"


def test_parse_delivery_handles_leading_spaces_and_dashes():
    d = bc.parse_delivery(_delivery_csv())
    assert d[("SYM0", "EQ")] == (120000, 60.5)
    assert d[("SYM1", "EQ")] == (None, None)  # '-' delivery stays NULL


def test_merge_delivery_fills_rows():
    rows = bc.parse_udiff(_udiff_csv(2, with_delivery=False), date(2026, 7, 3))
    d = bc.parse_delivery(_delivery_csv())
    n = bc.merge_delivery(rows, d)
    assert n == 2
    r0 = [r for r in rows if r.symbol == "SYM0"][0]
    assert r0.delivery_qty == 120000 and r0.delivery_pct == 60.5


def test_ingest_merges_delivery_end_to_end(monkeypatch):
    conn = _mem_conn()
    monkeypatch.setattr(bc, "download_bhavcopy", lambda t, session=None: (_udiff_csv(1200, with_delivery=False), "udiff"))
    delivery = {("SYM0", "EQ"): (99999, 77.7)}
    bc.ingest_nse(date(2026, 7, 3), conn=conn, fetch_delivery=lambda t, session=None: delivery)
    pct = conn.execute("SELECT delivery_pct FROM eod_prices WHERE symbol='SYM0'").fetchone()[0]
    assert pct == 77.7
    # a symbol not in the delivery map stays NULL
    other = conn.execute("SELECT delivery_pct FROM eod_prices WHERE symbol='SYM1'").fetchone()[0]
    assert other is None


# ── freshness helper ──────────────────────────────────────────────────────────

def test_last_ingested_date_returns_max_success():
    conn = _mem_conn()
    bc.log_ingest(conn, "nse_bhavcopy", date(2026, 7, 1), "SUCCESS", 1200, None)
    bc.log_ingest(conn, "nse_bhavcopy", date(2026, 7, 3), "SUCCESS", 1200, None)
    bc.log_ingest(conn, "nse_bhavcopy", date(2026, 7, 4), "EMPTY", 0, None)  # not counted
    assert store.last_ingested_date(conn) == "2026-07-03"


def test_last_ingested_date_none_when_empty():
    conn = _mem_conn()
    assert store.last_ingested_date(conn) is None


def test_backfill_mode_missing_file_is_empty_not_failed(monkeypatch):
    """A missing historical file on a non-holiday weekday must resolve to EMPTY
    instantly in backfill mode (no retry storm, no calendar dependence)."""
    conn = _mem_conn()
    monkeypatch.setattr(bc, "download_bhavcopy", lambda t, session=None: (None, "udiff"))
    slept = []
    # 2018-02-13 (Mahashivratri) — a real NSE holiday the calendar doesn't know.
    status = bc.ingest_nse(date(2018, 2, 13), conn=conn, treat_missing_as_empty=True,
                           retries=1, sleep=slept.append)
    assert status == "EMPTY"
    assert slept == []  # no retries/backoff
    assert conn.execute("SELECT status FROM ingest_log").fetchone()[0] == "EMPTY"
