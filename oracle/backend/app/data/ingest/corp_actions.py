"""Corporate-actions parser + ingester (Spec 3, Phase 2, Task 2.4).

NSE/BSE publish corporate-action disclosures as free-text `purpose`/`subject`
strings ("BONUS 1:1", "FACE VALUE SPLIT FROM RS 10 TO RS 2", "DIVIDEND - RS 6
PER SHARE"). This module parses them into typed rows for the `corporate_actions`
table that the price-adjustment layer (adjust.py) consumes.

Paranoia principle (a missed/misread split corrupts every downstream chart):
we ONLY emit a typed SPLIT/BONUS when the ratio direction is unambiguous.
Anything we can't confidently classify is stored as action_type='UNKNOWN' with
the raw text kept — never silently dropped, and never guessed. A weekly human
review of UNKNOWN rows (via manual_entry) is the escape hatch the spec calls for.

Ratio convention (must match adjust.action_factor):
  * SPLIT  num/den = price-division factor. Face value "Rs 10 -> Rs 2" is stored
    num=10, den=2 (factor 5). We do NOT parse bare "split a:b" forms — their
    direction is ambiguous in Indian filings, so they go to UNKNOWN.
  * BONUS  a:b (a free per b held) stored num=a, den=b (factor (a+b)/b).
  * RIGHTS stored num=a, den=b but NOT auto-adjusted (v1: flag only).
  * DIVIDEND stores amount (no ratio, no price adjustment).
"""

from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import re

logger = logging.getLogger(__name__)


@dataclass
class ParsedAction:
    action_type: str                 # SPLIT | BONUS | DIVIDEND | RIGHTS | UNKNOWN
    ratio_num: float | None = None
    ratio_den: float | None = None
    amount: float | None = None
    raw_text: str = ""


_BONUS_RE = re.compile(r"bonus\b.*?(\d+)\s*:\s*(\d+)", re.I | re.S)
_RIGHTS_RE = re.compile(r"rights\b.*?(\d+)\s*:\s*(\d+)", re.I | re.S)
# Face-value split: "... From Rs 10/- ... To Rs 2/- ..." (optionally with 'per share')
_FACE_SPLIT_RE = re.compile(
    r"(?:face\s*value|sub[- ]?division|split).*?rs\.?\s*([\d.]+).*?to\s*rs\.?\s*([\d.]+)",
    re.I | re.S,
)
_DIV_AMOUNT_RE = re.compile(r"rs\.?\s*([\d.]+)", re.I)


def _f(s: str) -> float | None:
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def parse_purpose(subject: str) -> ParsedAction:
    """Classify one corporate-action purpose string. Order matters: the most
    specific, unambiguous patterns are tried first; unclassifiable text falls
    through to UNKNOWN with the raw string preserved."""
    raw = (subject or "").strip()
    low = raw.lower()
    if not raw:
        return ParsedAction("UNKNOWN", raw_text=raw)

    # BONUS a:b — unambiguous
    m = _BONUS_RE.search(raw)
    if m and "bonus" in low:
        return ParsedAction("BONUS", _f(m.group(1)), _f(m.group(2)), raw_text=raw)

    # RIGHTS a:b — stored, not auto-adjusted
    m = _RIGHTS_RE.search(raw)
    if m and "rights" in low:
        return ParsedAction("RIGHTS", _f(m.group(1)), _f(m.group(2)), raw_text=raw)

    # SPLIT via face-value change — direction is unambiguous (old -> new)
    if any(k in low for k in ("face value", "sub-division", "sub division", "subdivision", "split")):
        m = _FACE_SPLIT_RE.search(raw)
        if m:
            old, new = _f(m.group(1)), _f(m.group(2))
            if old and new and old > new:   # a real split reduces face value
                return ParsedAction("SPLIT", old, new, raw_text=raw)
        # a "split" mention we can't resolve to a face-value direction -> UNKNOWN
        # (deliberately not guessing a bare "a:b" split direction)

    # DIVIDEND — no price adjustment, but capture the amount
    if "dividend" in low:
        m = _DIV_AMOUNT_RE.search(raw)
        return ParsedAction("DIVIDEND", amount=_f(m.group(1)) if m else None, raw_text=raw)

    return ParsedAction("UNKNOWN", raw_text=raw)


def upsert_actions(records: list[tuple[str, str, str]], conn, source: str = "NSE") -> dict:
    """Parse + upsert a batch of (isin, ex_date_iso, subject) into
    corporate_actions. Returns a small summary count by action_type. Idempotent
    on (isin, ex_date, action_type)."""
    counts: dict[str, int] = {}
    rows = []
    for isin, ex_date, subject in records:
        pa = parse_purpose(subject)
        counts[pa.action_type] = counts.get(pa.action_type, 0) + 1
        rows.append((isin, ex_date, pa.action_type, pa.ratio_num, pa.ratio_den,
                     pa.amount, pa.raw_text, source))
    conn.executemany(
        "INSERT OR REPLACE INTO corporate_actions "
        "(isin, ex_date, action_type, ratio_num, ratio_den, amount, raw_text, source) "
        "VALUES (?,?,?,?,?,?,?,?)",
        rows,
    )
    conn.commit()
    return counts


# ── NSE fetch + range ingest ──────────────────────────────────────────────────

_NSE_CA_URL = ("https://www.nseindia.com/api/corporates-corporateActions"
               "?index=equities&from_date={frm}&to_date={to}")
_HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}


def _ca_get(item: dict, *names: str) -> str | None:
    for n in names:
        if item.get(n) not in (None, ""):
            return item.get(n)
    return None


def _iso_ex_date(v: str | None) -> str | None:
    """NSE ex-dates look like '05-Jun-2026'. Return ISO, or None if unparseable."""
    if not v:
        return None
    for fmt in ("%d-%b-%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(v.strip(), fmt).date().isoformat()
        except ValueError:
            continue
    return None


def parse_actions_json(data: list, resolve_isin) -> list[tuple[str, str, str]]:
    """Turn NSE's corporate-actions JSON into (isin, ex_date, subject) records.
    `resolve_isin(symbol) -> isin|None` maps symbols we know; rows we can't key
    to an ISIN (unknown symbol, no ex-date) are skipped (logged by the caller)."""
    out: list[tuple[str, str, str]] = []
    for item in data or []:
        subject = _ca_get(item, "subject", "purpose") or ""
        ex_date = _iso_ex_date(_ca_get(item, "exDate", "exdate", " exDate"))
        if not subject or not ex_date:
            continue
        isin = _ca_get(item, "isin", "isinNumber")
        if not isin:
            symbol = (_ca_get(item, "symbol") or "").strip().upper()
            isin = resolve_isin(symbol) if symbol else None
        if not isin:
            continue
        out.append((isin, ex_date, subject))
    return out


def download_corp_actions(from_date: date, to_date: date, session=None) -> list:
    """Fetch NSE corporate actions for a date range. Returns [] on any failure
    (best-effort, like the bhavcopy download)."""
    own = session is None
    if own:
        from app.data.ingest.bhavcopy import _nse_session
        session = _nse_session()
    try:
        url = _NSE_CA_URL.format(frm=from_date.strftime("%d-%m-%Y"), to=to_date.strftime("%d-%m-%Y"))
        try:
            resp = session.get(url, headers=_HEADERS, timeout=60)
        except Exception as exc:  # noqa: BLE001
            logger.warning("corp-actions download error %s: %s", url, exc)
            return []
        if getattr(resp, "status_code", 0) != 200:
            return []
        try:
            data = resp.json()
        except Exception:  # noqa: BLE001 — HTML error page, etc.
            return []
        return data if isinstance(data, list) else []
    finally:
        if own:
            try:
                session.close()
            except Exception:  # noqa: BLE001
                pass


def ingest_range(from_date: date, to_date: date, *, conn=None, session=None, resolve_isin=None) -> dict:
    """Download + parse + upsert corporate actions for a date range. Returns the
    by-type summary from upsert_actions ({} if nothing fetched)."""
    from app.data import store
    own_conn = conn is None
    if own_conn:
        conn = store.connect()
    if resolve_isin is None:
        def resolve_isin(sym):  # noqa: E306
            return store.resolve_isin(sym, conn)
    try:
        data = download_corp_actions(from_date, to_date, session=session)
        records = parse_actions_json(data, resolve_isin)
        counts = upsert_actions(records, conn) if records else {}
        logger.info("corp-actions %s..%s: %d parsed, %s", from_date, to_date, len(records), counts)
        return counts
    finally:
        if own_conn:
            conn.close()


def main(argv: list[str] | None = None) -> int:  # pragma: no cover
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser(description="Ingest NSE corporate actions into market_data.db")
    ap.add_argument("--from", dest="frm", required=True, help="start YYYY-MM-DD")
    ap.add_argument("--to", dest="to", required=True, help="end YYYY-MM-DD")
    ap.add_argument("--chunk-days", type=int, default=90, help="request window size")
    args = ap.parse_args(argv)
    start = datetime.strptime(args.frm, "%Y-%m-%d").date()
    end = datetime.strptime(args.to, "%Y-%m-%d").date()
    total: dict = {}
    d = start
    while d <= end:
        chunk_end = min(d + timedelta(days=args.chunk_days), end)
        counts = ingest_range(d, chunk_end)
        for k, v in counts.items():
            total[k] = total.get(k, 0) + v
        d = chunk_end + timedelta(days=1)
    logger.info("corp-actions backfill complete: %s", total)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
