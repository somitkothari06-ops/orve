"""Fundamentals-similarity search — "businesses like this one," not just
"same sector tag." (ORVE Engine feature.)

The existing peer comparison (`peers/engine.py`) matches on sector/industry
only, which misses real-world similarity: a lending NBFC and a small private
bank behave alike; two capex-cycle industrials in different sectors move
together; a genuine conglomerate has no real sector peer at all.

Rather than building a new embedding pipeline, this reuses the pillar scores
(`value`, `quality`, `moat`, `safety`, `growth`, each 0-100) already computed
by `intelligence/score.py` and persisted nightly in `OrveScoreSnapshot` for
every ticker the nightly Top Picks batch has ever touched. Those five
dimensions ARE a fundamentals fingerprint — a lending NBFC and a small bank
will land close together in quality/safety/moat space even with different
sector tags, which is exactly the cross-sector similarity sector-matching
misses. No new data source, no new nightly job, no embedding model.

Method: nearest-neighbour by Euclidean distance across the 5-dim pillar
vector, using each ticker's MOST RECENT snapshot. Honest degradation:
tickers with no pillar snapshot yet simply aren't in the candidate pool
(most of the universe gets one from the nightly Top Picks batch — coverage
grows over time rather than needing an upfront backfill).
"""

from __future__ import annotations

import logging
import math

logger = logging.getLogger(__name__)

PILLAR_KEYS = ["value", "quality", "moat", "safety", "growth"]


def _latest_pillar_vectors(session) -> dict[str, dict]:
    """ticker -> {pillars: {...}, sector, company_name, snapshot_date}, one row
    per ticker (most recent snapshot_date only)."""
    from app.db.models import OrveScoreSnapshot
    from sqlalchemy import func

    subq = (
        session.query(
            OrveScoreSnapshot.ticker,
            func.max(OrveScoreSnapshot.snapshot_date).label("max_date"),
        )
        .group_by(OrveScoreSnapshot.ticker)
        .subquery()
    )
    rows = (
        session.query(OrveScoreSnapshot)
        .join(subq, (OrveScoreSnapshot.ticker == subq.c.ticker) &
              (OrveScoreSnapshot.snapshot_date == subq.c.max_date))
        .all()
    )

    out = {}
    for r in rows:
        pillars = r.pillars or {}
        if not all(k in pillars and pillars[k] is not None for k in PILLAR_KEYS):
            continue  # incomplete vector — exclude rather than fill with a guess
        out[r.ticker] = {
            "pillars": {k: float(pillars[k]) for k in PILLAR_KEYS},
            "sector": r.sector,
            "company_name": r.company_name,
            "snapshot_date": r.snapshot_date,
        }
    return out


def _distance(a: dict, b: dict) -> float:
    return math.sqrt(sum((a[k] - b[k]) ** 2 for k in PILLAR_KEYS))


def find_similar_businesses(ticker: str, top_n: int = 5, cross_sector_only: bool = False) -> dict:
    """Returns the top_n tickers with the closest fundamentals fingerprint.

    cross_sector_only=True filters out same-sector matches, surfacing the
    genuinely novel angle (a similar business outside the obvious peer set)
    rather than duplicating what the sector-based peer tab already shows.
    """
    from app.db.session import get_session

    session = get_session()
    try:
        vectors = _latest_pillar_vectors(session)
    finally:
        session.close()

    if ticker not in vectors:
        return {
            "available": False,
            "reason": "No pillar snapshot yet for this ticker — it needs to have been "
                      "analysed at least once (nightly batch or a manual /analyze call).",
        }

    subject = vectors[ticker]
    candidates = []
    for other_ticker, data in vectors.items():
        if other_ticker == ticker:
            continue
        if cross_sector_only and data.get("sector") and subject.get("sector") and data["sector"] == subject["sector"]:
            continue
        dist = _distance(subject["pillars"], data["pillars"])
        candidates.append({
            "ticker": other_ticker,
            "company_name": data.get("company_name"),
            "sector": data.get("sector"),
            "distance": round(dist, 2),
            "pillars": data["pillars"],
        })

    candidates.sort(key=lambda c: c["distance"])

    if not candidates:
        return {"available": False, "reason": "No other tickers with a pillar snapshot to compare against yet"}

    return {
        "available": True,
        "subject_ticker": ticker,
        "subject_pillars": subject["pillars"],
        "subject_sector": subject.get("sector"),
        "universe_size": len(vectors),
        "similar": candidates[:top_n],
    }
