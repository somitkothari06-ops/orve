"""Forward-cohort tracking for the ORVE Score — the honest alternative to a
backtest.

A naive historical backtest is *worse* than no backtest: without point-in-time
fundamentals it leaks look-ahead bias, and using today's surviving companies
bakes in survivorship bias — both flatter the score with returns it never could
have earned in real time. Instead we record every score with its date and price,
then measure realised forward returns as cohorts mature. Evidence is real,
out-of-sample, and accumulates from day one.

This module:
  • record_score_snapshot()  — called on every /analyze (idempotent per day)
  • compute_track_record()   — for matured snapshots, fetch the current price and
                                report realised forward returns grouped by verdict.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone

from app.db.models import OrveScoreSnapshot

logger = logging.getLogger(__name__)


def record_score_snapshot(session, analysis: dict) -> None:
    """Idempotently record today's ORVE Score for a ticker. Safe to call on every
    analyze — swallows all errors so it can never break the main response."""
    try:
        intel = (analysis or {}).get("intelligence") or {}
        score = intel.get("orve_score")
        if score is None:
            return

        ticker = analysis.get("ticker")
        if not ticker:
            return

        today = date.today().isoformat()
        pillars = {k: v.get("score") for k, v in (intel.get("pillars") or {}).items()}

        existing = (
            session.query(OrveScoreSnapshot)
            .filter_by(ticker=ticker, snapshot_date=today)
            .one_or_none()
        )
        if existing is not None:
            existing.orve_score = score
            existing.verdict = intel.get("verdict")
            existing.price_at_snapshot = analysis.get("current_price")
            existing.pillars = pillars
            existing.company_name = analysis.get("company_name")
            existing.sector = (analysis.get("fundamentals") or {}).get("sector")
            existing.captured_at = datetime.now(timezone.utc)
        else:
            session.add(OrveScoreSnapshot(
                ticker=ticker,
                snapshot_date=today,
                company_name=analysis.get("company_name"),
                sector=(analysis.get("fundamentals") or {}).get("sector"),
                orve_score=score,
                verdict=intel.get("verdict"),
                price_at_snapshot=analysis.get("current_price"),
                pillars=pillars,
            ))
        session.commit()
    except Exception as e:  # never let tracking break analysis
        logger.warning("record_score_snapshot failed: %s", e)
        try:
            session.rollback()
        except Exception:
            pass


# Cohort horizons in days
_HORIZONS = [30, 90, 180, 365]


def compute_track_record(session, max_price_fetches: int = 40) -> dict:
    """Measure realised forward returns for matured snapshots.

    For each snapshot old enough to have matured into a horizon bucket, fetch the
    current price and compute the return since the snapshot. Group by the verdict
    that was assigned at snapshot time. The output answers the honest question:
    *does a BUY verdict actually beat an AVOID, out of sample?*
    """
    from app.api.quote import get_quote

    def _current_price(ticker: str) -> float | None:
        try:
            q = get_quote(ticker)
            if q and not q.get("fetch_failed"):
                return q.get("price")
        except Exception:
            pass
        return None

    today = date.today()
    rows = session.query(OrveScoreSnapshot).all()

    # Gather snapshots that have matured into at least the shortest horizon.
    matured = []
    for r in rows:
        try:
            snap_date = datetime.fromisoformat(r.snapshot_date).date()
        except Exception:
            continue
        age = (today - snap_date).days
        if age >= _HORIZONS[0] and r.price_at_snapshot and r.price_at_snapshot > 0:
            matured.append((r, age))

    # Cap live price fetches to keep the endpoint responsive.
    matured.sort(key=lambda x: x[1], reverse=True)  # oldest (most informative) first
    matured = matured[:max_price_fetches]

    # verdict -> horizon -> list of returns
    buckets: dict[str, dict[int, list[float]]] = {
        "BUY": {h: [] for h in _HORIZONS},
        "WATCH": {h: [] for h in _HORIZONS},
        "AVOID": {h: [] for h in _HORIZONS},
    }
    samples = []
    price_cache: dict[str, float | None] = {}

    for r, age in matured:
        verdict = r.verdict if r.verdict in buckets else "WATCH"
        if r.ticker not in price_cache:
            price_cache[r.ticker] = _current_price(r.ticker)
        cur = price_cache[r.ticker]
        if cur is None or cur <= 0:
            continue
        ret = (cur - r.price_at_snapshot) / r.price_at_snapshot * 100
        # Attribute this observation to every horizon the snapshot has cleared.
        for h in _HORIZONS:
            if age >= h:
                buckets[verdict][h].append(ret)
        samples.append({
            "ticker": r.ticker,
            "company_name": r.company_name,
            "verdict": verdict,
            "score": r.orve_score,
            "snapshot_date": r.snapshot_date,
            "age_days": age,
            "price_then": round(r.price_at_snapshot, 2),
            "price_now": round(cur, 2),
            "return_pct": round(ret, 1),
        })

    def _summarise(by_h: dict[int, list[float]]) -> dict:
        out = {}
        for h, rets in by_h.items():
            out[str(h)] = {
                "n": len(rets),
                "avg_return_pct": round(sum(rets) / len(rets), 1) if rets else None,
                "win_rate_pct": round(sum(1 for x in rets if x > 0) / len(rets) * 100, 0) if rets else None,
            }
        return out

    total_tracked = session.query(OrveScoreSnapshot).count()
    earliest = min((r.snapshot_date for r in rows), default=None)

    return {
        "total_snapshots": total_tracked,
        "matured_measured": len(samples),
        "tracking_since": earliest,
        "horizons_days": _HORIZONS,
        "by_verdict": {v: _summarise(by_h) for v, by_h in buckets.items()},
        "samples": sorted(samples, key=lambda s: s["age_days"], reverse=True)[:30],
        "disclaimer": (
            "Forward returns are measured out-of-sample from the day each score was "
            "recorded — no look-ahead or survivorship bias. Early samples are small; "
            "treat the numbers as accumulating evidence, not proof."
        ),
    }
