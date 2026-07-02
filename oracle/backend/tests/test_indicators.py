"""Technical-indicator signal tests — a recently-listed stock without 200
days of price history must surface N/A, never crash on a NaN SMA."""

import numpy as np
import pandas as pd

from app.technicals.indicators import latest_signals

REQUIRED_COLUMNS = ("Close", "rsi", "macd_hist", "sma_50", "sma_200", "bb_upper", "bb_lower")


def _row(close=100.0, rsi=50.0, macd_hist=0.0, sma_50=95.0, sma_200=90.0, bb_upper=110.0, bb_lower=90.0):
    return pd.DataFrame([{
        "Close": close, "rsi": rsi, "macd_hist": macd_hist,
        "sma_50": sma_50, "sma_200": sma_200, "bb_upper": bb_upper, "bb_lower": bb_lower,
    }])


def test_full_history_produces_real_signals():
    signals = latest_signals(_row())
    assert all(s.status != "na" for s in signals)
    assert all(s.value is not None for s in signals)


def test_recent_ipo_missing_sma200_degrades_to_na_not_a_crash():
    """The exact bug found on Tata Capital: <200 days of history -> sma_200
    is NaN -> must not raise comparing float > NaN."""
    df = _row(sma_200=np.nan)
    signals = latest_signals(df)  # must not raise
    trend = next(s for s in signals if s.name.startswith("Trend"))
    assert trend.status == "na"
    assert trend.value is None


def test_missing_sma50_also_degrades_gracefully():
    df = _row(sma_50=np.nan)
    signals = latest_signals(df)
    trend = next(s for s in signals if s.name.startswith("Trend"))
    assert trend.status == "na"


def test_missing_rsi_degrades_gracefully():
    df = _row(rsi=np.nan)
    signals = latest_signals(df)
    rsi_signal = next(s for s in signals if s.name.startswith("RSI"))
    assert rsi_signal.status == "na"
    assert rsi_signal.value is None


def test_missing_bollinger_degrades_gracefully():
    df = _row(bb_upper=np.nan, bb_lower=np.nan)
    signals = latest_signals(df)
    bb = next(s for s in signals if s.name.startswith("Bollinger"))
    assert bb.status == "na"


def test_other_signals_unaffected_when_one_is_missing():
    """Only the indicator with insufficient history should go N/A — the
    others should still compute normally."""
    df = _row(sma_200=np.nan)
    signals = latest_signals(df)
    rsi_signal = next(s for s in signals if s.name.startswith("RSI"))
    assert rsi_signal.status != "na"
    assert rsi_signal.value is not None
