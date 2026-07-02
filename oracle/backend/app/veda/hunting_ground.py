"""Hunting ground (Phase 5 §1.2): default ₹500–5,000 Cr market cap band.

Where retail research actually pays. Below ₹500 Cr the spreads + liquidity kill
returns; above ₹5,000 Cr institutional coverage erases the edge. User can change
the band but the default is set here.
"""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_MIN_CR = 500.0
DEFAULT_MAX_CR = 5000.0


@dataclass
class HuntingGroundResult:
    ticker: str
    market_cap_cr: float | None
    in_range: bool
    min_cr: float
    max_cr: float

    def to_dict(self) -> dict:
        return {
            "ticker": self.ticker,
            "market_cap_cr": self.market_cap_cr,
            "in_range": self.in_range,
            "min_cr": self.min_cr,
            "max_cr": self.max_cr,
        }


def check_hunting_ground(
    ticker: str,
    market_cap_cr: float | None = None,
    min_cr: float = DEFAULT_MIN_CR,
    max_cr: float = DEFAULT_MAX_CR,
) -> HuntingGroundResult:
    """Check if a stock falls within the hunting ground market-cap band."""
    if market_cap_cr is None:
        return HuntingGroundResult(ticker=ticker, market_cap_cr=None, in_range=True, min_cr=min_cr, max_cr=max_cr)
    in_range = min_cr <= market_cap_cr <= max_cr
    return HuntingGroundResult(ticker=ticker, market_cap_cr=market_cap_cr, in_range=in_range, min_cr=min_cr, max_cr=max_cr)
