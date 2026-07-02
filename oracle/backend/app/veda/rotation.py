"""Rotation logic (Phase 5 §1.4): when to sell and what to buy instead.

- ≥ 90% of base-case fair value → "thesis priced in — consider rotating."
- ≥ 110% of base-case fair value → "trim or exit — overpaying now."
- Quarterly re-valuation: every holding re-run on fresh financials.
- Rotation suggestion: show the cheapest qualifying names in the watchlist.
"""

from __future__ import annotations

from dataclasses import dataclass

THESIS_PRICED_IN_PCT = 90.0  # % of fair value → consider rotating
OVERPAYING_PCT = 110.0        # % of fair value → trim or exit


@dataclass
class RotationSignal:
    ticker: str
    current_price: float | None
    fair_value: float | None
    upside_pct: float | None
    signal: str  # "hold" | "consider_rotating" | "trim_or_exit" | "insufficient_data"
    detail: str
    rotation_candidates: list[RotationCandidate] | None = None


@dataclass
class RotationCandidate:
    ticker: str
    upside_pct: float
    company_name: str | None = None

    def to_dict(self) -> dict:
        return {"ticker": self.ticker, "upside_pct": self.upside_pct, "company_name": self.company_name}


def evaluate_rotation(
    ticker: str,
    current_price: float | None,
    fair_value: float | None,
    upside_pct: float | None,
) -> RotationSignal:
    """Evaluate whether a position should be rotated."""
    if current_price is None or fair_value is None or fair_value <= 0:
        return RotationSignal(
            ticker=ticker, current_price=current_price, fair_value=fair_value,
            upside_pct=upside_pct, signal="insufficient_data",
            detail="Price or fair value data unavailable",
        )

    price_to_fv = (current_price / fair_value) * 100

    if price_to_fv >= OVERPAYING_PCT:
        signal = "trim_or_exit"
        detail = f"Price at {price_to_fv:.0f}% of fair value — OVERPAYING. Trim or exit."
    elif price_to_fv >= THESIS_PRICED_IN_PCT:
        signal = "consider_rotating"
        detail = f"Price at {price_to_fv:.0f}% of fair value — thesis priced in. Consider rotating."
    else:
        signal = "hold"
        detail = f"Price at {price_to_fv:.0f}% of fair value — room to run."

    return RotationSignal(
        ticker=ticker, current_price=current_price, fair_value=fair_value,
        upside_pct=upside_pct, signal=signal, detail=detail,
    )


def suggest_rotation_candidates(
    holdings: list[dict],
    watchlist: list[dict],
) -> list[RotationCandidate]:
    """From a set of watchlist stocks, suggest the cheapest (highest upside) as
    rotation candidates. Filters out names already held."""
    held_tickers = {h.get("ticker") for h in holdings if h.get("ticker")}
    candidates = []
    for w in watchlist:
        t = w.get("ticker")
        if t in held_tickers:
            continue
        upside = w.get("upside_pct")
        if upside is not None and upside > 0:
            candidates.append(RotationCandidate(ticker=t, upside_pct=upside, company_name=w.get("company_name")))
    candidates.sort(key=lambda c: c.upside_pct, reverse=True)
    return candidates[:5]
