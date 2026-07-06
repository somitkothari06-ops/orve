"""BSE bhavcopy ingester — the redundancy twin (Spec 3, Phase 2, Task 2.2).

BSE publishes an equivalent end-of-day file in the same SEBI "common bhavcopy"
(UDiFF) format NSE uses, so we reuse the NSE UDiFF parser. Purpose:

  * BSE-only listings get ingested (source='BSE') so coverage isn't NSE-only.
  * For dual-listed stocks (same ISIN on both exchanges) we DON'T overwrite the
    NSE row — INSERT OR IGNORE keeps NSE primary — but we cross-check: if the
    BSE close differs from the stored NSE close by >2%, we flag it in ingest_log
    for a human to look at (data error, or a genuine arbitrage).

This is the answer to "what if NSE blocks us or changes format" — one exchange
breaking doesn't blind the app.
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime, timezone

from app.data import store
from app.data.ingest.bhavcopy import (
    DEFAULT_SERIES, MIN_ROWS, EodRow, _extract_csv, _nse_session,
    parse_udiff, log_ingest, _HEADERS, _TIMEOUT,
)

logger = logging.getLogger(__name__)

# BSE's UDiFF common-bhavcopy (same column layout as NSE's).
_BSE_UDIFF_URL = "https://www.bseindia.com/download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_{yyyymmdd}_F_0000.CSV"
_CROSS_CHECK_PCT = 2.0


def _bse_url(d: date) -> str:
    return _BSE_UDIFF_URL.format(yyyymmdd=d.strftime("%Y%m%d"))


def download_bse_bhavcopy(target: date, session=None) -> str | None:
    """Download BSE's common bhavcopy CSV for `target`. The file may be served
    plain or zipped; handle both. Returns None on any failure."""
    own = session is None
    if own:
        session = _nse_session()  # curl_cffi Chrome session works for BSE too
    try:
        try:
            resp = session.get(_bse_url(target), headers=_HEADERS, timeout=_TIMEOUT)
        except Exception as exc:  # noqa: BLE001
            logger.warning("BSE bhavcopy download error %s: %s", target, exc)
            return None
        if getattr(resp, "status_code", 0) != 200:
            return None
        content = resp.content
        # If it's a zip, extract the CSV; otherwise it's already CSV text.
        csv_text = _extract_csv(content)
        if csv_text is not None:
            return csv_text
        text = content.decode("utf-8", errors="replace")
        return text if "," in text.splitlines()[0] else None
    finally:
        if own:
            try:
                session.close()
            except Exception:  # noqa: BLE001
                pass


def cross_check(rows: list[EodRow], conn) -> list[str]:
    """Return ISINs whose BSE close diverges >2% from the stored NSE close."""
    flagged = []
    for r in rows:
        if r.close is None:
            continue
        nse = conn.execute(
            "SELECT close FROM eod_prices WHERE isin=? AND trade_date=? AND source='NSE'",
            (r.isin, r.trade_date),
        ).fetchone()
        if nse and nse[0]:
            if abs(r.close / nse[0] - 1) * 100 > _CROSS_CHECK_PCT:
                flagged.append(r.isin)
    return flagged


def ingest_bse(target: date, *, series=DEFAULT_SERIES, conn=None, session=None,
               fetch=download_bse_bhavcopy) -> str:
    """Ingest BSE bhavcopy for one date. INSERT OR IGNORE keeps NSE primary for
    dual-listed ISINs; cross-check divergences are logged. Returns SUCCESS /
    EMPTY / FAILED (EMPTY = no file that day)."""
    own_conn = conn is None
    if own_conn:
        conn = store.connect()
    job = "bse_bhavcopy"
    try:
        csv_text = fetch(target, session=session)
        if not csv_text:
            log_ingest(conn, job, target, "EMPTY", 0, None)
            return "EMPTY"
        rows = parse_udiff(csv_text, target, series)
        if len(rows) < MIN_ROWS:
            log_ingest(conn, job, target, "FAILED", 0, f"only {len(rows)} rows")
            return "FAILED"

        flagged = cross_check(rows, conn)
        now = datetime.now(timezone.utc).isoformat()
        conn.executemany(
            "INSERT OR IGNORE INTO eod_prices "
            "(isin, trade_date, symbol, series, open, high, low, close, prev_close, "
            " volume, turnover, delivery_qty, delivery_pct, source, ingested_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [(r.isin, r.trade_date, r.symbol, r.series, r.open, r.high, r.low, r.close,
              r.prev_close, r.volume, r.turnover, r.delivery_qty, r.delivery_pct, "BSE", now)
             for r in rows],
        )
        conn.commit()
        err = f"{len(flagged)} NSE/BSE divergences >2%" if flagged else None
        log_ingest(conn, job, target, "SUCCESS", len(rows), err)
        logger.info("BSE bhavcopy %s: %d rows, %d cross-check flags", target, len(rows), len(flagged))
        return "SUCCESS"
    finally:
        if own_conn:
            conn.close()


def main(argv: list[str] | None = None) -> int:  # pragma: no cover
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser(description="Ingest one day's BSE bhavcopy")
    ap.add_argument("--date", required=True, help="trade date YYYY-MM-DD")
    args = ap.parse_args(argv)
    status = ingest_bse(datetime.strptime(args.date, "%Y-%m-%d").date())
    return 0 if status in ("SUCCESS", "EMPTY") else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
