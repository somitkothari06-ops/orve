"""NSE bhavcopy ingester (Spec 3, Phase 2, Task 2.1).

Downloads NSE's official end-of-day equity bhavcopy for one date, parses it
(supporting BOTH the post-July-2024 UDiFF format and the legacy pre-2024
format), normalises to the `eod_prices` schema, and upserts idempotently into
market_data.db. Every run appends to `ingest_log` for observability.

Run it:  python -m app.data.ingest.bhavcopy --date 2026-07-04

CRITICAL format knowledge
-------------------------
NSE migrated to the UDiFF "common bhavcopy" in July 2024
(`BhavCopy_NSE_CM_0_0_0_YYYYMMDD_F_0000.csv.zip`). The old
`cmDDMMMYYYYbhav.csv.zip` covers history before that. The two use different
column names (UDiFF: `TckrSymb`/`ISIN`/`ClsPric`…; legacy: `SYMBOL`/`CLOSE`…).
We parse both; column lookup is tolerant (tries several documented aliases)
because NSE has renamed columns before and the exact live headers can only be
confirmed against a real file on a networked host.

Delivery data: UDiFF full-bhav variants carry `DELIV_QTY`/`DELIV_PER`; some
UDiFF files omit them, and the pre-2024 delivery lives in a separate
`MTO_DDMMYYYY.DAT`. When delivery is absent we store NULL — never 0 (a real
0% delivery day and a missing-delivery day must stay distinguishable).

Robustness (all handled below):
  * missing file on a known holiday / weekend  -> log EMPTY, exit 0
  * missing file on a trading day              -> retry 3x (30s/2m/10m) -> FAILED, exit 1
  * muhurat session on an otherwise-holiday    -> file exists -> ingest it (trust the file)
  * HTML error page returned with HTTP 200      -> not a valid zip -> treated as missing
  * partial/corrupt zip                         -> validated before any DB write
  * < MIN_ROWS data rows                        -> treated as invalid (never committed)
"""

from __future__ import annotations

import argparse
import io
import logging
import sys
import time
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from app.data import store
from app.data.nse_calendar import is_nse_holiday

logger = logging.getLogger(__name__)

# NSE switched to UDiFF on 2024-07-08. On/after this date we try UDiFF first;
# before it, the legacy format. We still fall back to the other format if the
# primary URL 404s, so a wrong cutover guess self-heals.
UDIFF_START = date(2024, 7, 8)

_UDIFF_URL = "https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{yyyymmdd}_F_0000.csv.zip"
_LEGACY_URL = "https://nsearchives.nseindia.com/content/historical/EQUITIES/{yyyy}/{mon}/cm{dd}{mon}{yyyy}bhav.csv.zip"
# Delivery % lives in a SEPARATE plain-CSV file, not the bhavcopy. This is the
# security-wise delivery-position report (DELIV_QTY/DELIV_PER by symbol+series).
# It's merged into the price rows by (symbol, series); absent -> delivery NULL.
_DELIVERY_URL = "https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{ddmmyyyy}.csv"

_HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
_TIMEOUT = 60

# Series we keep: regular equity (EQ), trade-for-trade (BE), and SME (SM/ST).
# Everything else (derivatives, ETFs handled elsewhere, etc.) is ignored.
DEFAULT_SERIES = frozenset({"EQ", "BE", "SM", "ST"})

# A real NSE equity bhavcopy has ~1800-2200 rows. Anything far below that is an
# error page or a truncated download, never a real trading day.
MIN_ROWS = 1000

_RETRY_BACKOFF = (30, 120, 600)  # seconds — 30s, 2m, 10m
_ONE_DAY = timedelta(days=1)


@dataclass
class EodRow:
    isin: str
    trade_date: str          # ISO YYYY-MM-DD
    symbol: str
    series: str
    open: float | None
    high: float | None
    low: float | None
    close: float | None
    prev_close: float | None
    volume: int | None
    turnover: float | None
    delivery_qty: int | None
    delivery_pct: float | None


# ── parsing helpers ───────────────────────────────────────────────────────────

def _get(row: dict, *names: str) -> str | None:
    """First non-empty value among candidate column names (case/space tolerant)."""
    for n in names:
        if n in row and row[n] not in (None, "", "-"):
            return row[n]
    # tolerant second pass: strip spaces + case-fold the keys
    folded = {(k or "").strip().upper(): v for k, v in row.items()}
    for n in names:
        v = folded.get(n.strip().upper())
        if v not in (None, "", "-"):
            return v
    return None


def _f(v: str | None) -> float | None:
    if v is None:
        return None
    try:
        return float(str(v).replace(",", "").strip())
    except (ValueError, AttributeError):
        return None


def _i(v: str | None) -> int | None:
    f = _f(v)
    return int(f) if f is not None else None


def _iso_from_udiff_date(v: str | None, fallback: date) -> str:
    """UDiFF TradDt is usually YYYY-MM-DD already; be tolerant of DD-MM-YYYY."""
    if not v:
        return fallback.isoformat()
    v = v.strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(v, fmt).date().isoformat()
        except ValueError:
            continue
    return fallback.isoformat()


def parse_udiff(csv_text: str, target: date, series: frozenset[str] = DEFAULT_SERIES) -> list[EodRow]:
    """Parse a UDiFF common-bhavcopy CSV into normalised rows."""
    import csv
    rows: list[EodRow] = []
    reader = csv.DictReader(io.StringIO(csv_text))
    for r in reader:
        srs = (_get(r, "SctySrs", "SERIES") or "").strip().upper()
        if srs not in series:
            continue
        isin = (_get(r, "ISIN") or "").strip()
        symbol = (_get(r, "TckrSymb", "SYMBOL") or "").strip().upper()
        if not symbol:
            continue
        rows.append(EodRow(
            isin=isin or symbol,  # ISIN is canonical; fall back to symbol only if truly absent
            trade_date=_iso_from_udiff_date(_get(r, "TradDt", "TRADE_DATE"), target),
            symbol=symbol, series=srs,
            open=_f(_get(r, "OpnPric", "OPEN")),
            high=_f(_get(r, "HghPric", "HIGH")),
            low=_f(_get(r, "LwPric", "LOW")),
            close=_f(_get(r, "ClsPric", "CLOSE")),
            prev_close=_f(_get(r, "PrvsClsgPric", "PREV_CLOSE")),
            volume=_i(_get(r, "TtlTradgVol", "TTL_TRD_QNTY")),
            turnover=_f(_get(r, "TtlTrfVal", "TURNOVER")),
            delivery_qty=_i(_get(r, "DelvQty", "DELIV_QTY")),
            delivery_pct=_f(_get(r, "DelvPer", "DELIV_PER")),
        ))
    return rows


def parse_legacy(csv_text: str, target: date, series: frozenset[str] = DEFAULT_SERIES) -> list[EodRow]:
    """Parse a pre-2024 `cmDDMMMYYYYbhav.csv` into normalised rows.

    Legacy columns: SYMBOL, SERIES, OPEN, HIGH, LOW, CLOSE, LAST, PREVCLOSE,
    TOTTRDQTY, TOTTRDVAL, TIMESTAMP, TOTALTRADES, ISIN. No delivery (that is
    the separate MTO file) -> delivery stays NULL.
    """
    import csv
    rows: list[EodRow] = []
    reader = csv.DictReader(io.StringIO(csv_text))
    for r in reader:
        srs = (_get(r, "SERIES") or "").strip().upper()
        if srs not in series:
            continue
        symbol = (_get(r, "SYMBOL") or "").strip().upper()
        if not symbol:
            continue
        isin = (_get(r, "ISIN") or "").strip()
        rows.append(EodRow(
            isin=isin or symbol,
            trade_date=target.isoformat(),
            symbol=symbol, series=srs,
            open=_f(_get(r, "OPEN")),
            high=_f(_get(r, "HIGH")),
            low=_f(_get(r, "LOW")),
            close=_f(_get(r, "CLOSE")),
            prev_close=_f(_get(r, "PREVCLOSE")),
            volume=_i(_get(r, "TOTTRDQTY")),
            turnover=_f(_get(r, "TOTTRDVAL")),
            delivery_qty=None,
            delivery_pct=None,
        ))
    return rows


# ── download ──────────────────────────────────────────────────────────────────

def _nse_session():
    """A curl_cffi Chrome-impersonating session, warmed up against nseindia.com
    (the same pattern the events/options modules already use)."""
    from curl_cffi.requests import Session as CurlSession
    s = CurlSession(impersonate="chrome")
    try:
        s.get("https://www.nseindia.com", headers=_HEADERS, timeout=8)
    except Exception:  # noqa: BLE001 — warmup is best-effort
        pass
    return s


def _extract_csv(zip_bytes: bytes) -> str | None:
    """Return the first CSV inside a zip, or None if the payload is not a valid
    zip (e.g. an HTML error page served with HTTP 200) or has no CSV."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile:
        return None
    for name in zf.namelist():
        if name.lower().endswith(".csv"):
            return zf.read(name).decode("utf-8", errors="replace")
    return None


def download_bhavcopy(target: date, session=None) -> tuple[str | None, str]:
    """Download + extract the bhavcopy CSV for `target`. Returns (csv_text|None,
    fmt) where fmt is 'udiff' or 'legacy'. Tries the era-appropriate URL first,
    then the other format as a fallback. Network/parse failures return None."""
    own = session is None
    if own:
        session = _nse_session()
    try:
        prefer_udiff = target >= UDIFF_START
        attempts = [("udiff", _udiff_url(target)), ("legacy", _legacy_url(target))]
        if not prefer_udiff:
            attempts.reverse()
        for fmt, url in attempts:
            try:
                resp = session.get(url, headers=_HEADERS, timeout=_TIMEOUT)
            except Exception as exc:  # noqa: BLE001
                logger.warning("bhavcopy download error (%s) %s: %s", fmt, url, exc)
                continue
            if getattr(resp, "status_code", 0) != 200:
                continue
            csv_text = _extract_csv(resp.content)
            if csv_text:
                return csv_text, fmt
        return None, "udiff" if prefer_udiff else "legacy"
    finally:
        if own:
            try:
                session.close()
            except Exception:  # noqa: BLE001
                pass


def parse_delivery(csv_text: str) -> dict[tuple[str, str], tuple[int | None, float | None]]:
    """Parse sec_bhavdata_full into {(symbol, series): (deliv_qty, deliv_pct)}.

    NSE's header has leading spaces (' DELIV_QTY', ' DELIV_PER', ' SERIES') and
    uses '-' for rows without a delivery figure — `_get`/`_f` already normalise
    both, so a missing/dash delivery becomes None (NULL), never 0.
    """
    import csv
    out: dict[tuple[str, str], tuple[int | None, float | None]] = {}
    reader = csv.DictReader(io.StringIO(csv_text))
    for r in reader:
        sym = (_get(r, "SYMBOL") or "").strip().upper()
        if not sym:
            continue
        srs = (_get(r, "SERIES") or "").strip().upper()
        out[(sym, srs)] = (_i(_get(r, "DELIV_QTY")), _f(_get(r, "DELIV_PER")))
    return out


def download_delivery(target: date, session=None) -> dict[tuple[str, str], tuple[int | None, float | None]]:
    """Fetch + parse the delivery report for `target`. Returns {} on any failure
    — delivery is enrichment and must never block the price ingest (older dates
    and holidays simply won't have this file)."""
    own = session is None
    if own:
        session = _nse_session()
    try:
        url = _DELIVERY_URL.format(ddmmyyyy=target.strftime("%d%m%Y"))
        try:
            resp = session.get(url, headers=_HEADERS, timeout=_TIMEOUT)
        except Exception as exc:  # noqa: BLE001
            logger.warning("delivery download error %s: %s", url, exc)
            return {}
        if getattr(resp, "status_code", 0) != 200:
            return {}
        text = resp.content.decode("utf-8", errors="replace")
        # An HTML error page won't parse into symbol keys — parse_delivery just
        # returns {} for it, which is the safe outcome.
        return parse_delivery(text)
    finally:
        if own:
            try:
                session.close()
            except Exception:  # noqa: BLE001
                pass


def merge_delivery(rows: list[EodRow], delivery: dict) -> int:
    """Fill delivery_qty/delivery_pct on rows from a delivery map. Returns the
    number of rows enriched."""
    n = 0
    for r in rows:
        hit = delivery.get((r.symbol, r.series))
        if hit is not None:
            r.delivery_qty, r.delivery_pct = hit
            n += 1
    return n


def _udiff_url(d: date) -> str:
    return _UDIFF_URL.format(yyyymmdd=d.strftime("%Y%m%d"))


def _legacy_url(d: date) -> str:
    return _LEGACY_URL.format(yyyy=d.strftime("%Y"), mon=d.strftime("%b").upper(), dd=d.strftime("%d"))


# ── persistence ───────────────────────────────────────────────────────────────

def upsert_rows(rows: list[EodRow], source: str, conn) -> int:
    """Idempotent write: INSERT OR REPLACE on (isin, trade_date). Returns count."""
    now = datetime.now(timezone.utc).isoformat()
    conn.executemany(
        "INSERT OR REPLACE INTO eod_prices "
        "(isin, trade_date, symbol, series, open, high, low, close, prev_close, "
        " volume, turnover, delivery_qty, delivery_pct, source, ingested_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [(r.isin, r.trade_date, r.symbol, r.series, r.open, r.high, r.low, r.close,
          r.prev_close, r.volume, r.turnover, r.delivery_qty, r.delivery_pct, source, now)
         for r in rows],
    )
    conn.commit()
    return len(rows)


def log_ingest(conn, job: str, target: date, status: str, rows: int, error: str | None) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO ingest_log (job, target_date, status, rows, error, ran_at) "
        "VALUES (?,?,?,?,?,?)",
        (job, target.isoformat(), status, rows, error, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()


# ── orchestration ─────────────────────────────────────────────────────────────

def ingest_nse(
    target: date,
    *,
    series: frozenset[str] = DEFAULT_SERIES,
    conn=None,
    session=None,
    retries: int = 3,
    backoff=_RETRY_BACKOFF,
    sleep=time.sleep,
    fetch_delivery=download_delivery,
    treat_missing_as_empty: bool = False,
) -> str:
    """Ingest one date. Returns status: 'SUCCESS' | 'EMPTY' | 'FAILED'.

    * We ALWAYS attempt the download first (muhurat sessions produce a real file
      on an otherwise-holiday date — trust the file over the calendar).
    * Daily mode (default): a missing file on a weekend/known-holiday -> EMPTY;
      on an apparent trading day -> retry with backoff, then FAILED.
    * Backfill mode (`treat_missing_as_empty=True`): a missing historical file
      means "no trading that day" (holiday or absent archive), so it becomes
      EMPTY immediately — no long retries and no dependence on the holiday
      calendar (which only needs to be right for *today*, not all of history).
      A whole broken URL would then show as EMPTY across every date, which is
      obvious in the backfill summary (0 SUCCESS).
    """
    own_conn = conn is None
    if own_conn:
        conn = store.connect()
    job = "nse_bhavcopy"
    try:
        attempt = 0
        while True:
            csv_text, fmt = download_bhavcopy(target, session=session)
            if csv_text is not None:
                rows = parse_udiff(csv_text, target, series) if fmt == "udiff" else parse_legacy(csv_text, target, series)
                if len(rows) < MIN_ROWS:
                    logger.warning("bhavcopy %s: only %d rows (< %d) — treating as invalid",
                                   target, len(rows), MIN_ROWS)
                    csv_text = None  # fall through to retry/holiday logic
                else:
                    # Enrich with delivery % from the separate report (best-effort).
                    try:
                        deliv = fetch_delivery(target, session=session)
                    except Exception as exc:  # noqa: BLE001 — never block prices
                        logger.warning("delivery fetch failed for %s: %s", target, exc)
                        deliv = {}
                    enriched = merge_delivery(rows, deliv) if deliv else 0
                    n = upsert_rows(rows, source="NSE", conn=conn)
                    log_ingest(conn, job, target, "SUCCESS", n, None)
                    logger.info("bhavcopy %s: ingested %d rows (%s), %d with delivery",
                                target, n, fmt, enriched)
                    return "SUCCESS"

            # No valid file. Backfill mode: absent historical file = no trading
            # that day → EMPTY immediately (skip calendar + long retries).
            if treat_missing_as_empty:
                log_ingest(conn, job, target, "EMPTY", 0, None)
                logger.info("bhavcopy %s: no file (backfill) — EMPTY", target)
                return "EMPTY"

            # Daily mode. Weekend/known holiday → expected empty.
            if target.weekday() >= 5 or is_nse_holiday(target):
                log_ingest(conn, job, target, "EMPTY", 0, None)
                logger.info("bhavcopy %s: no file on holiday/weekend — EMPTY", target)
                return "EMPTY"

            # Trading day with no file → retry with backoff, then FAILED.
            if attempt >= retries - 1:
                log_ingest(conn, job, target, "FAILED", 0, "no valid bhavcopy after retries")
                logger.error("bhavcopy %s: FAILED after %d attempts", target, attempt + 1)
                return "FAILED"
            wait = backoff[min(attempt, len(backoff) - 1)]
            logger.warning("bhavcopy %s: no file, retry %d in %ss", target, attempt + 1, wait)
            sleep(wait)
            attempt += 1
    finally:
        if own_conn:
            conn.close()


def _already_done(conn, job: str, target: date) -> bool:
    """True if this date already has a SUCCESS or EMPTY entry in ingest_log —
    the basis for a resumable backfill (re-running skips completed days)."""
    row = conn.execute(
        "SELECT 1 FROM ingest_log WHERE job=? AND target_date=? AND status IN ('SUCCESS','EMPTY') LIMIT 1",
        (job, target.isoformat()),
    ).fetchone()
    return row is not None


def backfill(
    start: date,
    end: date,
    *,
    series: frozenset[str] = DEFAULT_SERIES,
    conn=None,
    session=None,
    throttle: float = 2.0,
    sleep=time.sleep,
    ingest=ingest_nse,
) -> dict:
    """Backfill [start, end] inclusive. Skips days already SUCCESS/EMPTY in
    ingest_log (resumable), throttles between requests, and returns a summary
    count by status.

    Runs each day in `treat_missing_as_empty` mode: a missing historical file
    is no-trading (EMPTY) and resolves in a single request — no 12.5-minute
    retry storm on old holidays, and no reliance on the holiday calendar.
    """
    own_conn = conn is None
    if own_conn:
        conn = store.connect()
    job = "nse_bhavcopy"
    summary = {"SUCCESS": 0, "EMPTY": 0, "FAILED": 0, "SKIPPED": 0}
    try:
        d = start
        while d <= end:
            if _already_done(conn, job, d):
                summary["SKIPPED"] += 1
                d += _ONE_DAY
                continue
            status = ingest(d, series=series, conn=conn, session=session,
                            treat_missing_as_empty=True, retries=1)
            summary[status] = summary.get(status, 0) + 1
            # Every non-skipped day makes at least one request (the existence
            # probe), so throttle after each one (except the last).
            if d < end:
                sleep(throttle)
            d += _ONE_DAY
        logger.info("backfill %s..%s: %s", start, end, summary)
        return summary
    finally:
        if own_conn:
            conn.close()


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser(description="Ingest NSE bhavcopy into market_data.db")
    ap.add_argument("--date", help="single trade date YYYY-MM-DD")
    ap.add_argument("--from", dest="from_date", help="backfill start YYYY-MM-DD (with --to)")
    ap.add_argument("--to", dest="to_date", help="backfill end YYYY-MM-DD (with --from)")
    ap.add_argument("--series", default=None, help="comma-separated series allowlist (default EQ,BE,SM,ST)")
    args = ap.parse_args(argv)

    series = frozenset(s.strip().upper() for s in args.series.split(",")) if args.series else DEFAULT_SERIES

    if args.from_date and args.to_date:
        start = datetime.strptime(args.from_date, "%Y-%m-%d").date()
        end = datetime.strptime(args.to_date, "%Y-%m-%d").date()
        summary = backfill(start, end, series=series)
        return 0 if summary.get("FAILED", 0) == 0 else 1

    if args.date:
        target = datetime.strptime(args.date, "%Y-%m-%d").date()
    else:
        # No date given → the latest trading day whose EOD file should already
        # be published. NSE publishes bhavcopy ~19:00 IST, so before ~18:00 IST
        # (and in the early hours after the IST midnight rollover) target the
        # previous calendar day — otherwise a delayed or early-morning run
        # chases a file that doesn't exist yet and fails as a false
        # "trading day, no file".
        ist_now = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
        target = ist_now.date()
        if ist_now.hour < 18:
            target -= _ONE_DAY
    status = ingest_nse(target, series=series)
    return 0 if status in ("SUCCESS", "EMPTY") else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
