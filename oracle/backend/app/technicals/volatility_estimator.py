"""Named realized-volatility estimators (§8). A stated estimator + window so
the user always knows how volatility is measured, and different estimators can
be compared.

Available estimators:
  - close_to_close: std dev of daily log returns (simple, baseline)
  - parkinson:      uses high/low range — more efficient (captures intraday
                    range, ~5× the data of close-to-close)
  - garman_klass:   uses OHLC — even more efficient, but assumes no drift
  - yang_zhang:     accounts for overnight gaps + drift — most robust for
                    individual stocks with non-zero drift

All return annualized volatility (so the cone can de-annualize by √t).
"""

import math
from enum import Enum

import numpy as np
import pandas as pd


class VolatilityEstimator(str, Enum):
    CLOSE_TO_CLOSE = "close_to_close"
    PARKINSON = "parkinson"
    GARMAN_KLASS = "garman_klass"
    YANG_ZHANG = "yang_zhang"


DEFAULT_ESTIMATOR = VolatilityEstimator.PARKINSON

PARKINSON_FACTOR = 1.0 / (4.0 * math.log(2.0))
GARMAN_KLASS_FACTOR = 1.0 / 2.0
YANG_ZHANG_K = 0.34 / (1.34 + (252.0 - 1.0) / (252.0 - 1.0))  # optimal weight for Yang-Zhang


def _validate(price_history: pd.DataFrame, min_periods: int = 5):
    if price_history is None or price_history.empty:
        raise ValueError("price_history is empty")
    needed = {"High", "Low", "Close"}
    missing = needed - set(price_history.columns)
    if missing:
        raise ValueError(f"price_history missing columns: {missing}")
    if len(price_history) < min_periods:
        raise ValueError(f"Need at least {min_periods} periods, got {len(price_history)}")


def close_to_close_vol(price_history: pd.DataFrame, window_days: int = 60) -> float:
    """Std dev of daily log returns over a trailing window. The simplest
    estimator; baseline all others are compared against.

    Only needs Close prices. Sensitive to the order of returns (reversing
    a return stream leaves std dev unchanged), but ignores intraday range.
    """
    close = price_history["Close"]
    log_returns = np.log(close / close.shift(1)).dropna()
    trailing = log_returns.tail(window_days)
    if len(trailing) < 2:
        raise ValueError("Not enough price history to estimate close-to-close volatility")
    return float(trailing.std()) * math.sqrt(252)


def parkinson_vol(price_history: pd.DataFrame, window_days: int = 60) -> float:
    """Parkinson (1980) estimator: σ² = (1/(4 ln 2)) * avg(ln(High/Low)²).

    Uses only High and Low prices. Captures intraday range, so it's
    statistically more efficient (~5×) than close-to-close — but assumes
    continuous trading with no jumps or drift within each period.
    """
    high = price_history["High"]
    low = price_history["Low"]
    log_range = np.log(high / low)
    squared = log_range ** 2
    trailing = squared.tail(window_days).dropna()
    if len(trailing) < 2:
        raise ValueError("Not enough price history to estimate Parkinson volatility")
    daily_var = float(trailing.mean()) * PARKINSON_FACTOR
    return math.sqrt(daily_var) * math.sqrt(252)


def garman_klass_vol(price_history: pd.DataFrame, window_days: int = 60) -> float:
    """Garman-Klass (1980) estimator: σ² = ½ * avg(ln(High/Low)²) -
    (2 ln 2 - 1) * avg(ln(Close/Open)²).

    Uses OHLC. More efficient than Parkinson because it also uses the
    open-close relationship — but assumes no drift (zero mean return).
    For typical daily horizons the drift bias is negligible.
    """
    high = price_history["High"]
    low = price_history["Low"]
    close = price_history["Close"]
    open_ = price_history["Open"]

    hl = np.log(high / low) ** 2
    co = np.log(close / open_) ** 2

    trailing_hl = hl.tail(window_days).dropna()
    trailing_co = co.tail(window_days).dropna()

    if len(trailing_hl) < 2 or len(trailing_co) < 2:
        raise ValueError("Not enough price history to estimate Garman-Klass volatility")

    # Garman-Klass variance: σ² = 0.5 * mean(hl²) - (2*ln(2) - 1) * mean(co²)
    daily_var = float(GARMAN_KLASS_FACTOR * trailing_hl.mean() - (2.0 * math.log(2.0) - 1.0) * trailing_co.mean())
    if daily_var <= 0:
        # Fall back to Parkinson if GK produces a negative variance
        return parkinson_vol(price_history, window_days)
    return math.sqrt(daily_var) * math.sqrt(252)


def yang_zhang_vol(price_history: pd.DataFrame, window_days: int = 60) -> float:
    """Yang-Zhang (2000) estimator: weighted average of overnight volatility,
    open-to-close volatility, and Parkinson volatility accounts for both
    intraday range and overnight gaps with drift.

    The most robust estimator for individual stocks — doesn't assume zero
    drift or continuous trading. This is the preferred default for the cone.
    """
    high = price_history["High"]
    low = price_history["Low"]
    close = price_history["Close"]
    open_ = price_history["Open"]

    # Overnight (close-to-open) log returns
    prev_close = close.shift(1)
    overnight = np.log(open_ / prev_close)
    # Open-to-close log returns
    open_close = np.log(close / open_)

    trailing_overnight = overnight.tail(window_days).dropna()
    trailing_oc = open_close.tail(window_days).dropna()

    if len(trailing_overnight) < 2 or len(trailing_oc) < 2:
        raise ValueError("Not enough price history to estimate Yang-Zhang volatility")

    overnight_var = float(trailing_overnight.var())
    oc_var = float(trailing_oc.var())

    # Parkinson variance component (same as parkinson_vol but de-annualized)
    log_range = np.log(high / low)
    trailing_range = log_range.tail(window_days).dropna()
    if len(trailing_range) < 2:
        raise ValueError("Not enough price history for Yang-Zhang range component")
    rs_var = float(trailing_range.var())

    # Yang-Zhang: σ = sqrt(σ_overnight² + k * σ_oc² + (1-k) * σ_rs²)
    # where σ_rs uses Parkinson's scaling factor
    k = YANG_ZHANG_K
    daily_var = overnight_var + k * oc_var + (1 - k) * rs_var * PARKINSON_FACTOR
    if daily_var <= 0:
        return parkinson_vol(price_history, window_days)
    return math.sqrt(daily_var) * math.sqrt(252)


def realized_volatility(
    price_history: pd.DataFrame,
    estimator: VolatilityEstimator = DEFAULT_ESTIMATOR,
    window_days: int = 60,
) -> float:
    """Compute annualized realized volatility using the named estimator.

    Args:
        price_history: OHLC DataFrame with 'High', 'Low', 'Close', 'Open' columns
        estimator: which estimator to use
        window_days: trailing window in trading days

    Returns:
        Annualized volatility (e.g. 0.25 = 25%)

    Raises:
        ValueError: if price_history is too short for the chosen estimator
    """
    _validate(price_history, min_periods=window_days)

    if estimator == VolatilityEstimator.CLOSE_TO_CLOSE:
        return close_to_close_vol(price_history, window_days)
    elif estimator == VolatilityEstimator.PARKINSON:
        return parkinson_vol(price_history, window_days)
    elif estimator == VolatilityEstimator.GARMAN_KLASS:
        return garman_klass_vol(price_history, window_days)
    elif estimator == VolatilityEstimator.YANG_ZHANG:
        return yang_zhang_vol(price_history, window_days)
    else:
        raise ValueError(f"Unknown volatility estimator: {estimator}")
