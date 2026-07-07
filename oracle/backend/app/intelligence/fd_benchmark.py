"""FD-beater frame (ORVE Engine premium feature #2).

Your user's real alternative to a stock is a bank fixed deposit. This frames a
stock's fair-value math against that FD, per-stock and forward-looking:

  "To beat a 6.5% FD over 3 years, this must reach ₹X. The blend's fair value of
   ₹Y implies ~Z% a year — clears/misses the FD bar by W points, IF your
   assumptions hold."

It reuses the existing bank-rate constant. Strictly conditional and descriptive
(the return is *implied by the user's own fair-value assumptions*, not a
promise) — SEBI-safe.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict

DEFAULT_FD_RATE_PCT = 6.5   # matches app/veda BANK_RATE — one source of truth later
# Long-term capital gains on listed equity held > 1yr: 12.5% (India, 2024-).
_LTCG_PCT = 12.5


@dataclass
class FDComparison:
    available: bool
    fd_rate_pct: float | None = None
    horizon_years: float | None = None
    implied_cagr_pct: float | None = None       # pre-tax, implied by reaching fair value
    fd_cagr_pct: float | None = None
    beats_fd: bool | None = None
    cushion_pts: float | None = None            # implied − FD, in percentage points
    price_to_beat_fd: float | None = None       # price the stock must reach to match the FD
    after_tax_implied_cagr_pct: float | None = None
    headline: str = ""
    detail: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def fd_benchmark(current_price: float | None, fair_value: float | None,
                 horizon_years: float = 3.0, fd_rate_pct: float = DEFAULT_FD_RATE_PCT,
                 currency: str = "₹") -> FDComparison:
    if not current_price or current_price <= 0 or not fair_value or fair_value <= 0 or horizon_years <= 0:
        return FDComparison(False, headline="FD comparison unavailable",
                            detail="Needs a positive price, fair value and horizon.")

    fd_cagr = fd_rate_pct / 100.0
    implied_cagr = (fair_value / current_price) ** (1.0 / horizon_years) - 1.0
    price_to_beat = current_price * (1.0 + fd_cagr) ** horizon_years
    cushion = (implied_cagr - fd_cagr) * 100.0
    beats = implied_cagr > fd_cagr

    # After-tax equity CAGR (LTCG on the gain; rough, ignores indexation/exemption).
    gross = fair_value / current_price
    if gross > 1:
        after_tax_multiple = 1 + (gross - 1) * (1 - _LTCG_PCT / 100.0)
        after_tax_cagr = after_tax_multiple ** (1.0 / horizon_years) - 1.0
    else:
        after_tax_cagr = implied_cagr  # a loss isn't taxed up

    hy = f"{horizon_years:g}"
    if beats:
        headline = f"Clears the FD bar by {cushion:+.1f} pts"
        detail = (f"To beat a {fd_rate_pct:g}% FD over {hy} years this must reach "
                  f"{currency}{price_to_beat:,.0f}. Your fair value of {currency}{fair_value:,.0f} "
                  f"implies ~{implied_cagr*100:.1f}% a year — above the {fd_rate_pct:g}% FD, "
                  f"if your assumptions hold.")
    else:
        headline = f"Misses the FD bar by {abs(cushion):.1f} pts"
        detail = (f"Your fair value of {currency}{fair_value:,.0f} implies only "
                  f"~{implied_cagr*100:.1f}% a year over {hy} years — below a {fd_rate_pct:g}% FD. "
                  f"On these assumptions, a fixed deposit does better with none of the risk.")

    return FDComparison(
        True, fd_rate_pct=fd_rate_pct, horizon_years=horizon_years,
        implied_cagr_pct=round(implied_cagr * 100, 1), fd_cagr_pct=round(fd_rate_pct, 1),
        beats_fd=beats, cushion_pts=round(cushion, 1), price_to_beat_fd=round(price_to_beat, 0),
        after_tax_implied_cagr_pct=round(after_tax_cagr * 100, 1),
        headline=headline, detail=detail,
    )
