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

import re
from dataclasses import dataclass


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
