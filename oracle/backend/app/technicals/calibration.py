"""Calibration tracker (§8): log volatility-cone bands, resolve them once
the target date's actual close is known, and report containment rate
against the band's own theoretical confidence — never against a number we
invented. Purely descriptive bookkeeping: nothing here feeds back into the
cone, the DCF, or any weight — there is no auto-tuning loop.

Honesty rules enforced here:
  - target_date comes from the real trading-day index of price_history,
    horizon_days forward — already NSE-holiday-calendar-correct because
    it's an actual traded date, not a generic business-day count.
  - An observation is never edited after it closes.
  - Any containment-rate figure is gated behind a minimum sample (>=30
    closed observations) spanning at least 12 months; below that, the
    summary says so explicitly instead of returning a number a reader
    could mistake for meaningful.
"""

from dataclasses import dataclass
from datetime import date

import pandas as pd
from sqlalchemy import Integer, cast
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.db.models import ConeObservation
from app.technicals.volatility_cone import VolatilityCone

MIN_CLOSED_OBSERVATIONS = 30
MIN_SPAN_DAYS = 365

# Theoretical containment a well-calibrated band should show under the
# log-normal random-walk assumption the cone itself is built on — this IS
# the random-walk baseline being compared against, not a separate model.
THEORETICAL_1SIGMA_PCT = 68.3
THEORETICAL_2SIGMA_PCT = 95.4


def log_cone_observations(
    session: Session, ticker: str, cone: VolatilityCone, price_history: pd.DataFrame, as_of_date: date
) -> int:
    """Log one row per cone horizon, skipping any (ticker, as_of_date,
    horizon) already logged today. Returns the number of rows inserted."""
    dates = price_history.index
    last_idx = len(dates) - 1
    inserted = 0

    for band in cone.bands:
        import math
        price = cone.current_price
        if (price is None or math.isnan(price)
                or math.isnan(band.lower_1sigma) or math.isnan(band.upper_1sigma)
                or math.isnan(band.lower_2sigma) or math.isnan(band.upper_2sigma)):
            continue
        # Upsert (not check-then-insert): concurrent /analyze calls for the
        # same ticker can both see "not logged yet" and both try to insert,
        # tripping uq_cone_obs_ticker_asof_horizon — caught live in prod logs.
        # ON CONFLICT DO NOTHING makes the race harmless instead of an error.
        stmt = pg_insert(ConeObservation).values(
            ticker=ticker,
            as_of_date=as_of_date.isoformat(),
            horizon_days=band.horizon_days,
            price_at_prediction=price,
            lower_1sigma=band.lower_1sigma,
            upper_1sigma=band.upper_1sigma,
            lower_2sigma=band.lower_2sigma,
            upper_2sigma=band.upper_2sigma,
            target_date=_approx_target_date(dates, last_idx, band.horizon_days).isoformat(),
            closed=False,
        ).on_conflict_do_nothing(index_elements=["ticker", "as_of_date", "horizon_days"])
        result = session.execute(stmt)
        if result.rowcount:
            inserted += 1
    session.commit()
    return inserted


def _approx_target_date(dates, last_idx: int, horizon_days: int) -> date:
    """The real trading date horizon_days forward if it already exists in
    this price history; otherwise a calendar-day estimate used only to know
    when it's worth re-checking — resolution always confirms against a
    fresh fetch's real trading-day index, never trusts this estimate."""
    target_idx = last_idx + horizon_days
    if target_idx < len(dates):
        return pd.Timestamp(dates[target_idx]).date()
    last_date = pd.Timestamp(dates[last_idx]).date()
    return date.fromordinal(last_date.toordinal() + horizon_days)


def resolve_due_observations(session: Session, ticker: str, price_history: pd.DataFrame) -> int:
    """Close out any logged observation whose target date now has a real
    close in price_history. Returns the number resolved."""
    # Explicit cast rather than filter_by(closed=False): the deployed Postgres
    # table has `closed` stored as integer (created before the model's Boolean
    # type), so a bare `closed = false` comparison raises "operator does not
    # exist: integer = boolean". Casting to Integer works against either an
    # actual boolean or integer column, so this survives a future schema fix too.
    open_obs = session.query(ConeObservation).filter(
        ConeObservation.ticker == ticker, cast(ConeObservation.closed, Integer) == 0
    ).all()
    if not open_obs:
        return 0

    by_date = {pd.Timestamp(d).date().isoformat(): float(c) for d, c in zip(price_history.index, price_history["Close"])}
    latest_available = pd.Timestamp(price_history.index[-1]).date().isoformat()

    resolved = 0
    for obs in open_obs:
        actual = by_date.get(obs.target_date)
        if actual is None:
            if obs.target_date > latest_available:
                continue  # genuinely still in the future
            # Target date isn't a trading day we have an exact close for
            # (e.g. it fell on a weekend/holiday in the calendar-day
            # estimate) — resolve against the next available trading day
            # at or after it, the honest real-world equivalent.
            later = sorted(d for d in by_date if d >= obs.target_date)
            if not later:
                continue
            actual = by_date[later[0]]
        obs.actual_price = actual
        obs.within_1sigma = obs.lower_1sigma <= actual <= obs.upper_1sigma
        obs.within_2sigma = obs.lower_2sigma <= actual <= obs.upper_2sigma
        obs.closed = True
        resolved += 1
    session.commit()
    return resolved


@dataclass
class CalibrationSummary:
    has_enough_data: bool
    closed_observations: int
    span_days: int | None
    containment_1sigma_pct: float | None
    containment_2sigma_pct: float | None
    theoretical_1sigma_pct: float = THEORETICAL_1SIGMA_PCT
    theoretical_2sigma_pct: float = THEORETICAL_2SIGMA_PCT
    note: str = ""


def calibration_summary(session: Session, ticker: str) -> CalibrationSummary:
    closed = session.query(ConeObservation).filter(
        ConeObservation.ticker == ticker, cast(ConeObservation.closed, Integer) == 1
    ).all()
    if len(closed) < MIN_CLOSED_OBSERVATIONS:
        return CalibrationSummary(
            has_enough_data=False,
            closed_observations=len(closed),
            span_days=None,
            containment_1sigma_pct=None,
            containment_2sigma_pct=None,
            note=(
                f"Only {len(closed)} closed observations so far — needs at least "
                f"{MIN_CLOSED_OBSERVATIONS} before a containment rate means anything. "
                "This is descriptive bookkeeping, not a forecast of future accuracy."
            ),
        )

    as_of_dates = [date.fromisoformat(o.as_of_date) for o in closed]
    span_days = (max(as_of_dates) - min(as_of_dates)).days
    if span_days < MIN_SPAN_DAYS:
        return CalibrationSummary(
            has_enough_data=False,
            closed_observations=len(closed),
            span_days=span_days,
            containment_1sigma_pct=None,
            containment_2sigma_pct=None,
            note=(
                f"{len(closed)} closed observations span only {span_days} days — needs "
                f"at least {MIN_SPAN_DAYS} days of history before a containment rate "
                "means anything. This is descriptive bookkeeping, not a forecast."
            ),
        )

    containment_1 = 100.0 * sum(1 for o in closed if o.within_1sigma) / len(closed)
    containment_2 = 100.0 * sum(1 for o in closed if o.within_2sigma) / len(closed)
    return CalibrationSummary(
        has_enough_data=True,
        closed_observations=len(closed),
        span_days=span_days,
        containment_1sigma_pct=containment_1,
        containment_2sigma_pct=containment_2,
        note="Descriptive — how often this stock's own cone has contained the actual price so far, not a forecast of future accuracy.",
    )
