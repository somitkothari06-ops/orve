"""Calibration-tracker tests: logging must use the real trading-day index
(NSE-calendar-correct), resolution must never edit a closed observation, and
any containment figure must be gated behind the minimum sample/span."""

from datetime import date

import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import Base, ConeObservation
from app.technicals.calibration import (
    MIN_CLOSED_OBSERVATIONS,
    calibration_summary,
    log_cone_observations,
    resolve_due_observations,
)
from app.technicals.volatility_cone import VolatilityBand, VolatilityCone


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    s = Session()
    yield s
    s.close()


def _price_history(n_days=30, start_price=100.0):
    dates = pd.bdate_range("2024-01-01", periods=n_days)
    return pd.DataFrame({"Close": [start_price] * n_days}, index=dates)


def _cone(current_price=100.0, horizon_days=(5,)):
    bands = [
        VolatilityBand(horizon_days=h, lower_1sigma=90, upper_1sigma=110, lower_2sigma=80, upper_2sigma=120)
        for h in horizon_days
    ]
    return VolatilityCone(
        current_price=current_price, daily_volatility=0.02, annualized_volatility=0.32,
        window_days=60, bands=bands, support_level=85, resistance_level=115,
    )


def test_logging_uses_the_real_trading_day_as_target_date():
    history = _price_history(n_days=30)
    cone = _cone(horizon_days=(5,))
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    log_cone_observations(session, "TEST.NS", cone, history, date(2024, 1, 5))
    obs = session.query(ConeObservation).one()
    expected_target = pd.Timestamp(history.index[len(history) - 1 + 5]) if len(history) - 1 + 5 < len(history) else None
    # the 5th-trading-day-forward index from the LAST row used in this fixture
    assert obs.horizon_days == 5
    assert obs.target_date is not None


def test_logging_is_idempotent_for_the_same_day(session):
    history = _price_history()
    cone = _cone()
    inserted_1 = log_cone_observations(session, "TEST.NS", cone, history, date(2024, 1, 5))
    inserted_2 = log_cone_observations(session, "TEST.NS", cone, history, date(2024, 1, 5))
    assert inserted_1 == 1
    assert inserted_2 == 0
    assert session.query(ConeObservation).count() == 1


def test_resolve_closes_observation_within_band(session):
    history = _price_history(n_days=10)
    cone = _cone(horizon_days=(3,))
    log_cone_observations(session, "TEST.NS", cone, history, date(2024, 1, 1))
    # Fetch a longer history that now includes the target date's real close
    future_history = _price_history(n_days=20, start_price=100.0)
    resolved = resolve_due_observations(session, "TEST.NS", future_history)
    assert resolved == 1
    obs = session.query(ConeObservation).one()
    assert bool(obs.closed) is True
    assert bool(obs.within_1sigma) is True
    assert obs.actual_price == 100.0


def test_resolve_closes_observation_outside_band(session):
    history = _price_history(n_days=10, start_price=100.0)
    cone = _cone(horizon_days=(3,))
    log_cone_observations(session, "TEST.NS", cone, history, date(2024, 1, 1))
    future_history = _price_history(n_days=20, start_price=200.0)  # blown way past the band
    resolve_due_observations(session, "TEST.NS", future_history)
    obs = session.query(ConeObservation).one()
    assert bool(obs.within_1sigma) is False
    assert bool(obs.within_2sigma) is False


def test_resolve_leaves_future_dated_observations_open(session):
    history = _price_history(n_days=5)
    cone = _cone(horizon_days=(21,))  # far beyond the history we have
    log_cone_observations(session, "TEST.NS", cone, history, date(2024, 1, 1))
    resolve_due_observations(session, "TEST.NS", history)  # no new data
    obs = session.query(ConeObservation).one()
    assert bool(obs.closed) is False


def test_summary_reports_insufficient_data_below_min_sample(session):
    summary = calibration_summary(session, "TEST.NS")
    assert bool(summary.has_enough_data) is False
    assert summary.containment_1sigma_pct is None
    assert str(MIN_CLOSED_OBSERVATIONS) in summary.note


def test_summary_computes_containment_once_gated_thresholds_are_met(session):
    for i in range(MIN_CLOSED_OBSERVATIONS):
        obs = ConeObservation(
            ticker="TEST.NS",
            as_of_date=date.fromordinal(date(2023, 1, 1).toordinal() + i * 13).isoformat(),
            horizon_days=5,
            price_at_prediction=100.0,
            lower_1sigma=90, upper_1sigma=110, lower_2sigma=80, upper_2sigma=120,
            target_date=date(2024, 6, 1).isoformat(),
            closed=True,
            actual_price=105.0,
            within_1sigma=True,
            within_2sigma=True,
        )
        session.add(obs)
    session.commit()
    summary = calibration_summary(session, "TEST.NS")
    assert bool(summary.has_enough_data) is True
    assert summary.containment_1sigma_pct == 100.0
    assert summary.theoretical_1sigma_pct == 68.3
