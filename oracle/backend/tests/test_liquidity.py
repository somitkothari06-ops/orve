"""Liquidity-gate tests — a thinly-traded name must flag its cone and
technicals as unreliable rather than presenting them with false confidence."""

import pandas as pd

from app.technicals.liquidity import assess_liquidity


def _history(days=60, close=100.0, volume=200_000, zero_volume_days=0):
    volumes = [volume] * days
    for i in range(min(zero_volume_days, days)):
        volumes[i] = 0
    return pd.DataFrame({"Close": [close] * days, "Volume": volumes})


def test_liquid_name_passes():
    result = assess_liquidity(_history(close=1000.0, volume=50_000))  # ₹5cr/day
    assert result.reliable
    assert result.reason is None


def test_thin_traded_value_is_flagged_unreliable():
    result = assess_liquidity(_history(close=10.0, volume=1000))  # ₹10k/day — way below the floor
    assert not result.reliable
    assert "thin" in result.reason.lower()


def test_too_many_zero_volume_days_is_flagged_unreliable():
    # Traded value is fine on the days that do trade, but 20/60 days are zero-volume.
    result = assess_liquidity(_history(close=1000.0, volume=50_000, zero_volume_days=20))
    assert not result.reliable
    assert "zero volume" in result.reason.lower()


def test_window_shorter_than_default_still_assessed():
    """A recently-listed stock with under 60 days of history should still get
    an assessment over whatever history exists, not crash or assume liquid."""
    result = assess_liquidity(_history(days=15, close=1000.0, volume=50_000))
    assert result.window_days == 15
    assert result.reliable
