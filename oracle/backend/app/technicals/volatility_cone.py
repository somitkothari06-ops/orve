"""The honest short-horizon view: a volatility cone, not a price prediction.

Short-horizon price moves are dominated by news and order flow that don't
exist at prediction time, so a single predicted price is false precision.
Instead we project a band of where price could plausibly land, widening
with the square root of time, derived from the stock's own realized
volatility. This is descriptive of uncertainty, not predictive of a number.

Volatility is computed via a named estimator (default: Parkinson) — the
chosen estimator is surfaced in the cone output so the user knows the method.
The cone scales by √(trading days) [§8], using the NSE-trading-day horizons.
"""

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.data.nse_calendar import horizon_label
from app.technicals.volatility_estimator import DEFAULT_ESTIMATOR, VolatilityEstimator, realized_volatility

REALIZED_VOL_WINDOW_DAYS = 60
HORIZONS_TRADING_DAYS = (1, 3, 5, 10, 21)
Z_1_SIGMA = 1.0  # ~68% band
Z_2_SIGMA = 2.0  # ~95% band

NOT_A_PREDICTION_LABEL = (
    "Probable price range, not a prediction. Bands widen with time because "
    "uncertainty compounds with the square root of time; they describe the "
    "plausible range of outcomes derived from this stock's own historical "
    "volatility, not a forecast of where price will be."
)


@dataclass
class VolatilityBand:
    horizon_days: int
    lower_1sigma: float
    upper_1sigma: float
    lower_2sigma: float
    upper_2sigma: float
    horizon_label: str = ""


@dataclass
class VolatilityCone:
    current_price: float
    daily_volatility: float
    annualized_volatility: float
    window_days: int
    bands: list[VolatilityBand]
    support_level: float
    resistance_level: float
    estimator: str = DEFAULT_ESTIMATOR.value
    label: str = NOT_A_PREDICTION_LABEL


def swing_levels(price_history: pd.DataFrame, window_days: int = 60) -> tuple[float, float]:
    """Simple support/resistance: recent swing low/high over a trailing
    window. Context for the cone, not a prediction in themselves."""
    recent = price_history.tail(window_days)
    return float(recent["Low"].min()), float(recent["High"].max())


def build_volatility_cone(
    price_history: pd.DataFrame,
    window_days: int = REALIZED_VOL_WINDOW_DAYS,
    horizons: tuple[int, ...] = HORIZONS_TRADING_DAYS,
    estimator: VolatilityEstimator = DEFAULT_ESTIMATOR,
) -> VolatilityCone:
    current_price = float(price_history["Close"].iloc[-1])
    annualized_vol = realized_volatility(price_history, estimator, window_days)
    daily_vol = annualized_vol / math.sqrt(252)

    last_date = pd.Timestamp(price_history.index[-1]).date()
    bands = []
    for t in horizons:
        sqrt_t = math.sqrt(t)
        bands.append(
            VolatilityBand(
                horizon_days=t,
                lower_1sigma=current_price * math.exp(-Z_1_SIGMA * daily_vol * sqrt_t),
                upper_1sigma=current_price * math.exp(Z_1_SIGMA * daily_vol * sqrt_t),
                lower_2sigma=current_price * math.exp(-Z_2_SIGMA * daily_vol * sqrt_t),
                upper_2sigma=current_price * math.exp(Z_2_SIGMA * daily_vol * sqrt_t),
                horizon_label=horizon_label(last_date, t),
            )
        )

    support, resistance = swing_levels(price_history)

    return VolatilityCone(
        current_price=current_price,
        daily_volatility=daily_vol,
        annualized_volatility=annualized_vol,
        window_days=window_days,
        bands=bands,
        support_level=support,
        resistance_level=resistance,
        estimator=estimator.value,
    )
