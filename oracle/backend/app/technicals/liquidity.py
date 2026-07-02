"""Liquidity gate (§8): thinly-traded names get unreliable technicals and
volatility cones — a few illiquid prints can swing a realized-volatility
estimate or a moving average in ways that don't reflect real trading
pressure. Flag rather than silently presenting a cone/signal board that
looks just as confident for a stock nobody is actually trading.
"""

from dataclasses import dataclass

import pandas as pd

LIQUIDITY_WINDOW_DAYS = 60
MIN_AVG_DAILY_TRADED_VALUE_INR = 1_00_00_000  # ₹1 crore/day
MAX_ZERO_VOLUME_DAY_FRACTION = 0.10


@dataclass
class LiquidityAssessment:
    reliable: bool
    avg_daily_traded_value: float
    zero_volume_days: int
    window_days: int
    reason: str | None = None


def assess_liquidity(
    price_history: pd.DataFrame,
    window_days: int = LIQUIDITY_WINDOW_DAYS,
    min_avg_traded_value: float = MIN_AVG_DAILY_TRADED_VALUE_INR,
    max_zero_volume_fraction: float = MAX_ZERO_VOLUME_DAY_FRACTION,
) -> LiquidityAssessment:
    recent = price_history.tail(window_days)
    traded_value = recent["Close"] * recent["Volume"]
    avg_traded_value = float(traded_value.mean()) if not traded_value.empty else 0.0
    zero_volume_days = int((recent["Volume"] == 0).sum())
    window = len(recent)
    zero_volume_fraction = (zero_volume_days / window) if window else 1.0

    if avg_traded_value < min_avg_traded_value:
        return LiquidityAssessment(
            reliable=False,
            avg_daily_traded_value=avg_traded_value,
            zero_volume_days=zero_volume_days,
            window_days=window,
            reason=(
                f"Average daily traded value over the last {window} sessions is "
                f"too thin to trust a volatility-derived range or moving-average "
                f"signal — a handful of trades can swing the estimate."
            ),
        )
    if zero_volume_fraction > max_zero_volume_fraction:
        return LiquidityAssessment(
            reliable=False,
            avg_daily_traded_value=avg_traded_value,
            zero_volume_days=zero_volume_days,
            window_days=window,
            reason=(
                f"{zero_volume_days} of the last {window} sessions had zero volume — "
                f"too many no-trade days to trust a volatility-derived range or "
                f"moving-average signal."
            ),
        )
    return LiquidityAssessment(
        reliable=True,
        avg_daily_traded_value=avg_traded_value,
        zero_volume_days=zero_volume_days,
        window_days=window,
    )
