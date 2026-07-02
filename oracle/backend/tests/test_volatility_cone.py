"""The cone must be honest by construction: bands widen with the square root
of time, symmetrically around the current price in log space."""

import math

import numpy as np
import pandas as pd

from app.technicals.volatility_cone import build_volatility_cone


def _synthetic_prices(n: int = 200, daily_sigma: float = 0.02, start: float = 100.0) -> pd.DataFrame:
    """Deterministic gentle random-walk-ish series (seeded) so tests are
    reproducible. We only need a frame with OHLC columns the cone reads."""
    rng = np.random.default_rng(42)
    returns = rng.normal(0, daily_sigma, n)
    close = start * np.exp(np.cumsum(returns))
    idx = pd.date_range("2024-01-01", periods=n, freq="B")
    return pd.DataFrame({"Close": close, "High": close * 1.01, "Low": close * 0.99}, index=idx)


def test_bands_widen_with_sqrt_time():
    cone = build_volatility_cone(_synthetic_prices())
    widths = [b.upper_1sigma - b.lower_1sigma for b in cone.bands]
    # strictly increasing as the horizon grows
    assert all(widths[i] < widths[i + 1] for i in range(len(widths) - 1))


def test_one_day_band_matches_formula():
    df = _synthetic_prices()
    cone = build_volatility_cone(df)
    day1 = next(b for b in cone.bands if b.horizon_days == 1)
    expected_upper = cone.current_price * math.exp(cone.daily_volatility * math.sqrt(1))
    assert math.isclose(day1.upper_1sigma, expected_upper, rel_tol=1e-9)


def test_two_sigma_is_wider_than_one_sigma():
    cone = build_volatility_cone(_synthetic_prices())
    for b in cone.bands:
        assert b.lower_2sigma < b.lower_1sigma
        assert b.upper_2sigma > b.upper_1sigma


def test_label_states_not_a_prediction():
    cone = build_volatility_cone(_synthetic_prices())
    assert "not a prediction" in cone.label.lower()
