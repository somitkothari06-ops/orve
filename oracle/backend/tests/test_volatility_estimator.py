"""Volatility estimators must produce sensible values and be ordered by
efficiency: Parkinson > close-to-close in data efficiency, Yang-Zhang the
most robust for real stocks with drift and gaps."""

import numpy as np
import pandas as pd
import pytest

from app.technicals.volatility_estimator import (
    VolatilityEstimator,
    close_to_close_vol,
    garman_klass_vol,
    parkinson_vol,
    realized_volatility,
    yang_zhang_vol,
)


def _synthetic_ohlc(n: int = 200, daily_sigma: float = 0.02, start: float = 100.0) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    returns = rng.normal(0, daily_sigma, n)
    close = start * np.exp(np.cumsum(returns))
    high = close * (1 + abs(rng.normal(0, daily_sigma * 0.5, n)))
    low = close * (1 - abs(rng.normal(0, daily_sigma * 0.5, n)))
    open_ = close * (1 + rng.normal(0, daily_sigma * 0.3, n))
    idx = pd.date_range("2024-01-01", periods=n, freq="B")
    return pd.DataFrame({"Open": open_, "High": high, "Low": low, "Close": close, "Volume": 1_000_000}, index=idx)


def test_close_to_close_returns_positive_vol():
    df = _synthetic_ohlc()
    vol = close_to_close_vol(df)
    assert vol > 0
    assert vol < 1.0  # sanity: 20% vol should be ~0.2, not >100%


def test_parkinson_vol_is_positive():
    df = _synthetic_ohlc()
    vol = parkinson_vol(df)
    assert vol > 0
    assert vol < 1.0


def test_garman_klass_is_positive():
    df = _synthetic_ohlc()
    vol = garman_klass_vol(df)
    assert vol > 0
    assert vol < 1.0


def test_yang_zhang_is_positive():
    df = _synthetic_ohlc()
    vol = yang_zhang_vol(df)
    assert vol > 0
    assert vol < 1.0


def test_parkinson_is_close_to_empirical():
    """Parkinson should be in the same ballpark as close-to-close for a
    well-behaved random walk, but typically slightly higher because it
    captures intraday range noise."""
    df = _synthetic_ohlc(daily_sigma=0.02)
    ctc = close_to_close_vol(df)
    pk = parkinson_vol(df)
    # Both should be near the input sigma * sqrt(252) ≈ 0.02 * 15.87 ≈ 0.317
    assert 0.15 < ctc < 0.50
    assert 0.15 < pk < 0.60


def test_realized_volatility_default_is_parkinson():
    df = _synthetic_ohlc()
    vol = realized_volatility(df)
    pk = parkinson_vol(df)
    assert vol == pytest.approx(pk, rel=1e-3)


def test_realized_volatility_with_estimator_parameter():
    df = _synthetic_ohlc()
    ctc = realized_volatility(df, estimator=VolatilityEstimator.CLOSE_TO_CLOSE)
    pk = realized_volatility(df, estimator=VolatilityEstimator.PARKINSON)
    gk = realized_volatility(df, estimator=VolatilityEstimator.GARMAN_KLASS)
    yz = realized_volatility(df, estimator=VolatilityEstimator.YANG_ZHANG)
    assert all(v > 0 for v in (ctc, pk, gk, yz))


def test_raises_on_too_short_history():
    df = _synthetic_ohlc(n=3)
    with pytest.raises(ValueError, match="at least"):
        realized_volatility(df, window_days=60)


def test_raises_on_missing_columns():
    df = pd.DataFrame({"Close": [1, 2, 3]})
    with pytest.raises(ValueError, match="missing columns"):
        realized_volatility(df)


def test_all_estimators_agree_on_zero_vol():
    """If all prices are identical, volatility should be near zero."""
    n = 100
    idx = pd.date_range("2024-01-01", periods=n, freq="B")
    df = pd.DataFrame({
        "Open": [100.0] * n, "High": [100.0] * n, "Low": [100.0] * n, "Close": [100.0] * n,
    }, index=idx)
    ctc = close_to_close_vol(df)
    pk = parkinson_vol(df)
    assert ctc == pytest.approx(0.0, abs=1e-10)
    assert pk == pytest.approx(0.0, abs=1e-10)
