"""Comparative Decision Journal — "on the day you bought X, what was the
best-scoring alternative in the same sector, and how did it actually do?"

Honest scoping (read before extending or using this module's output):
  This needs OrveScoreSnapshot to have OTHER stocks' scores recorded on the
  SAME historical date as the journal entry — which only exists from when
  the nightly Top Picks batch started actually running across a real
  universe (per this project's own commit history, that's roughly
  2026-07-08 onward). A decision logged before that date has no
  contemporaneous cross-sectional data to compare against — this degrades
  to "not enough historical coverage yet" rather than guessing or silently
  comparing against a DIFFERENT day's scores (which would be a real,
  subtle correctness bug: comparing today's alternative-stock ranking
  against a past decision is not the same claim as "this was the best
  alternative AT THE TIME," and conflating the two would overstate the
  hindsight-fairness of the comparison).

  This gets richer automatically as more nightly batches accumulate —
  it is not a one-time backfill, it's a live-forward capability.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# How many days around the decision date to search for a snapshot of the
# SAME ticker (to recover its sector if not stored on the decision itself)
# and of sector-mates (to find the best-scoring alternative that day).
# Small window — the whole point is "as of that day," not "sometime nearby."
SNAPSHOT_DATE_TOLERANCE_DAYS = 2


@dataclass
class ComparativeResult:
    available: bool
    decision_ticker: str | None = None
    decision_date: str | None = None
    decision_orve_score: float | None = None
    alternative_ticker: str | None = None
    alternative_company_name: str | None = None
    alternative_orve_score: float | None = None
    sector: str | None = None
    decision_forward_return_pct: float | None = None
    alternative_forward_return_pct: float | None = None
    headline: str | None = None
    reason: str | None = None


def _nearest_snapshot_date(session, ticker: str, target_date: str):
    """The closest OrveScoreSnapshot date for this ticker within tolerance,
    or None. Journal entries and nightly batches don't always land on
    exactly the same calendar day (weekends, a decision logged after
    market close), so this tolerates a small window rather than requiring
    an exact match."""
    from app.db.models import OrveScoreSnapshot
    from sqlalchemy import func

    target = datetime.fromisoformat(target_date).date()
    low = (target - timedelta(days=SNAPSHOT_DATE_TOLERANCE_DAYS)).isoformat()
    high = (target + timedelta(days=SNAPSHOT_DATE_TOLERANCE_DAYS)).isoformat()

    row = (session.query(OrveScoreSnapshot.snapshot_date)
           .filter(OrveScoreSnapshot.ticker == ticker,
                   OrveScoreSnapshot.snapshot_date >= low,
                   OrveScoreSnapshot.snapshot_date <= high)
           .order_by(func.abs(func.julianday(OrveScoreSnapshot.snapshot_date) - func.julianday(target_date)))
           .first())
    return row[0] if row else None


def _forward_return_pct(ticker: str, from_date: str) -> float | None:
    """Simple return from the closest trading day on/after from_date to the
    most recent price we have. Uses the same own-database price history as
    everything else in the Engine layer — no depth limit here."""
    from app.data import store
    import pandas as pd

    try:
        df = store.get_price_history(ticker, period="max")
        if df is None or df.empty:
            return None
        idx = df.index
        if idx.tz is not None:
            idx = idx.tz_localize(None)
            df = df.set_axis(idx)
        target = pd.Timestamp(from_date)
        candidates = idx[idx >= target]
        if len(candidates) == 0:
            return None
        start_price = float(df.loc[candidates[0], "Close"])
        end_price = float(df["Close"].iloc[-1])
        if start_price <= 0:
            return None
        return round((end_price - start_price) / start_price * 100, 2)
    except Exception as exc:
        logger.warning("comparative_journal: forward return failed for %s: %s", ticker, exc)
        return None


def compare_decision_to_best_alternative(decision_id: int, user_id: str) -> ComparativeResult:
    """Entry point. Takes a DecisionLog row and finds the best-scoring
    sector-mate as of that same date, then compares both stocks' actual
    forward return from that date to now."""
    from app.db.models import DecisionLog, OrveScoreSnapshot
    from app.db.session import get_session

    session = get_session()
    try:
        decision = session.get(DecisionLog, decision_id)
        if not decision or decision.user_id != user_id:
            return ComparativeResult(available=False, reason="Decision not found.")

        decision_date = decision.created_at.date().isoformat()

        snap_date = _nearest_snapshot_date(session, decision.ticker, decision_date)
        if not snap_date:
            return ComparativeResult(
                available=False,
                decision_ticker=decision.ticker, decision_date=decision_date,
                reason="No score snapshot exists for this ticker on/near this date — "
                       "either it predates when nightly scoring coverage started, or "
                       "this ticker hasn't been analysed on that date.",
            )

        subject_snap = (session.query(OrveScoreSnapshot)
                         .filter_by(ticker=decision.ticker, snapshot_date=snap_date).first())
        if not subject_snap or not subject_snap.sector:
            return ComparativeResult(
                available=False,
                decision_ticker=decision.ticker, decision_date=decision_date,
                reason="Sector unknown for this ticker on that date — can't find sector-mates to compare against.",
            )

        alternative = (session.query(OrveScoreSnapshot)
                       .filter(OrveScoreSnapshot.snapshot_date == snap_date,
                               OrveScoreSnapshot.sector == subject_snap.sector,
                               OrveScoreSnapshot.ticker != decision.ticker)
                       .order_by(OrveScoreSnapshot.orve_score.desc())
                       .first())
        if not alternative:
            return ComparativeResult(
                available=False,
                decision_ticker=decision.ticker, decision_date=decision_date,
                sector=subject_snap.sector,
                reason=f"No other {subject_snap.sector} stocks were scored on this date to compare against.",
            )

        decision_fwd = _forward_return_pct(decision.ticker, snap_date)
        alt_fwd = _forward_return_pct(alternative.ticker, snap_date)
        if decision_fwd is None or alt_fwd is None:
            return ComparativeResult(
                available=False,
                decision_ticker=decision.ticker, decision_date=decision_date,
                sector=subject_snap.sector,
                reason="Couldn't compute forward returns from our own price history for one or both stocks.",
            )

        gap = round(decision_fwd - alt_fwd, 2)
        if gap >= 0:
            headline = f"Your pick outperformed the best {subject_snap.sector} alternative by {gap:+.1f}pp"
        else:
            headline = f"The best {subject_snap.sector} alternative that day outperformed your pick by {abs(gap):.1f}pp"

        return ComparativeResult(
            available=True,
            decision_ticker=decision.ticker, decision_date=decision_date,
            decision_orve_score=subject_snap.orve_score,
            alternative_ticker=alternative.ticker,
            alternative_company_name=alternative.company_name,
            alternative_orve_score=alternative.orve_score,
            sector=subject_snap.sector,
            decision_forward_return_pct=decision_fwd,
            alternative_forward_return_pct=alt_fwd,
            headline=headline,
        )
    finally:
        session.close()
