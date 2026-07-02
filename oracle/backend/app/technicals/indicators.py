"""Technical indicators computed deterministically with pandas-ta.

No predictions live here — just standard, reproducible indicator math on
historical price data: RSI, MACD, moving averages, Bollinger Bands.
"""

from dataclasses import dataclass

import pandas as pd
import pandas_ta as ta

RSI_LENGTH = 14
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9
SMA_PERIODS = (20, 50, 200)
BBANDS_LENGTH = 20
BBANDS_STD = 2.0


@dataclass
class Signal:
    name: str
    value: float | None
    status: str  # "green" | "neutral" | "red" | "na"


def compute_indicators(price_history: pd.DataFrame) -> pd.DataFrame:
    """Return the input OHLCV frame with indicator columns appended."""
    df = price_history.copy()
    close = df["Close"]

    df["rsi"] = ta.rsi(close, length=RSI_LENGTH)

    macd = ta.macd(close, fast=MACD_FAST, slow=MACD_SLOW, signal=MACD_SIGNAL)
    df["macd"] = macd[f"MACD_{MACD_FAST}_{MACD_SLOW}_{MACD_SIGNAL}"]
    df["macd_signal"] = macd[f"MACDs_{MACD_FAST}_{MACD_SLOW}_{MACD_SIGNAL}"]
    df["macd_hist"] = macd[f"MACDh_{MACD_FAST}_{MACD_SLOW}_{MACD_SIGNAL}"]

    for period in SMA_PERIODS:
        df[f"sma_{period}"] = ta.sma(close, length=period)

    bbands = ta.bbands(close, length=BBANDS_LENGTH, std=BBANDS_STD)
    bb_lower_col, bb_mid_col, bb_upper_col = bbands.columns[0], bbands.columns[1], bbands.columns[2]
    df["bb_lower"] = bbands[bb_lower_col]
    df["bb_mid"] = bbands[bb_mid_col]
    df["bb_upper"] = bbands[bb_upper_col]

    return df


def _na(name: str) -> Signal:
    """A signal that can't be computed yet — e.g. a recently-listed stock
    doesn't have 200 trading days of history for the SMA200. Never fabricate
    a comparison against a missing value; surface it as N/A instead."""
    return Signal(name, None, "na")


def latest_signals(indicator_df: pd.DataFrame) -> list[Signal]:
    """Simple green/neutral/red read on the most recent indicator values.
    Any indicator that's NaN (insufficient price history, e.g. a recent IPO
    without 200 days yet) is surfaced as N/A rather than crashing or guessing."""
    last = indicator_df.iloc[-1]
    signals: list[Signal] = []

    rsi = last["rsi"]
    if pd.isna(rsi):
        signals.append(_na("RSI (14)"))
    else:
        rsi_status = "red" if rsi >= 70 else "green" if rsi <= 30 else "neutral"
        signals.append(Signal("RSI (14)", round(float(rsi), 2), rsi_status))

    macd_hist = last["macd_hist"]
    if pd.isna(macd_hist):
        signals.append(_na("MACD histogram"))
    else:
        macd_status = "green" if macd_hist > 0 else "red" if macd_hist < 0 else "neutral"
        signals.append(Signal("MACD histogram", round(float(macd_hist), 3), macd_status))

    close = last["Close"]
    sma50 = last["sma_50"]
    sma200 = last["sma_200"]
    if pd.isna(sma50) or pd.isna(sma200):
        signals.append(_na("Trend (price vs SMA50/200)"))
    else:
        trend_status = "green" if close > sma50 > sma200 else "red" if close < sma50 < sma200 else "neutral"
        # Store how far price is from SMA50 as a percentage — more meaningful than raw price
        pct_from_sma50 = round((float(close) - float(sma50)) / float(sma50) * 100, 2)
        signals.append(Signal("Trend (price vs SMA50/200)", pct_from_sma50, trend_status))

    bb_upper, bb_lower = last["bb_upper"], last["bb_lower"]
    if pd.isna(bb_upper) or pd.isna(bb_lower):
        signals.append(_na("Bollinger Bands position"))
    else:
        bb_status = "red" if close >= bb_upper else "green" if close <= bb_lower else "neutral"
        # Store position within bands as 0–100% (0=at lower band, 100=at upper band)
        bb_pct = round((float(close) - float(bb_lower)) / (float(bb_upper) - float(bb_lower)) * 100, 1) if bb_upper != bb_lower else 50.0
        signals.append(Signal("Bollinger Bands position", bb_pct, bb_status))

    return signals
